#!/usr/bin/env python3
"""Storage guard: default budgets that are checked before work starts, watched while it runs, and cleaned up after.

    storage_guard.py preflight [--project DIR] [--need GB] [--session ID] [--cached]
    storage_guard.py run       [--project DIR] [--need GB] [--session ID] -- COMMAND...
    storage_guard.py scan      [--project DIR]                 (build trees, worktrees, unique-looking files in them)
    storage_guard.py session   start [--id ID] [--holder-pid PID] | report --id ID       [--project DIR]
    storage_guard.py clean     [--project DIR] [--session ID] [--abandoned] [--disposable] [--dry-run]
    storage_guard.py authorize [--project DIR] --owner-quote TEXT --by IDENTITY
    storage_guard.py caches    [--evict]
    storage_guard.py --self-test

Exit status: 0 within budget (warnings are printed); 2 unknown (a measurement or the configuration could not be
established); 3 refused (a budget is or would be exceeded). `run` returns 125 when it stopped its command, 124 when the
command ended and a budget is exceeded (the command's own status is printed), and otherwise the command's own status.
Sizes are decimal: 1 GB = 10^9 bytes, 1 TB = 10^12 bytes.

Budgets:
  1. the defaults below (DEFAULTS, and the default profile's project budget);
  2. the machine file, in the folder of the owner-installed trust policy (MACHINE_FILE): min_free_gb, session_temp_gb,
     shared_caches_gb, caches. It may relax a default only when the user who runs this cannot write it;
  3. the project's committed `ops/storage.json`: {"kind": "storage", "version": 1, "profile": NAME, "overrides":
     {"project_gb": N, ..., "justification": TEXT}, "disposable": [PATH...], "protect": [PATTERN...], "max_build_trees": N};
  4. limits declared with `budget.py project limit` (retained_gib, min_free_gib, scratch_gib): they can only tighten.
A value that tightens applies at once, committed or not. A value that relaxes a default (a larger profile, an override,
any `disposable` entry) applies only when it is committed AND the owner authorized that exact content
(`authorize --owner-quote TEXT --by ID`, recorded as an authorization reference bound to the content's digest). A
commit alone authorizes nothing, and a changed file needs a new authorization. That record is cooperative and
auditable, not authenticated: the tool writes down who is said to have said what, as budget.py does, and cannot
verify it. An invalid file is unknown, never "no limit". So is a constraint that cannot be established: when the
shared caches or the machine's shared state cannot be read, the answer is unknown, not within budget.

A linked worktree shares the budget and the state of its primary checkout, and counts toward it. Reservations of
running commands are shared by every session of a project, and across projects for the machine's free space.

What is measured: apparent bytes (the sum of file sizes), allocated bytes (blocks on disk, each inode once: sparse
holes are not counted, and APFS clones are counted in every file that shares them, so it is an upper bound on what
removal would recover), and the volume's free space before and after, which is the actual net change and includes
every other writer. Budgets are compared with allocated bytes.

What `clean` removes, without asking: a session's scratch directory, for the session that owns it (the recorded holder
process is the caller or one of its ancestors), or with --abandoned when its holder has provably died and its lease has
passed; and, with --disposable, directories that the committed and authorized `ops/storage.json` lists. Every one, with
no exception and no switch, must be a real directory inside the project, ignored by git, with nothing in git's index,
no repository, no file matching a protected pattern (recordings, session files, design sources: the built-in patterns
always apply, and a project can only add to them), named by no record under `ops/` or `research/`, completely
inspected, unused by any process and by any running guarded command. Anything else is refused with its reason and
left alone. A directory that holds source files nothing identifies as generated (see GENERATED) is not removed
either: it is reported as a cleanup candidate, for a person to look at. Removal goes through artifact_ops.py's one deletion path. Nothing else is ever deleted by this tool.

What this does not enforce: it stops only the commands it runs (their process group; a process that leaves the group
is not followed). A command started without it, another user and a write outside the project are seen only as falling
free space at the next check. Polling is not a filesystem quota: a burst between two looks overshoots, and is then
reported by the final measurement, not prevented. Standard library only; macOS and Linux.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import math
import os
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from contextlib import ExitStack, contextmanager
from pathlib import Path

sys.dont_write_bytecode = True
try:
    import fcntl
except ImportError:                                   # Windows: no lock, so nothing is reserved or removed
    fcntl = None

GB, HERE, STATE = 10 ** 9, Path(__file__).resolve().parent, ".agent-state"
DEFAULTS = {"min_free_gb": 3000.0, "session_temp_gb": 5.0, "shared_caches_gb": 30.0, "max_build_trees": 3}
PROFILES = {"web-desktop": 5.0, "audio-plugin": 10.0, "prototype": 10.0, "modular-instrument": 20.0,
            "circuit-research": 50.0, "maintenance": 10.0}
DEFAULT_PROFILE = "audio-plugin"
WARN_AT = 0.8
DEFAULT_SHARE = 0.1                                   # of the project budget: what a command reserves without --need
OVERRIDABLE = ("project_gb", "min_free_gb", "session_temp_gb")
MACHINE_KEYS = ("min_free_gb", "session_temp_gb", "shared_caches_gb")
MACHINE_FILE = Path("/Library/Application Support/AgentOperations/storage.json" if sys.platform == "darwin"
                    else "/etc/agent-operations/storage.json")
# Always protected, in every automatic removal. A project's `protect` adds patterns; nothing removes one.
PROTECT = ("*.wav", "*.wave", "*.aif", "*.aiff", "*.flac", "*.caf", "*.mp3", "*.m4a", "*.ogg", "*.als", "*.logicx",
           "*.ptx", "*.rpp", "*.cpr", "*.blend", "*.kicad_sch", "*.kicad_pcb", "*.kicad_pro", "*.asc", "*.cir")
# Source files are never assumed to be generated. One is identified as a tool's own only inside a folder a build
# tool owns (GENERATED), in a tree its tool marked as a cache (CACHEDIR.TAG), or in a tool's output folder beside its
# manifest (BUILD_SIBLINGS). Any other source file makes its directory a cleanup candidate, not a removal.
GENERATED = {"CMakeFiles", "_deps", "node_modules", "JuceLibraryCode", ".next", ".nuxt", ".output", ".svelte-kit", ".turbo"}
SOURCE = ("*.c", "*.cc", "*.cpp", "*.cxx", "*.h", "*.hh", "*.hpp", "*.m", "*.mm", "*.swift", "*.rs", "*.py", "*.js",
          "*.jsx", "*.ts", "*.tsx", "*.vue", "*.dsp", "*.pd", "*.vult", "*.sch", "*.tex")
REPOSITORIES = (".git", ".hg", ".svn", ".jj")
NEVER = {".", ".git", STATE, "ops", "src", "source", "docs", "research"}
RECORD_TREES, RECORD_SUFFIXES, RECORD_BYTES = ("ops", "research"), (".json", ".md"), 2 * 2 ** 20
BUILD_EVIDENCE = {"CMakeCache.txt": "cmake", "CACHEDIR.TAG": "cache", ".ninja_log": "ninja", "build.ninja": "ninja"}
BUILD_SIBLINGS = {"target": ("Cargo.toml", "cargo"), "node_modules": ("package.json", "node"),
                  ".next": ("package.json", "next"), ".nuxt": ("package.json", "nuxt"), ".output": ("package.json", "nitro"),
                  "dist": ("package.json", "frontend"), ".svelte-kit": ("package.json", "svelte"),
                  ".turbo": ("package.json", "turbo"), "DerivedData": (None, "xcode")}
CACHES = ("~/.cargo/registry", "~/.cargo/git", "~/Library/Caches/Mozilla.sccache", "~/.cache/sccache",
          "~/Library/Caches/ccache", "~/.cache/ccache", "~/.ccache", "~/.npm/_cacache", "~/Library/pnpm/store",
          "~/.local/share/pnpm/store", "~/Library/Caches/Yarn", "~/.bun/install/cache")
EVICT = (("ccache", ["ccache", "--evict-older-than", "30d"]), ("npm", ["npm", "cache", "verify"]),
         ("pnpm", ["pnpm", "store", "prune"]))
LEASE_HOURS = 24.0
MEASURE_SECONDS = 120.0
CACHE_SECONDS = 600.0                                 # how long `preflight --cached` trusts a project measurement
CACHES_SECONDS = 6 * 3600.0                           # how long a measurement of the shared caches is trusted
MIN_HOLDER_AGE = 10.0                                 # a younger ancestor is a relay shell, not a session
EXIT = {"ok": 0, "warn": 0, "unknown": 2, "refuse": 3}
OVER_BUDGET, STOPPED = 124, 125
CANDIDATE = "cleanup candidate:"


class Unknown(Exception):
    """Something a verdict needs could not be established. Never treated as within budget."""


def _sibling(name: str):
    spec = importlib.util.spec_from_file_location(f"storage_guard_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ops, _identity = _sibling("artifact_ops"), _sibling("process_identity")
MARKER = _ops.MARKER


def number(value, what: str) -> float:
    """A finite number, zero or more. Booleans, NaN, infinities, negatives and text are refused wherever a size is read."""
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise Unknown(f"{what} must be a finite number, zero or more (got {value!r})")
    return float(value)


def gb_argument(text: str) -> float:
    try:
        return number(float(text), "a size in GB")
    except (ValueError, Unknown):
        raise argparse.ArgumentTypeError(f"{text!r} is not a finite number of GB, zero or more") from None


def measure(paths) -> dict:
    """{"allocated", "apparent"} bytes of the union of the paths, each inode once; Unknown when it cannot be walked."""
    try:
        m = _ops.measure([str(p) for p in paths], max_seconds=MEASURE_SECONDS)
    except _ops.Unmeasurable as e:
        raise Unknown(f"not measurable: {e}") from None
    return {"allocated": m["allocated"], "apparent": m["logical"]}


def free_bytes(path) -> int:
    try:
        st = os.statvfs(path)
    except OSError as e:
        raise Unknown(f"free space of {path} cannot be read: {e.strerror}") from None
    return st.f_bavail * st.f_frsize


def in_use(path) -> tuple[bool, str]:
    return _ops.in_use(path)


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60,
                          env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"})


def project_root(path) -> tuple[Path, bool]:
    """(the project folder, whether it is a git checkout). In a linked worktree the project is the primary checkout:
    one budget and one state for all of a repository's worktrees. A folder outside git is its own project. A git
    failure of any other kind is Unknown: it is never read as "not a checkout"."""
    path = Path(path).resolve()
    try:
        r = git(path, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir")
    except (OSError, subprocess.SubprocessError) as e:
        raise Unknown(f"git could not be asked about {path}: {e}") from None
    lines = r.stdout.splitlines()
    if r.returncode == 0 and len(lines) == 2:
        top, common = Path(lines[0]).resolve(), Path(lines[1]).resolve()
        return (common.parent if common.name == ".git" and common.parent.is_dir() else top), True
    if "not a git repository" in r.stderr and not any((p / ".git").exists() for p in (path, *path.parents)):
        return path, False
    raise Unknown(f"git could not be asked about {path}: {r.stderr.strip() or r.returncode}")


def project_paths(root: Path, in_git: bool) -> list[Path]:
    """What counts toward the project's budget: the checkout, and its linked worktrees wherever they are."""
    if not in_git:
        return [root]
    r = git(root, "worktree", "list", "--porcelain")
    if r.returncode != 0:
        raise Unknown(f"the worktrees of {root} cannot be listed: {r.stderr.strip()}")
    found = [Path(line[9:]).resolve() for line in r.stdout.splitlines() if line.startswith("worktree ")]
    return [root] + [p for p in found if p != root and root not in p.parents and p.is_dir()]


def ancestors() -> list[tuple[int, float | None]]:
    """(pid, age in seconds) of this process and its ancestors, nearest first."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,ppid=,etime="], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        raise Unknown(f"the process table cannot be read: {e}") from None
    table = {}
    for line in r.stdout.splitlines():
        f = line.split()
        if len(f) == 3 and f[0].isdigit() and f[1].isdigit():
            days, _, clock = f[2].rpartition("-")
            parts = clock.split(":")
            age = (int(days or 0) * 86400 + sum(int(x) * 60 ** i for i, x in enumerate(reversed(parts)))
                   if all(x.isdigit() for x in parts) and (days or "0").isdigit() else None)
            table[int(f[0])] = (int(f[1]), age)
    if r.returncode != 0 or os.getpid() not in table:
        raise Unknown("the process table cannot be read")
    out, pid = [], os.getpid()
    while pid in table and pid > 1 and pid not in [p for p, _ in out]:
        out.append((pid, table[pid][1]))
        pid = table[pid][0]
    return out


# ------------------------------------------------------------------------------------------------ configuration

def parse_config(text: str, where: str) -> dict:
    """A validated `ops/storage.json`. Raises Unknown: an invalid file is never read as "no limit"."""
    def refuse_constant(name):
        raise ValueError(f"{name} is not a number")
    try:
        data = json.loads(text, parse_constant=refuse_constant)
    except ValueError as e:
        raise Unknown(f"{where} is not valid JSON: {e}") from None
    if not isinstance(data, dict) or data.get("kind") != "storage" or data.get("version") != 1:
        raise Unknown(f"{where} is not a version 1 storage record")
    unknown = set(data) - {"kind", "version", "profile", "overrides", "disposable", "protect", "max_build_trees"}
    if unknown:
        raise Unknown(f"{where} has unknown keys: {', '.join(sorted(unknown))}")
    if data.get("profile", DEFAULT_PROFILE) not in PROFILES:
        raise Unknown(f"{where} names an unknown profile: use one of {', '.join(sorted(PROFILES))}")
    over = data.get("overrides", {})
    if not isinstance(over, dict) or set(over) - {*OVERRIDABLE, "justification"}:
        raise Unknown(f"{where}: overrides may set {', '.join(OVERRIDABLE)}, with a justification")
    numbers = {k: number(v, f"{where}: the override {k}") for k, v in over.items() if k != "justification"}
    if numbers and not (isinstance(over.get("justification"), str) and over["justification"].strip()):
        raise Unknown(f"{where}: an override needs a recorded justification")
    for key in ("disposable", "protect"):
        if not (isinstance(data.get(key, []), list) and all(isinstance(x, str) and x for x in data.get(key, []))):
            raise Unknown(f"{where}: {key} is a list of strings")
    for rel in data.get("disposable", []):
        parts = Path(rel).parts
        if Path(rel).is_absolute() or ".." in parts or not parts or parts[0] in NEVER or rel != Path(rel).as_posix():
            raise Unknown(f"{where}: {rel!r} cannot be classified as disposable (a relative folder below the project, "
                          "never the project itself, its source, records, research or repository)")
    trees = data.get("max_build_trees", DEFAULTS["max_build_trees"])
    if type(trees) is not int or trees < 1:
        raise Unknown(f"{where}: max_build_trees is a whole number, one or more")
    return data


def tighter(key: str, a: float, b: float) -> float:
    return max(a, b) if key == "min_free_gb" else min(a, b)


def machine_config(path: Path | None = None) -> tuple[dict, bool]:
    """(the machine file's values, whether it may relax a default). It may when the user who runs this can write
    neither the file nor its folder: then it was put there with rights an agent session does not have."""
    path = MACHINE_FILE if path is None else path
    if not path.exists():
        return {}, False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("caches", []), list):
            raise ValueError("not a machine storage file")
        for key in MACHINE_KEYS:
            if key in data:
                number(data[key], key)
    except (OSError, ValueError, Unknown) as e:
        raise Unknown(f"{path} is not a valid machine storage file: {e}") from None
    return data, not (os.access(path, os.W_OK) or os.access(path.parent, os.W_OK))


def base_limits(machine: tuple[dict, bool]) -> dict:
    """What applies with no project file: the defaults, as the machine file changes them."""
    values, may_relax = machine
    out = {k: float(DEFAULTS[k]) for k in MACHINE_KEYS}
    for key in MACHINE_KEYS:
        if key in values:
            out[key] = float(values[key]) if may_relax else tighter(key, out[key], float(values[key]))
    out["project_gb"], out["max_build_trees"] = PROFILES[DEFAULT_PROFILE], DEFAULTS["max_build_trees"]
    return out


def wanted(config: dict | None, base: dict) -> dict:
    """The limits a project file asks for."""
    out, config = dict(base), config or {}
    if "profile" in config:
        out["project_gb"] = PROFILES[config["profile"]]
    out.update({k: float(v) for k, v in config.get("overrides", {}).items() if k != "justification"})
    out["max_build_trees"] = config.get("max_build_trees", base["max_build_trees"])
    return out


def tightened(limits: dict, other: dict) -> dict:
    """limits, with every budget value at the tighter of the two."""
    return {**limits, **{k: tighter(k, limits[k], other[k]) for k in (*MACHINE_KEYS, "project_gb")}}


def digest(config: dict | None) -> str:
    """The identity of what an authorization covers: the profile, the override values and the disposable folders."""
    config = config or {}
    body = {"profile": config.get("profile", DEFAULT_PROFILE), "disposable": sorted(config.get("disposable", [])),
            "overrides": {k: float(v) for k, v in config.get("overrides", {}).items() if k != "justification"}}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def approvals(root: Path) -> list[dict]:
    path = root / STATE / "storage" / "approvals.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        found = data["approvals"]
        if data.get("kind") != "storage-approvals" or not all(
                isinstance(a, dict) and isinstance(a.get("digest"), str) and isinstance(a.get("authorization"), dict)
                and a["authorization"].get("source") == "owner-session" for a in found):
            raise ValueError("not a list of owner authorizations")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unknown(f"{path.relative_to(root)} cannot be read ({e}): no relaxation is in force") from None
    return found


def committed_config(root: Path, in_git: bool) -> tuple[dict | None, dict | None]:
    """(the committed `ops/storage.json`, the working copy). Outside git there is no commit: both are the file."""
    rel = "ops/storage.json"
    file = root / rel
    working = parse_config(file.read_text(encoding="utf-8"), rel) if file.is_file() else None
    if not in_git:
        return working, working
    listed = git(root, "ls-tree", "--name-only", "HEAD", "--", rel)
    if listed.returncode != 0 and "not a valid object name" not in listed.stderr.lower():
        raise Unknown(f"git could not read the committed {rel}: {listed.stderr.strip()}")
    if not listed.stdout.strip():
        return None, working
    shown = git(root, "show", f"HEAD:{rel}")
    if shown.returncode != 0:
        raise Unknown(f"git could not read the committed {rel}: {shown.stderr.strip()}")
    return parse_config(shown.stdout, f"the committed {rel}"), working


def effective(root: Path, in_git: bool, machine=None) -> dict:
    """{"limits": GB values, "profile", "disposable", "protect", "notes", "caches"} for a project. Raises Unknown.
    machine: None reads the machine file; a dict is taken as an owner-installed one (the test seam)."""
    machine = machine_config() if machine is None else (machine, True) if isinstance(machine, dict) else machine
    rel, notes = "ops/storage.json", []
    base = base_limits(machine)
    if machine[0] and not machine[1]:
        notes.append(f"{MACHINE_FILE} is writable by this user: it can tighten the defaults, not relax them")
    committed, working = committed_config(root, in_git)
    want = wanted(committed, base)
    approved = committed is not None and any(a["digest"] == digest(committed) for a in approvals(root))
    relaxed = [k for k in OVERRIDABLE if want[k] != tighter(k, want[k], base[k])] + (
        ["disposable"] if (committed or {}).get("disposable") else [])
    limits = want if approved else tightened(want, base)
    if relaxed and not approved:
        notes.append(f"{rel} relaxes {', '.join(relaxed)}: not in force. A commit does not authorize it; the owner "
                     "authorizes this exact content with `storage_guard.py authorize --owner-quote TEXT --by ID`")
    if working != committed:
        if working is not None:
            limits = tightened(limits, wanted(working, base))
        notes.append(f"{rel} differs from its committed version: only what tightens applies before it is committed")
    if committed is None and working is None:
        notes.append(f"no {rel}: the {DEFAULT_PROFILE} profile's defaults apply")
    record = root / STATE / "budget" / "project.json"         # limits declared with budget.py: they can only tighten
    if record.is_file():
        try:
            declared = json.loads(record.read_text(encoding="utf-8"))["storage"]["limits"]
            gib = 2 ** 30 / GB
            for theirs, ours in (("retained_gib", "project_gb"), ("min_free_gib", "min_free_gb"), ("scratch_gib", "session_temp_gb")):
                if theirs in declared:
                    value = number(declared[theirs], f"{theirs} in the project's budget record") * gib
                    if tighter(ours, limits[ours], value) != limits[ours]:
                        limits[ours] = value
                        notes.append(f"{theirs}={declared[theirs]:g} from the project's budget record applies")
                    elif value != limits[ours]:
                        notes.append(f"{theirs}={declared[theirs]:g} in the project's budget record is more generous "
                                     f"than {limits[ours]:g} GB and does not relax it: authorize an override instead")
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise Unknown(f"the project's budget record cannot be read: {e}") from None
    profile = (committed or {}).get("profile", DEFAULT_PROFILE)
    listed = (committed or {}).get("disposable", []) if approved else []
    return {"limits": limits, "profile": profile if approved or PROFILES[profile] <= base["project_gb"] else DEFAULT_PROFILE,
            "disposable": [d for d in listed if working is None or d in working.get("disposable", [])],
            "protect": sorted({*PROTECT, *(p.lower() for c in (committed, working) if c for p in c.get("protect", []))}),
            "notes": notes, "caches": list(machine[0].get("caches", []))}


def authorize(root, quote: str, by: str) -> dict:
    """Record the owner's authorization of the committed `ops/storage.json`, bound to its content. The words are the
    owner's, given in this session; this tool cannot verify them and records them as that."""
    root, in_git = project_root(root)
    committed, working = committed_config(root, in_git)
    if committed is None:
        raise Unknown("there is no committed ops/storage.json to authorize" if in_git else "there is no ops/storage.json to authorize")
    if working != committed:
        raise Unknown("ops/storage.json differs from its committed version: commit it first, so that what is "
                      "authorized is what is recorded")
    if not (isinstance(quote, str) and quote.strip()) or not isinstance(by, str):
        raise Unknown("an authorization needs the owner's words (--owner-quote) and who gave them (--by)")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    reference = {"level": "R2", "scope": f"storage configuration {digest(committed)[:16]} of {root.name}",
                 "source": "owner-session", "by": by, "ref": f"owner session of {stamp[:10]}", "quote": quote.strip(),
                 "granted": stamp, "expires": "until revoked"}
    records, problems = _sibling("operational_records"), []
    try:
        records.Checker(records.load_formats()).check_object(reference, "authorization-reference", "authorization", problems)
    except (OSError, ValueError) as e:
        raise Unknown(f"the record formats cannot be read: {e}") from None
    if problems:
        raise Unknown("; ".join(problems))
    with state(root / STATE / "storage", root):
        found = [a for a in approvals(root) if a["digest"] != digest(committed)]
        found.append({"digest": digest(committed), "authorization": reference})
        path = root / STATE / "storage" / "approvals.json"
        tmp = path.with_name(f".tmp-{secrets.token_hex(4)}")
        tmp.write_text(json.dumps({"kind": "storage-approvals", "version": 1, "approvals": found}, indent=2) + "\n")
        os.replace(tmp, path)
    return {"authorized": digest(committed), "by": by, "limits": effective(root, in_git)["limits"],
            "note": "recorded as the owner's words in this session: a cooperative, auditable record, not authenticated "
                    "permission. This tool cannot verify the quotation. It covers this exact content; a changed file "
                    "needs a new authorization"}


# ------------------------------------------------------------------------------------- shared state, under a lock

def machine_state_dir() -> Path:
    return Path.home() / ".local" / "state" / "agent-operations" / "storage"


@contextmanager
def state(folder: Path, ignore_in: Path | None = None):
    """A state file (reservations, sessions, measurements), read and written under one lock, so that concurrent
    sessions cannot both take the same remainder. Everything read back is validated: malformed state is Unknown."""
    if fcntl is None:
        raise Unknown("file locking is unavailable on this platform: budgets cannot be shared between sessions")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if ignore_in is not None and not (ignore_in / STATE / ".gitignore").exists():
            (ignore_in / STATE / ".gitignore").write_text("*\n")
        fd = os.open(folder / "lock", os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as e:
        raise Unknown(f"the storage state in {folder} cannot be opened: {e}") from None
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise Unknown(f"the storage state in {folder} stayed locked for 30 s") from None
                time.sleep(0.02)
        path = folder / "state.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if not isinstance(data, dict) or not isinstance(data.get("reservations", []), list) \
                    or not isinstance(data.get("sessions", {}), dict):
                raise ValueError("not a storage state")
            for r in data.get("reservations", []):
                number(r.get("gb") if isinstance(r, dict) else None, "a reservation")
                number(r.get("until"), "a reservation's end")
            for s in data.get("sessions", {}).values():
                number(s.get("lease_until") if isinstance(s, dict) else None, "a session's lease")
                if not isinstance(s.get("holder"), dict) or set(s["holder"]) != {"pid", "start", "host", "boot"}:
                    raise ValueError("a session without a holder")
        except (OSError, ValueError, Unknown) as e:
            raise Unknown(f"the storage state is malformed ({e}): nothing is reserved or cleaned against it; move "
                          f"{path} aside once no session is running") from None
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            tmp = folder / f".tmp-{secrets.token_hex(4)}"
            tmp.write_text(json.dumps(data, indent=2) + "\n")
            os.replace(tmp, path)
    finally:
        os.close(fd)


def live_reservations(data: dict, now: float | None = None) -> list[dict]:
    """Reservations that still count; the others are dropped: past their time, or held by a process that provably died
    (an interrupted session). One whose holder cannot be judged keeps counting until its time is up."""
    now, local = time.time() if now is None else now, _identity.here()
    keep = [r for r in data.get("reservations", []) if r["until"] > now and _identity.liveness(
        r.get("pid"), r.get("start"), r.get("host"), r.get("boot"), local)[0] != "dead"]
    if keep != data.get("reservations", []):
        data["reservations"] = keep
    return keep


def holder_record(pid: int) -> dict:
    local = _identity.here()
    return {"pid": pid, "start": _identity.process_start(pid), "host": local["host"], "boot": local["boot"]}


def reserve(data: dict, rid: str, gb: float, project: str, session: str | None, hours: float = 12.0) -> None:
    data.setdefault("reservations", []).append({"id": rid, "gb": number(gb, "a reservation"), "project": project,
                                                "session": session, **holder_record(os.getpid()),
                                                "until": time.time() + hours * 3600})


def release(folder: Path, rid: str | None) -> None:
    if rid:
        with state(folder) as data:
            data["reservations"] = [r for r in data.get("reservations", []) if r.get("id") != rid]


# ------------------------------------------------------------------------------------------------------ sessions

def scratch_dir(root: Path, sid: str) -> Path:
    if not sid or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in sid):
        raise Unknown(f"invalid session ID {sid!r}: letters, digits, - and _")
    return root / STATE / "scratch" / f"session-{sid}"


def session_start(root, sid: str | None = None, lease_hours: float = LEASE_HOURS, holder_pid: int | None = None) -> dict:
    """Create a session's scratch directory, or renew its lease. The session is owned by a process: the one named, or
    the nearest ancestor old enough to be a session and not a relay shell. Only that process and its descendants may
    clean it or renew it while it lives."""
    root, _ = project_root(root)
    sid = sid or secrets.token_hex(6)
    folder, line = scratch_dir(root, sid), ancestors()
    pids = [p for p, _ in line]
    if holder_pid is not None and holder_pid not in pids:
        raise Unknown(f"--holder-pid {holder_pid} is not this process or one of its ancestors")
    with state(root / STATE / "storage", root) as data:
        known = data.setdefault("sessions", {}).get(sid)
        alive = _identity.liveness(**known["holder"])[0] if known else None
        if known and alive != "dead" and known["holder"]["pid"] not in pids:
            raise Unknown(f"session {sid} belongs to another live session (process {known['holder']['pid']})")
        if known is None and folder.exists():
            raise Unknown(f"{folder.relative_to(root)} exists and is not a recorded session: it is not adopted")
        if holder_pid is None:
            holder_pid = known["holder"]["pid"] if alive == "live" else next(
                (p for p, age in line[1:] if age is not None and age >= MIN_HOLDER_AGE), None)
        if holder_pid is None:
            raise Unknown("no long-lived ancestor process was found to own the session: name it with --holder-pid")
        folder.mkdir(parents=True, exist_ok=True)
        st = os.lstat(folder)
        (folder / MARKER).write_text(json.dumps({"kind": "session-scratch", "id": f"session-{sid}"}) + "\n")
        record = {"created": time.time(), "free_at_start": free_bytes(root), **(known or {}), "dev": st.st_dev,
                  "ino": st.st_ino, "holder": holder_record(holder_pid), "lease_until": time.time() + lease_hours * 3600}
        data["sessions"][sid] = record
    return {"id": sid, "scratch": str(folder), "holder_pid": holder_pid, "lease_until": record["lease_until"],
            "free_at_start": record["free_at_start"]}


def session_report(root, sid: str) -> dict:
    """What a session's scratch holds, and the volume's net change since it started (every other writer included)."""
    root, _ = project_root(root)
    folder = scratch_dir(root, sid)
    with state(root / STATE / "storage", root) as data:
        record = data.get("sessions", {}).get(sid)
    if record is None:
        raise Unknown(f"session {sid} is not recorded in this project")
    return {"id": sid, **{f"scratch_{k}": v for k, v in measure([folder]).items()},
            "volume_net_change": record["free_at_start"] - free_bytes(root),
            "note": "volume_net_change is the fall in free space since the session started: it includes every other writer"}


# ------------------------------------------------------------------------------------------------------ preflight

def caches_measured(extra=(), home: Path | None = None, sizes=measure) -> dict:
    home, rows, unknown = home or Path.home(), [], []
    for raw in (*CACHES, *extra):
        path = Path(str(raw).replace("~", str(home), 1))
        if path.is_dir():
            try:
                rows.append({"path": str(path), "allocated_gb": sizes([path])["allocated"] / GB})
            except Unknown as e:
                unknown.append(f"{path}: {e}")
    return {"total_gb": sum(r["allocated_gb"] for r in rows), "caches": rows, "unknown": unknown, "at": time.time()}


def caches_known(extra=(), sizes=measure) -> dict:
    """The shared caches' size, measured at most every CACHES_SECONDS and kept in the machine's state. The walk is done
    outside the lock."""
    folder = machine_state_dir()
    with state(folder) as data:
        last = data.get("caches")
    if not isinstance(last, dict) or last.get("unknown") or \
            time.time() - number(last.get("at"), "the caches' measurement time") > CACHES_SECONDS:
        last = caches_measured(extra, sizes=sizes)
        if not last["unknown"]:                       # a failed measurement is tried again, not remembered
            with state(folder) as data:
                data["caches"] = last
    number(last.get("total_gb"), "the caches' size")
    return last


def caches_problem(known: dict, limit: float) -> tuple[str, str] | None:
    """(verdict, reason) when the shared caches are over their budget, near it or unmeasured; None within it."""
    if known["unknown"]:
        return "unknown", "the shared caches could not be measured: " + "; ".join(known["unknown"])
    if known["total_gb"] > limit:
        return "refuse", (f"the shared caches hold {known['total_gb']:.1f} GB, over their budget of {limit:g} GB: run "
                          "`storage_guard.py caches --evict`; what no tool evicts (Cargo's registry) is the owner's to "
                          "prune, or to budget in the machine file")
    if known["total_gb"] > WARN_AT * limit:
        return "warn", f"the shared caches hold {known['total_gb']:.1f} GB of {limit:g} GB"
    return None


def preflight(root, need_gb: float | None = 0.0, session: str | None = None, cached: bool = False, machine=None,
              free=free_bytes, sizes=measure, reserve_as: str | None = None, cache_sizes=measure) -> dict:
    """{"verdict": "ok"|"warn"|"refuse"|"unknown", "reasons", "limits", "measured", "reservation"}.

    need_gb: what the operation about to start is expected to add; None reserves the default share of the budget, or
    what is left of it. With reserve_as (a new reservation ID), a passing check reserves that amount under the lock,
    for this process, in the project's state and in the machine's, so that the next session sees it."""
    out = {"verdict": "ok", "reasons": [], "limits": {}, "measured": {}, "reservation": None, "project": str(root)}

    def worse(verdict: str, why: str) -> None:
        rank = ("ok", "warn", "unknown", "refuse")
        out["verdict"] = max(out["verdict"], verdict, key=rank.index)
        out["reasons"].append(why)

    try:
        root, in_git = project_root(root)
        out["project"] = str(root)
        cfg = effective(root, in_git, machine)
        limits = out["limits"] = cfg["limits"]
        out["profile"], out["reasons"] = cfg["profile"], list(cfg["notes"])
        paths = project_paths(root, in_git)
        out["cache_folders"] = cfg["caches"]
        try:
            why = caches_problem(caches_known(cfg["caches"], cache_sizes), limits["shared_caches_gb"])
            if why:
                worse(*why)
        except Unknown as e:
            worse("unknown", f"the shared caches' budget could not be checked ({e})")
        with ExitStack() as stack:
            data = stack.enter_context(state(root / STATE / "storage", root))
            held = sum(r["gb"] for r in live_reservations(data))
            last = data.get("measured")
            if cached and isinstance(last, dict) and time.time() - number(last.get("at"), "a measurement time") < CACHE_SECONDS:
                size = last
            else:
                size = data["measured"] = {**sizes(paths), "at": time.time()}
            # The machine's lock is held from reading the other projects' reservations to recording this one, so two
            # projects cannot both take the same free space. Order everywhere: the project's lock, then the machine's.
            try:
                mdata = stack.enter_context(state(machine_state_dir()))
                elsewhere = sum(r["gb"] for r in live_reservations(mdata) if r.get("project") != str(root))
            except Unknown as e:
                mdata, elsewhere = None, 0.0
                worse("unknown", f"the machine's shared state is not available ({e}): what other projects reserved "
                                 "cannot be counted, so the minimum free space cannot be established")
            avail, used = free(root), number(size["allocated"], "a measurement") / GB
            room = max(0.0, limits["project_gb"] - used - held)
            need = min(DEFAULT_SHARE * limits["project_gb"], room) if need_gb is None else number(need_gb, "the need")
            out["measured"] = {"allocated_gb": used, "apparent_gb": size["apparent"] / GB, "free_gb": avail / GB,
                               "reserved_gb": held, "reserved_elsewhere_gb": elsewhere, "need_gb": need,
                               "measured_at": size["at"], "worktrees": len(paths) - 1}
            if avail / GB - held - elsewhere - need < limits["min_free_gb"]:
                worse("refuse", f"free space {avail / GB:.1f} GB less {held + elsewhere + need:.2f} GB reserved or needed "
                                f"is below the minimum of {limits['min_free_gb']:g} GB")
            if used > limits["project_gb"]:
                worse("refuse", f"the project already holds {used:.2f} GB allocated, over its {cfg['profile']} budget "
                                f"of {limits['project_gb']:g} GB: clean disposable artifacts, or have the owner "
                                "authorize a justified override")
            elif used + held + need > limits["project_gb"] * (1 + 1e-9):
                worse("refuse", f"{used:.2f} GB allocated + {held:.2f} GB reserved by running work + {need:.2f} GB "
                                f"needed would pass the budget of {limits['project_gb']:g} GB")
            elif used + held + need > WARN_AT * limits["project_gb"]:
                worse("warn", f"{used + held + need:.2f} GB of the {limits['project_gb']:g} GB budget would be in use "
                              f"(warning at {WARN_AT:.0%})")
            if session:
                temp = sizes([scratch_dir(root, session)])["allocated"] / GB
                out["measured"]["session_temp_gb"] = temp
                if temp > limits["session_temp_gb"]:
                    worse("refuse", f"this session's temporary artifacts hold {temp:.2f} GB, over the "
                                    f"{limits['session_temp_gb']:g} GB allowed: run `clean --session {session}`")
                elif temp > WARN_AT * limits["session_temp_gb"]:
                    worse("warn", f"this session's temporary artifacts hold {temp:.2f} GB of {limits['session_temp_gb']:g} GB")
            if reserve_as and out["verdict"] in ("ok", "warn"):
                reserve(data, reserve_as, need, str(root), session)
                reserve(mdata, reserve_as, need, str(root), session)
                out["reservation"] = reserve_as
    except Unknown as e:
        worse("unknown", str(e))
    return out


def show(result: dict, out=sys.stdout) -> None:
    print(f"storage: {result['verdict']}", file=out)
    m, lim = result.get("measured", {}), result.get("limits", {})
    if m:
        print(f"project: {m['allocated_gb']:.2f} GB allocated ({m['apparent_gb']:.2f} GB apparent) of "
              f"{lim['project_gb']:g} GB ({result.get('profile')}); free {m['free_gb']:.1f} GB, minimum "
              f"{lim['min_free_gb']:g} GB; reserved by running work {m['reserved_gb']:.2f} GB here, "
              f"{m['reserved_elsewhere_gb']:.2f} GB in other projects", file=out)
    for line in result["reasons"]:
        print(f"note: {line}", file=out)


# ------------------------------------------------------------------------------------------------------------ run

def signal_group(pgid: int, sig: int) -> bool:
    """Whether the process group exists (sig 0) or was signalled. A group of exited, unreaped processes answers
    "not permitted" on macOS: that is not a living group."""
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def run(root, command: list[str], need_gb: float | None = None, session: str | None = None, machine=None,
        free=free_bytes, sizes=measure, interval: float = 1.0, out=sys.stderr, cwd=None, cache_sizes=measure) -> int:
    """Check, reserve, run the command in its own process group, watch free space and growth, stop the group when a
    budget is reached, and judge the final measurement against every limit. Without need_gb the command reserves the
    default share. The room other running commands reserved is protected: this one is stopped before it takes it."""
    cwd = Path(cwd or os.getcwd()).resolve()
    rid = secrets.token_hex(6)
    pre = preflight(root, need_gb, session, machine=machine, free=free, sizes=sizes, reserve_as=rid, cache_sizes=cache_sizes)
    show(pre, out)
    if EXIT[pre["verdict"]]:
        print(f"storage: not started ({pre['verdict']}): {' '.join(command)}", file=out)
        return EXIT[pre["verdict"]]
    root = Path(pre["project"])
    folder, mfolder = root / STATE / "storage", machine_state_dir()
    stopped, warned, last_look, look_cost, proc, paths = None, False, 0.0, 0.0, None, [root]
    limits, before = pre["limits"], pre["measured"]

    def leave(signum, frame):
        raise KeyboardInterrupt(f"signal {signum}")

    handlers = {}
    try:
        for sig in (signal.SIGTERM, signal.SIGHUP):
            handlers[sig] = signal.signal(sig, leave)     # a terminated monitor takes its command with it
    except ValueError:
        pass                                              # not the main thread: only the default handling applies
    try:
        try:
            free0 = free(root)
            paths = project_paths(*project_root(root))
            if not any(cwd == p or p in cwd.parents for p in paths):
                raise Unknown(f"the command would run in {cwd}, outside the monitored project {root}. Run it from "
                              "inside the project, or name that project with --project")
            env = dict(os.environ)
            if session:
                session_start(root, session)
                env.update({k: str(scratch_dir(root, session)) for k in ("TMPDIR", "TMP", "TEMP")})
        except Unknown as e:
            print(f"storage: not started (unknown): {e}", file=out)
            return EXIT["unknown"]
        try:
            proc = subprocess.Popen(command, env=env, cwd=cwd, start_new_session=True)
        except OSError as e:
            print(f"storage: {command[0]} could not be started: {e}", file=out)
            return 127
        while proc.poll() is None:
            time.sleep(interval)
            if proc.poll() is not None:
                break                                 # it ended meanwhile: the final measurement judges it
            try:
                if free(root) / GB < limits["min_free_gb"]:
                    stopped = f"free space fell below the minimum of {limits['min_free_gb']:g} GB"
                elif time.monotonic() - last_look >= max(5 * interval, 20 * look_cost):   # walking stays near 5 % of the time
                    t0 = time.monotonic()
                    used = sizes(paths)["allocated"] / GB
                    with state(folder) as data:
                        others = sum(r["gb"] for r in live_reservations(data) if r.get("id") != rid)
                    look_cost, last_look = time.monotonic() - t0, time.monotonic()
                    if used > limits["project_gb"]:
                        stopped = f"the project reached {used:.3f} GB, over its budget of {limits['project_gb']:g} GB"
                    elif used + others > limits["project_gb"]:
                        stopped = (f"the project reached {used:.3f} GB, and the remaining {others:.3f} GB of its "
                                   f"{limits['project_gb']:g} GB budget is reserved by other running work")
                    elif used > WARN_AT * limits["project_gb"] and not warned:
                        warned = True
                        print(f"storage: warning: {used:.3f} GB of {limits['project_gb']:g} GB in use", file=out)
                    if session and not stopped:
                        temp = sizes([scratch_dir(root, session)])["allocated"] / GB
                        if temp > limits["session_temp_gb"]:
                            stopped = f"the session's temporary artifacts reached {temp:.3f} GB, over {limits['session_temp_gb']:g} GB"
            except Unknown as e:
                stopped = f"monitoring was lost ({e})"
            if stopped:
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    if not signal_group(proc.pid, sig):
                        break
                    try:
                        proc.wait(timeout=2)
                        break
                    except subprocess.TimeoutExpired:
                        continue
        if signal_group(proc.pid, 0):
            if stopped:
                signal_group(proc.pid, signal.SIGKILL)    # what the stopped command left in its group
            else:
                print(f"storage: the command ended, and processes it started are still running (process group "
                      f"{proc.pid}): they are no longer watched, and what they write is seen only by the next check", file=out)
    finally:
        for sig, old in handlers.items():
            signal.signal(sig, old)
        if proc is not None and proc.poll() is None:  # interrupted: the command does not outlive its monitor
            signal_group(proc.pid, signal.SIGKILL)
            proc.wait()
        for where in (folder, mfolder):
            try:
                release(where, rid)
            except Unknown:
                pass                                  # the reservation then ends with this process
    over, status = [], proc.returncode
    try:
        after = sizes(paths)
        with state(folder) as data:
            data["measured"] = {**after, "at": time.time()}
        used, avail = after["allocated"] / GB, free(root)
        print(f"storage: this command: allocated {used - before['allocated_gb']:+.3f} GB, apparent "
              f"{after['apparent'] / GB - before['apparent_gb']:+.3f} GB, volume free space {(avail - free0) / GB:+.3f} GB "
              "(the volume's figure includes every other writer)", file=out)
        if used > limits["project_gb"]:
            over.append(f"the project holds {used:.3f} GB, over its budget of {limits['project_gb']:g} GB")
        if avail / GB < limits["min_free_gb"]:
            over.append(f"free space is {avail / GB:.1f} GB, below the minimum of {limits['min_free_gb']:g} GB")
        if session:
            temp = sizes([scratch_dir(root, session)])["allocated"] / GB
            if temp > limits["session_temp_gb"]:
                over.append(f"the session's temporary artifacts hold {temp:.3f} GB, over {limits['session_temp_gb']:g} GB")
        found = caches_measured(pre["cache_folders"], sizes=cache_sizes)      # a build fills them: judged again, now
        why = caches_problem(found, limits["shared_caches_gb"])
        if why and why[0] == "unknown":
            raise Unknown(why[1])
        with state(mfolder) as data:
            data["caches"] = found
        if why and why[0] == "refuse":
            over.append(why[1])
    except Unknown as e:
        print(f"storage: the end could not be measured ({e}): its growth is unknown, not zero. The command's own "
              f"status was {status}", file=out)
        return STOPPED if stopped else EXIT["unknown"]
    if stopped:
        print(f"storage: stopped the command: {stopped}. Partial output was kept; nothing was deleted", file=out)
        return STOPPED
    if over:
        print(f"storage: over budget after the command ended (its own status was {status}): {'; '.join(over)}. Between "
              "two looks a burst is not prevented, only found. Nothing was deleted", file=out)
        return OVER_BUDGET
    return status


# ----------------------------------------------------------------------------------------------------------- scan

def scan(root, sizes=measure) -> dict:
    """Build trees (by evidence, not by name alone), worktrees beyond the primary checkout, and files in build trees
    that look unique. Read-only: it proposes nothing for removal."""
    root, in_git = project_root(root)
    cfg = effective(root, in_git)
    builds, findings = [], []
    stack = [(root, 0)]
    while stack:
        folder, depth = stack.pop()
        try:
            entries = [e for e in os.scandir(folder) if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for e in entries:
            if e.name in REPOSITORIES or e.name == STATE:
                continue
            path = Path(e.path)
            kind = next((k for f, k in BUILD_EVIDENCE.items() if (path / f).exists()), None)
            sibling = BUILD_SIBLINGS.get(e.name)
            if not kind and sibling and (sibling[0] is None or (path.parent / sibling[0]).exists()):
                kind = sibling[1]
            if kind:
                try:
                    size = sizes([path])
                except Unknown:
                    size = None
                unique = sorted(str(p.relative_to(root)) for p in path.rglob("*") if p.is_file() and not p.is_symlink()
                                and any(fnmatch.fnmatch(p.name.lower(), pat) for pat in cfg["protect"]))[:20]
                builds.append({"path": str(path.relative_to(root)), "kind": kind, "unique_looking": unique,
                               "allocated_gb": None if size is None else size["allocated"] / GB,
                               "classified_disposable": str(path.relative_to(root)) in cfg["disposable"]})
            elif depth < 3:
                stack.append((path, depth + 1))
    trees = [b for b in builds if b["kind"] in ("cmake", "ninja", "cargo", "xcode")]
    if len(trees) > cfg["limits"]["max_build_trees"]:
        findings.append(f"{len(trees)} build trees, more than the {cfg['limits']['max_build_trees']} this project keeps: "
                        "keep the active configurations and retire the others")
    for b in builds:
        if b["allocated_gb"] is not None and b["allocated_gb"] > 0.5 * cfg["limits"]["project_gb"]:
            findings.append(f"{b['path']} alone holds {b['allocated_gb']:.2f} GB, over half the project's budget")
        if b["unique_looking"]:
            findings.append(f"{b['path']} holds {len(b['unique_looking'])} files that look unique (such as "
                            f"{b['unique_looking'][0]}): move them out of the build tree before it is cleaned")
    worktrees = []
    if in_git:
        blocks = git(root, "worktree", "list", "--porcelain").stdout.strip().split("\n\n")
        for block in blocks[1:]:
            fields = dict(line.partition(" ")[::2] for line in block.splitlines() if line)
            path = Path(fields.get("worktree", ""))
            dirty = git(path, "status", "--porcelain").stdout.strip() if path.is_dir() else None
            merged = git(root, "branch", "--contains", fields.get("HEAD", ""), "--format=%(refname:short)").stdout.split()
            worktrees.append({"path": str(path), "branch": fields.get("branch", "(detached)"), "missing": not path.is_dir(),
                              "uncommitted": None if dirty is None else bool(dirty), "head_on_branches": merged})
            findings.append(f"worktree {path}: " + ("its folder is gone (git worktree prune)" if not path.is_dir() else
                            "has uncommitted work" if dirty else "is clean; remove it with a plain `git worktree remove` "
                            "once its investigation has concluded and its commits are pushed"))
    return {"project": str(root), "builds": builds, "worktrees": worktrees, "findings": findings}


# ---------------------------------------------------------------------------------------------------------- clean

def removal_problem(root: Path, path: Path, in_git: bool, protect, use=in_use) -> str | None:
    """Why a directory must not be removed automatically, or None. The same tests for every candidate, with no way to
    switch one off: any doubt, an incomplete inspection or a failed git query refuses."""
    try:
        if not stat.S_ISDIR(os.lstat(path).st_mode):
            return "not a real directory (or it is a symlink)"
        real = Path(os.path.realpath(path))
        if real == root or root not in real.parents or real != root / path.relative_to(root):
            return "it does not resolve to a folder inside the project"
        rel = real.relative_to(root).as_posix()
        if in_git:
            listed = git(root, "ls-files", "-z", "--cached", "--", rel)
            if listed.returncode != 0:
                return f"git could not list what it tracks there ({listed.stderr.strip() or listed.returncode})"
            if listed.stdout:
                return (f"git's index holds {listed.stdout.split(chr(0))[0]}: tracked or staged files are never "
                        "removed automatically")
            ignored = git(root, "check-ignore", "-q", rel + "/probe").returncode
            if ignored == 1:
                return "git does not ignore it: only ignored, untracked artifacts are disposable"
            if ignored != 0:
                return "git could not say whether it is ignored"
        errors, kept, unidentified = [], [], []
        sibling = BUILD_SIBLINGS.get(real.name)
        owned = (real / "CACHEDIR.TAG").is_file() or bool(sibling and sibling[0] and (real.parent / sibling[0]).is_file())
        for folder, dirs, files in os.walk(real, onerror=errors.append, followlinks=False):
            for name in dirs + files:
                if name in REPOSITORIES:
                    return f"it holds a repository ({Path(folder, name).relative_to(root)})"
                if any(fnmatch.fnmatch(name.lower(), pat) for pat in protect):
                    kept.append(str(Path(folder, name).relative_to(root)))
                elif name in files and not owned and any(fnmatch.fnmatch(name.lower(), pat) for pat in SOURCE) \
                        and not GENERATED & set(Path(folder).relative_to(real).parts):
                    unidentified.append(str(Path(folder, name).relative_to(root)))
        if errors:
            return f"it could not be inspected completely ({errors[0]})"
        if kept:
            return (f"it holds {len(kept)} file(s) that look like recordings, sessions or design sources "
                    f"({', '.join(sorted(kept)[:3])}): automatic cleanup never removes these. Delete the ones this "
                    "session made itself, move the others out, or have the owner decide")
        if unidentified:
            return (f"{CANDIDATE} it holds {len(unidentified)} source file(s) that nothing identifies as generated "
                    f"({', '.join(sorted(unidentified)[:3])}). It was not removed: look at them, move out what is "
                    "unique, then clean again or remove it through workspace-housekeeping's manifest")
        for tree in RECORD_TREES:                     # release and provenance records: what they name is evidence
            if not (root / tree).is_dir():
                continue
            for folder, dirs, files in os.walk(root / tree, onerror=errors.append, followlinks=False):
                for name in files:
                    file = Path(folder, name)
                    if file.suffix.lower() not in RECORD_SUFFIXES or file == root / "ops" / "storage.json" or real in file.parents:
                        continue
                    if file.stat().st_size > RECORD_BYTES:
                        return f"the record {file.relative_to(root)} is too large to be inspected"
                    if _ops.names(file.read_text(encoding="utf-8", errors="replace"), rel, str(real)):
                        return f"the record {file.relative_to(root)} names it: what a record names is evidence"
        if errors:
            return f"the project's records could not be inspected completely ({errors[0]})"
        clear, report = use(real)
        if not clear:
            return f"a process may be using it ({report})"
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return f"it cannot be inspected: {e}"
    return None


def clean(root, session: str | None = None, abandoned: bool = False, disposable: bool = False, dry_run: bool = False,
          use=in_use, free=free_bytes, sizes=measure, now: float | None = None) -> dict:
    """Remove this session's own scratch, scratch whose holder died and whose lease passed, and committed, authorized
    disposable directories. {"removed": [...], "refused": [{"path", "reason"}], "candidates": [...], "freed": {...}}.
    A candidate is a directory left in place because it holds source files nothing identifies as generated. It runs under the
    project's lock, so no session starts, renews or reserves meanwhile. A failed removal stops the rest."""
    root, in_git = project_root(root)
    cfg, now = effective(root, in_git), time.time() if now is None else now
    out = {"removed": [], "refused": [], "candidates": [], "freed": None, "dry_run": dry_run}
    base = root / STATE / "scratch"
    mine = {p for p, _ in ancestors()}
    free0, gone = free(root), 0
    with state(root / STATE / "storage", root) as data:
        sessions, running = data.get("sessions", {}), {r.get("session") for r in live_reservations(data)}
        candidates: list[tuple[Path, str | None]] = []

        def judge(sid: str, by_name: bool) -> None:
            folder, rec = scratch_dir(root, sid), sessions.get(sid)
            rel = folder.relative_to(root).as_posix()
            if rec is None:
                if by_name and os.path.lexists(folder):
                    out["refused"].append({"path": rel, "reason": "it is not a session this project recorded: its owner is not established"})
                return
            alive = _identity.liveness(**rec["holder"])[0]
            if sid in running:
                out["refused"].append({"path": rel, "reason": "a guarded command of this session is still running"})
            elif (alive == "live" and rec["holder"]["pid"] in mine) or (alive == "dead" and rec["lease_until"] < now):
                candidates.append((folder, sid))
            elif by_name:
                out["refused"].append({"path": rel, "reason": {
                    "live": f"it belongs to another live session (process {rec['holder']['pid']})",
                    "dead": "its holder died, and its lease has not passed yet",
                }.get(alive, "whether its holder is alive could not be established")})

        if session:
            judge(session, True)
        if abandoned:
            for sid in sorted(sessions):
                if sid != session and _identity.liveness(**sessions[sid]["holder"])[0] == "dead":
                    judge(sid, False)
        if disposable:
            candidates += [(root / rel, None) for rel in cfg["disposable"]]
        for path, sid in candidates:
            rel = path.relative_to(root).as_posix()
            if not os.path.lexists(path):
                if sid and not dry_run:
                    sessions.pop(sid, None)
                continue
            why = removal_problem(root, path, in_git, cfg["protect"], use)
            if why is None and sid is not None and path.parent != base:
                why = "it is not directly in the scratch folder"
            if why:
                out["candidates" if why.startswith(CANDIDATE) else "refused"].append({"path": rel, "reason": why})
                continue
            size = sizes([path])
            if not dry_run:
                st, ident = os.lstat(path), f"session-{sid}" if sid else f"disposable-{secrets.token_hex(6)}"
                dev, ino = (sessions[sid]["dev"], sessions[sid]["ino"]) if sid else (st.st_dev, st.st_ino)
                if sid is None:                       # the one deletion path removes only what carries its marker
                    (path / MARKER).write_text(json.dumps({"kind": "disposable", "id": ident}) + "\n")
                done = _ops.remove_scratch(path, path.parent, ident, dev, ino, (), use)
                if done["status"] != "removed":
                    if sid is None and done["status"] == "refused":
                        (path / MARKER).unlink(missing_ok=True)
                    out["refused"].append({"path": rel, "reason": f"{done['status']}: " + "; ".join(done["problems"])})
                    if done["status"] == "partial":
                        out["stopped"] = f"the removal of {rel} failed part way: nothing further was removed"
                        break
                    continue
                if sid:
                    sessions.pop(sid, None)
            gone += size["allocated"]
            out["removed"].append({"path": rel, "allocated_gb": size["allocated"] / GB, "apparent_gb": size["apparent"] / GB})
    out["freed"] = {"allocated_gb_removed": gone / GB, "volume_free_change_gb": (free(root) - free0) / GB,
                    "note": "allocated is an upper bound on recovery (clones share blocks); the volume's change is the "
                            "actual figure and includes every other writer"}
    return out


# --------------------------------------------------------------------------------------------------------- caches

def caches(machine=None, evict: bool = False, home: Path | None = None, sizes=measure,
           runner=subprocess.run, which=shutil.which) -> dict:
    """Shared dependency and compiler caches against their budget, measured now. Eviction runs only each tool's own
    documented pruning command; nothing is removed by path."""
    machine = machine_config() if machine is None else (machine, True) if isinstance(machine, dict) else machine
    limit = base_limits(machine)["shared_caches_gb"]
    ran = []
    if evict:
        for name, command in EVICT:
            if which(name):
                r = runner(command, capture_output=True, text=True, timeout=600)
                ran.append({"command": " ".join(command), "exit": r.returncode})
    found = caches_measured(machine[0].get("caches", []), home, sizes)
    try:
        with state(machine_state_dir()) as data:      # what preflight goes by
            data["caches"] = found
    except Unknown:
        pass
    total, unknown = found["total_gb"], found["unknown"]
    verdict = "unknown" if unknown else "refuse" if total > limit else "warn" if total > WARN_AT * limit else "ok"
    return {"verdict": verdict, "total_gb": total, "limit_gb": limit, "caches": found["caches"], "unknown": unknown, "evicted": ran,
            "advice": ["sccache bounds itself: set SCCACHE_CACHE_SIZE", "ccache: `ccache --max-size SIZE` bounds it",
                       "Cargo's registry and git caches have no eviction command here: pruning them, or budgeting them "
                       "in the machine file, is the owner's decision"]}


# ------------------------------------------------------------------------------------------------------------ CLI

def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("storage_guard self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    command = None
    if argv[:1] == ["run"]:
        if "--" not in argv or not argv[argv.index("--") + 1:]:
            print("error: run needs a command: run [options] -- COMMAND...", file=sys.stderr)
            return 2
        argv, command = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    parser = argparse.ArgumentParser(prog="storage_guard.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("preflight", "run", "scan", "session", "clean", "authorize", "caches"):
        p = sub.add_parser(name)
        if name != "caches":
            p.add_argument("--project", default=".")
        if name in ("preflight", "run"):
            p.add_argument("--need", type=gb_argument, default=None, metavar="GB")
            p.add_argument("--session")
        if name == "preflight":
            p.add_argument("--cached", action="store_true", help="reuse a measurement up to ten minutes old")
        if name == "session":
            p.add_argument("action", choices=("start", "report"))
            p.add_argument("--id")
            p.add_argument("--holder-pid", type=int)
        if name == "clean":
            p.add_argument("--session")
            p.add_argument("--abandoned", action="store_true", help="session scratch whose holder died and whose lease passed")
            p.add_argument("--disposable", action="store_true", help="directories the committed, authorized ops/storage.json lists")
            p.add_argument("--dry-run", action="store_true")
        if name == "authorize":
            p.add_argument("--owner-quote", required=True, help="the owner's words in this session")
            p.add_argument("--by", required=True, help="who gave them, as an identity (github:login)")
        if name == "caches":
            p.add_argument("--evict", action="store_true", help="run each cache tool's own pruning command")
    a = parser.parse_args(argv)
    try:
        if a.command == "preflight":
            r = preflight(a.project, a.need or 0.0, a.session, a.cached)
            show(r)
            return EXIT[r["verdict"]]
        if a.command == "run":
            return run(a.project, command, a.need, a.session)
        if a.command == "scan":
            r = scan(a.project)
        elif a.command == "session":
            if a.action == "report" and not a.id:
                parser.error("session report needs --id")
            r = session_start(a.project, a.id, holder_pid=a.holder_pid) if a.action == "start" else session_report(a.project, a.id)
        elif a.command == "clean":
            if not (a.session or a.abandoned or a.disposable):
                parser.error("clean needs --session ID, --abandoned or --disposable")
            r = clean(a.project, a.session, a.abandoned, a.disposable, a.dry_run)
        elif a.command == "authorize":
            r = authorize(a.project, a.owner_quote, a.by)
        else:
            r = caches(evict=a.evict)
        print(json.dumps(r, indent=2))
        return {"refuse": 3, "unknown": 2}.get(r.get("verdict"), 1 if r.get("refused") or r.get("candidates") else 0)
    except Unknown as e:
        print(f"storage: unknown: {e}", file=sys.stderr)
        return 2


# ------------------------------------------------------------------------------------------------------ self-test

def self_test() -> list[str]:
    """Small fixtures and tiny thresholds: no test writes more than a few megabytes, none judges the real disk against
    the real defaults, and everything is removed at the end. Explicit checks, so it runs under -O."""
    failures: list[str] = []
    if os.name != "posix" or fcntl is None or shutil.which("git") is None:
        return ["this self-test needs a POSIX system with fcntl and git"]
    base = Path(tempfile.mkdtemp(prefix="storage-guard-")).resolve()
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
               HOME=str(base / "home"))
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(name, None)
    saved_env, saved_cwd = dict(os.environ), os.getcwd()
    os.environ.clear()
    os.environ.update(env)                            # the fixtures' git identity and an empty home, for this process too
    quiet, clear, me = open(os.devnull, "w"), (lambda path: (True, "CLEAR")), os.getpid()
    owner = ("a fixture, not an owner's words", "github:example-owner")
    tool = [sys.executable, "-B", str(HERE / "storage_guard.py")]
    extra = []

    def fail(msg: str) -> None:
        failures.append(msg)

    def sh(root: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    def project(name: str, config: dict | None = None, ignore: str = "build/\ntarget/\n", approve: bool = True) -> Path:
        root = base / name
        (root / "src").mkdir(parents=True)
        (root / "src" / "main.c").write_text("int main(void) { return 0; }\n")
        (root / ".gitignore").write_text(ignore)
        if config is not None:
            (root / "ops").mkdir()
            (root / "ops" / "storage.json").write_text(json.dumps({"kind": "storage", "version": 1, **config}))
        sh(root, "init", "-q")
        sh(root, "add", ".")
        sh(root, "commit", "-q", "-m", "init")
        if config is not None and approve:
            try:
                authorize(root, *owner)
            except Unknown:
                pass                                  # an invalid fixture: its test expects unknown
        return root

    def expect(label: str, result: dict, verdict: str, fragment: str = "") -> None:
        if result["verdict"] != verdict or fragment not in " ".join(result["reasons"]):
            fail(f"{label}: expected {verdict} {fragment!r}, got {result['verdict']} {result['reasons']}")

    def cli(root: Path, *args: str, **more) -> subprocess.CompletedProcess:
        return subprocess.run([*tool, *args], cwd=root, env=env, capture_output=True, text=True, timeout=120, **more)

    def gone(pid: int) -> bool:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if _identity.process_start(pid) is None:
                return True
            time.sleep(0.05)
        return False

    def refusals(result: dict) -> str:
        return " ".join(x["reason"] for x in result["refused"] + result["candidates"])

    roomy = {"min_free_gb": 0, "justification": "fixture: the test machine's disk is not the subject"}
    fake = lambda gb: (lambda paths: {"allocated": int(gb * GB), "apparent": int(gb * GB)})   # noqa: E731
    try:
        (base / "home").mkdir()
        # ---- defaults and profiles
        plain = project("plain")
        cfg = effective(plain, True, {})
        if cfg["limits"] != {"min_free_gb": 3000.0, "session_temp_gb": 5.0, "shared_caches_gb": 30.0, "project_gb": 10.0,
                             "max_build_trees": 3} or cfg["profile"] != "audio-plugin":
            fail(f"defaults: {cfg['limits']}")
        expected = {"web-desktop": 5, "audio-plugin": 10, "modular-instrument": 20, "circuit-research": 50}
        if {k: PROFILES[k] for k in expected} != expected:
            fail("the profile budgets are not the owner's table")
        expect("the default minimum of 3 TB refuses on a disk shown with 2.9 TB free",
               preflight(plain, machine={}, free=lambda p: 2900 * GB), "refuse", "below the minimum of 3000 GB")
        expect("and passes with 3.5 TB free", preflight(plain, machine={}, free=lambda p: 3500 * GB), "ok")
        expect("an owner-installed machine file can set the minimum",
               preflight(plain, machine={"min_free_gb": 100}, free=lambda p: 200 * GB), "ok")

        # ---- REVIEW P1: a commit alone does not raise a budget; the owner's authorization of that content does
        grab = project("grab", {"overrides": {"project_gb": 100, "justification": "an agent wrote this"},
                                "disposable": ["build"]}, approve=False)
        cfg = effective(grab, True, {})
        if cfg["limits"]["project_gb"] != 10 or cfg["disposable"] or "A commit does not authorize" not in " ".join(cfg["notes"]):
            fail(f"REVIEW P1: a committed 100 GB override took effect without the owner: {cfg['limits']} {cfg['disposable']}")
        bigger = effective(project("bigger", {"profile": "circuit-research"}, approve=False), True, {})
        if bigger["limits"]["project_gb"] != 10 or bigger["profile"] != "audio-plugin":
            fail(f"a committed larger profile took effect without the owner: {bigger['limits']}")
        smaller = project("smaller", {"profile": "web-desktop", "overrides": {"session_temp_gb": 1, "min_free_gb": 4000,
                                                                               "justification": "tighter"}}, approve=False)
        cfg = effective(smaller, True, {})
        if (cfg["limits"]["project_gb"], cfg["limits"]["session_temp_gb"], cfg["limits"]["min_free_gb"]) != (5, 1, 4000):
            fail(f"restrictive values should apply at once, without authorization: {cfg['limits']}")
        r = cli(grab, "authorize", "--owner-quote", "yes, 100 GB for the sweep", "--by", "github:example-owner")
        cfg = effective(grab, True, {})
        if r.returncode != 0 or cfg["limits"]["project_gb"] != 100 or cfg["disposable"] != ["build"]:
            fail(f"an authorized, committed override is not honoured: {r.returncode} {r.stderr[:200]} {cfg['limits']}")
        if cli(grab, "authorize", "--by", "github:example-owner").returncode != 2 or \
                cli(grab, "authorize", "--owner-quote", "yes", "--by", "nobody").returncode != 2:
            fail("an authorization without the owner's words, or without a valid identity, was recorded")
        raised = json.loads((grab / "ops" / "storage.json").read_text())
        raised["overrides"]["project_gb"] = 500
        raised["disposable"] = ["build", "target"]
        (grab / "ops" / "storage.json").write_text(json.dumps(raised))
        cfg = effective(grab, True, {})
        if cfg["limits"]["project_gb"] != 100 or cfg["disposable"] != ["build"]:
            fail(f"an uncommitted relaxation or classification took effect: {cfg['limits']} {cfg['disposable']}")
        try:
            authorize(grab, *owner)
            fail("an uncommitted file was authorized")
        except Unknown:
            pass
        sh(grab, "commit", "-qam", "more")
        cfg = effective(grab, True, {})
        if cfg["limits"]["project_gb"] != 10 or cfg["disposable"]:
            fail(f"a changed file kept the authorization of its earlier content: {cfg['limits']} {cfg['disposable']}")
        raised["overrides"]["project_gb"] = 2
        (grab / "ops" / "storage.json").write_text(json.dumps(raised))
        if effective(grab, True, {})["limits"]["project_gb"] != 2:
            fail("an uncommitted tightening should apply at once")
        for label, bad in [("no justification", {"overrides": {"project_gb": 99}}), ("unknown profile", {"profile": "huge"}),
                           ("unknown key", {"limit": 1}), ("disposable source", {"disposable": ["src"]}),
                           ("disposable research", {"disposable": ["research/out"]}),
                           ("disposable outside", {"disposable": ["../elsewhere"]}), ("the project itself", {"disposable": ["."]}),
                           ("a negative override", {"overrides": {"project_gb": -1, "justification": "x"}}),
                           ("a boolean override", {"overrides": {"project_gb": True, "justification": "x"}})]:
            expect(f"invalid configuration ({label}) is unknown, not unlimited",
                   preflight(project(f"bad-{label.replace(' ', '-')}", bad), machine={}), "unknown")
        for label, text in [("NaN", '{"kind":"storage","version":1,"overrides":{"project_gb":NaN,"justification":"x"}}'),
                            ("Infinity", '{"kind":"storage","version":1,"overrides":{"project_gb":Infinity,"justification":"x"}}'),
                            ("1e999", '{"kind":"storage","version":1,"overrides":{"min_free_gb":-1e999,"justification":"x"}}')]:
            odd = project(f"odd-{label}")
            (odd / "ops").mkdir()
            (odd / "ops" / "storage.json").write_text(text)
            expect(f"{label} in a configuration is unknown", preflight(odd, machine={}), "unknown")
        for bad in ("nan", "inf", "-1", "-inf", "many"):
            if cli(plain, "preflight", "--need", bad).returncode != 2 or cli(plain, "run", "--need", bad, "--", "true").returncode != 2:
                fail(f"--need {bad} was accepted")
        # the machine file relaxes only when this user cannot write it; a budget.py record only tightens
        (base / "machine.json").write_text(json.dumps({"min_free_gb": 1, "shared_caches_gb": 5}))
        loose = base_limits(machine_config(base / "machine.json"))
        if loose["min_free_gb"] != 3000 or loose["shared_caches_gb"] != 5:
            fail(f"a machine file this user can write relaxed a default, or could not tighten one: {loose}")
        (base / "machine.json").write_text('{"min_free_gb": NaN}')
        try:
            machine_config(base / "machine.json")
            fail("NaN in the machine file was accepted")
        except Unknown:
            pass
        legacy = project("legacy")
        (legacy / STATE / "budget").mkdir(parents=True)
        (legacy / STATE / "budget" / "project.json").write_text(json.dumps({"storage": {"limits": {"retained_gib": 4000}}}))
        cfg = effective(legacy, True, {})
        if cfg["limits"]["project_gb"] != 10 or "does not relax" not in " ".join(cfg["notes"]):
            fail(f"REVIEW P1: a budget.py record raised the budget without the owner: {cfg['limits']}")
        (legacy / STATE / "budget" / "project.json").write_text(json.dumps({"storage": {"limits": {"retained_gib": 4, "min_free_gib": 5000}}}))
        cfg = effective(legacy, True, {})
        if abs(cfg["limits"]["project_gb"] - 4 * 2 ** 30 / GB) > 1e-9 or cfg["limits"]["min_free_gb"] < 5000:
            fail(f"a stricter limit declared with budget.py no longer applies: {cfg['limits']}")
        (legacy / STATE / "budget" / "project.json").write_text('{"storage": {"limits": {"retained_gib": -5}}}')
        expect("a negative budget.py limit is unknown", preflight(legacy, machine={}), "unknown")

        # ---- a storage-intensive operation is refused when its budget would be exceeded; warnings come first
        tiny = project("tiny", {"overrides": {**roomy, "project_gb": 0.05}})
        expect("within budget", preflight(tiny, 0.01, sizes=fake(0.01)), "ok")
        expect("a warning before the limit", preflight(tiny, 0.01, sizes=fake(0.035)), "warn", "warning at 80%")
        expect("refused when the operation would pass the budget", preflight(tiny, 0.03, sizes=fake(0.03)), "refuse", "would pass")
        expect("refused when the project is already over", preflight(tiny, sizes=fake(0.2)), "refuse", "already holds")
        nearly = preflight(tiny, None, sizes=fake(0.048), reserve_as="near")
        if nearly["verdict"] not in ("ok", "warn") or abs(nearly["measured"]["need_gb"] - 0.002) > 1e-9:
            fail(f"a project near its budget could not run a command without --need: {nearly['verdict']} {nearly['measured']}")
        release(tiny / STATE / "storage", "near")
        release(machine_state_dir(), "near")
        if abs(preflight(tiny, None, sizes=fake(0.01))["measured"]["need_gb"] - 0.005) > 1e-9:
            fail("without --need a command should reserve the default share of the budget")

        def unmeasurable(paths):
            raise Unknown("a folder could not be read")
        expect("an unmeasurable project is unknown, not within", preflight(tiny, sizes=unmeasurable), "unknown", "could not be read")
        sentinel = tiny / "ran"
        touch = [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", str(sentinel)]
        if run(tiny, touch, need_gb=1.0, out=quiet, cwd=tiny) != 3 or sentinel.exists():
            fail("run started a command whose need exceeds the budget")
        if run(tiny, touch, sizes=unmeasurable, out=quiet, cwd=tiny) != 2 or sentinel.exists():
            fail("run started a command although the project could not be measured")
        if run(tiny, touch, out=quiet, cwd=tiny) != 0 or not sentinel.exists():
            fail("run refused a command that fits")
        sentinel.unlink()
        if run(tiny, touch, out=quiet, cwd=base) != 2 or sentinel.exists():
            fail("run started a command whose working directory is outside the monitored project")
        r = cli(tiny, "run", "--need", "1", "--", *touch)
        if r.returncode != 3 or "not started (refuse)" not in r.stderr:
            fail(f"the command line did not refuse: {r.returncode} {r.stderr[:200]}")
        r = cli(tiny, "run", "--", sys.executable, "-c", "import sys; print(sys.stdin.read().upper()); sys.exit(7)", input="through")
        if r.returncode != 7 or r.stdout.strip() != "THROUGH":
            fail(f"run is not transparent for input, output and status: {r.returncode} {r.stdout!r} {r.stderr[-200:]}")

        # ---- growth is watched while a command runs: a warning, then a stop of the whole process group
        grow = project("grow", {"overrides": {**roomy, "project_gb": 0.002}})        # 2 MB
        # the writer rests at about 88 % of the budget for many looks, so the warning does not depend on timing
        writer = ("import sys, time\nfor i in range(400):\n    open(sys.argv[1] + '/build/f%d' % i, 'wb').write(b'x' * 16384)\n"
                  "    time.sleep(3 if i == 104 else 0.005)\n")
        (grow / "build").mkdir()
        log = open(base / "grow.log", "w+")
        status = run(grow, [sys.executable, "-c", writer, str(grow)], need_gb=0.0, interval=0.05, out=log, cwd=grow)
        log.seek(0)
        text = log.read()
        written = len(list((grow / "build").iterdir()))
        if status != STOPPED or "stopped the command" not in text or "warning:" not in text or written >= 400:
            fail(f"a command growing past its budget was not warned about and stopped: {status}, {written} files, {text[-300:]}")
        if "allocated +" not in text or "apparent +" not in text or "volume free space" not in text:
            fail(f"run did not report allocated, apparent and volume figures: {text[-300:]}")
        for where in (grow / STATE / "storage", machine_state_dir()):
            with state(where) as data:
                if data.get("reservations"):
                    fail(f"a finished run left its reservation behind in {where}")
        # REVIEW P1: a burst between two looks is found by the final measurement, and is not a success
        burst = project("burst", {"overrides": {**roomy, "project_gb": 0.001}})      # 1 MB
        (burst / "build").mkdir()
        log = open(base / "burst.log", "w+")
        status = run(burst, [sys.executable, "-c", "import sys; open(sys.argv[1], 'wb').write(b'x' * 2_000_000)",
                             str(burst / "build" / "blob")], interval=2, out=log, cwd=burst)
        log.seek(0)
        if status != OVER_BUDGET or "over budget after the command ended" not in log.read():
            fail(f"REVIEW P1: a command that wrote 2 MB into a 1 MB budget between two looks returned {status}")
        # the room another running command reserved is protected, and a child left in the group is stopped with it
        pair = project("pair", {"overrides": {**roomy, "project_gb": 0.004}})        # 4 MB
        (pair / "build").mkdir()
        with state(pair / STATE / "storage", pair) as data:
            reserve(data, "other", 0.003, str(pair), None)
        child = base / "child.pid"
        spawner = ("import subprocess, sys, time\n"
                   "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                   "open(sys.argv[2], 'w').write(str(p.pid))\n"
                   "for i in range(200):\n    open(sys.argv[1] + '/build/f%d' % i, 'wb').write(b'x' * 16384)\n    time.sleep(0.01)\n"
                   "time.sleep(60)\n")
        log = open(base / "pair.log", "w+")
        status = run(pair, [sys.executable, "-c", spawner, str(pair), str(child)], need_gb=0.0005, interval=0.05, out=log, cwd=pair)
        log.seek(0)
        text = log.read()
        if status != STOPPED or "reserved by other running work" not in text:
            fail(f"a command was not stopped before it took the room another one reserved: {status} {text[-300:]}")
        if not gone(int(child.read_text())):
            fail("a descendant of a stopped command was left running")
        # a terminated monitor takes its command with it, and its reservation ends
        term = project("term", {"overrides": roomy})
        pidfile = base / "cmd.pid"
        monitor = subprocess.Popen([*tool, "run", "--", sys.executable, "-c",
                                    "import os, sys, time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(60)",
                                    str(pidfile)], cwd=term, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        extra.append(monitor)
        deadline = time.monotonic() + 30
        while not (pidfile.exists() and pidfile.read_text()) and time.monotonic() < deadline:
            time.sleep(0.05)
        monitor.terminate()
        monitor.wait(timeout=30)
        if not pidfile.exists() or not gone(int(pidfile.read_text())):
            fail("a command outlived its terminated monitor")
        with state(term / STATE / "storage") as data:
            if live_reservations(data):
                fail("the reservation of a terminated monitor still counts")
        low = iter([10 * GB] * 4 + [1] * 1000)
        slow = [sys.executable, "-c", "import time; time.sleep(30)"]
        t0 = time.monotonic()
        machine_low = project("headroom", {"overrides": {"min_free_gb": 1, "justification": "fixture"}})
        if run(machine_low, slow, free=lambda p: next(low), interval=0.05, out=quiet, cwd=machine_low) != STOPPED or time.monotonic() - t0 > 20:
            fail("a command was not stopped when free space fell below the minimum")

        # ---- sparse files and hard links: apparent, allocated and each inode once
        sparse = project("sparse", {"overrides": roomy})
        with open(sparse / "build.bin", "wb") as fh:
            fh.truncate(64 * 1024 * 1024)
        (sparse / "data.bin").write_bytes(b"x" * 200_000)
        m = measure([sparse])
        if m["apparent"] < 64 * 1024 * 1024 or m["allocated"] > 8 * 1024 * 1024:
            fail(f"a 64 MiB sparse file should be 64 MiB apparent and nearly nothing allocated: {m}")
        os.link(sparse / "data.bin", sparse / "data-link.bin")
        linked = measure([sparse])
        if linked["apparent"] - m["apparent"] > 100_000 or linked["allocated"] - m["allocated"] > 100_000:
            fail(f"a hard link was counted twice: {m} then {linked}")
        expect("the budget goes by allocated bytes, so a sparse file does not exhaust it",
               preflight(project("sparse-budget", {"overrides": {**roomy, "project_gb": 0.03}}), machine={}), "ok")

        # ---- concurrent sessions share one budget: here, in a linked worktree, and across projects for free space
        shared = project("shared", {"overrides": {**roomy, "project_gb": 0.1}})
        expect("the first session reserves", preflight(shared, 0.06, sizes=fake(0.01), reserve_as="first"), "ok")
        expect("the second session cannot take the same remainder", preflight(shared, 0.06, sizes=fake(0.01)), "refuse",
               "reserved by running work")
        sh(shared, "worktree", "add", "-q", str(base / "shared-wt"), "-b", "side")
        linked_view = preflight(base / "shared-wt", 0.06, sizes=fake(0.01))
        expect("a linked worktree shares its primary checkout's budget and reservations", linked_view, "refuse", "reserved by running work")
        if linked_view["project"] != str(shared) or linked_view["measured"]["worktrees"] != 1:
            fail(f"a linked worktree is not counted with its primary checkout: {linked_view['project']} {linked_view['measured']}")
        alone = measure([shared])["allocated"]
        (base / "shared-wt" / "big.bin").write_bytes(b"x" * 300_000)
        if measure(project_paths(shared, True))["allocated"] - alone < 300_000:
            fail("what a linked worktree holds does not count toward the project")
        neighbour = project("neighbour", {"overrides": {"min_free_gb": 1, "justification": "fixture"}})
        expect("another project's reservation counts against the machine's free space",
               preflight(neighbour, 0.0, sizes=fake(0), free=lambda p: int(1.05 * GB)), "refuse", "below the minimum")
        release(shared / STATE / "storage", "first")
        release(machine_state_dir(), "first")
        expect("and no longer once it is released", preflight(neighbour, 0.0, sizes=fake(0), free=lambda p: int(1.05 * GB)), "ok")
        race = project("race", {"overrides": {**roomy, "project_gb": 1}})
        racers = [subprocess.Popen([sys.executable, "-B", "-c",
                                    "import sys, os, time; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1])\n"
                                    "import storage_guard as g\n"
                                    "f = lambda paths: {'allocated': 0, 'apparent': 0}\n"
                                    "r = g.preflight(sys.argv[2], 0.3, sizes=f, reserve_as='r%d' % os.getpid()); print(r['verdict'], flush=True)\n"
                                    "time.sleep(30)", str(HERE), str(race)],
                                   stdout=subprocess.PIPE, text=True, env=env) for _ in range(6)]
        extra.extend(racers)
        verdicts = sorted(p.stdout.readline().strip() for p in racers)
        for p in racers:
            p.kill()
            p.wait()
        if verdicts.count("refuse") != 3 or verdicts.count("ok") + verdicts.count("warn") != 3:
            fail(f"six simultaneous sessions of 0.3 GB in a 1 GB budget: {verdicts}")
        # ---- interrupted sessions: a dead holder's reservation is dropped, and malformed state is unknown
        for where in (race / STATE / "storage", machine_state_dir()):
            with state(where) as data:
                if live_reservations(data):
                    fail(f"reservations of killed sessions still count in {where}")
        with state(shared / STATE / "storage") as data:
            reserve(data, "late", 0.06, str(shared), None)
            data["reservations"][-1]["until"] = time.time() - 1
        expect("an expired reservation no longer counts", preflight(shared, 0.06, sizes=fake(0.01)), "ok")
        for label, text in [("not JSON", "{not json"), ("a negative reservation", '{"reservations": [{"id": "x", "gb": -50, "until": 9e12}]}'),
                            ("a NaN reservation", '{"reservations": [{"id": "x", "gb": NaN, "until": 9e12}]}')]:
            (shared / STATE / "storage" / "state.json").write_text(text)
            expect(f"malformed state ({label}) is unknown", preflight(shared, 0.01, sizes=fake(0.01)), "unknown", "malformed")
        if run(shared, touch, sizes=fake(0.01), out=quiet, cwd=shared) != 2:
            fail("run started a command against malformed state")
        # the machine's state is not writable (a sandboxed runtime): said, and the project's own checks still decide
        (base / "no-home").write_text("a file where a folder is needed")
        os.environ["HOME"] = str(base / "no-home" / "x")
        sandboxed = preflight(tiny, 0.01, sizes=fake(0.01))
        os.environ["HOME"] = str(base / "home")
        expect("REVIEW 1: without the machine's shared state the constraints are not established: unknown, never ok",
               sandboxed, "unknown", "shared state is not available")
        if run(tiny, touch, sizes=fake(0.01), out=quiet, cwd=tiny) != 0:
            fail("the fixture command should run once the shared state is back")
        sentinel.unlink()

        def no_caches(paths):
            raise Unknown("a cache folder could not be read")
        (base / "home" / ".npm" / "_cacache").mkdir(parents=True)
        with state(machine_state_dir()) as data:
            data.pop("caches", None)
        expect("REVIEW 1: caches that cannot be measured are unknown, never ok",
               preflight(tiny, 0.01, sizes=fake(0.01), cache_sizes=no_caches), "unknown", "could not be measured")
        if run(tiny, touch, sizes=fake(0.01), out=quiet, cwd=tiny, cache_sizes=no_caches) != 2 or sentinel.exists():
            fail("REVIEW 1: run started a command although the shared caches could not be measured")
        shutil.rmtree(base / "home" / ".npm")
        # REVIEW 4: the caches are judged again after the command, which is what fills them
        grown = base / "home" / ".cargo" / "registry"
        status = run(tiny, [sys.executable, "-c", "import os, sys; os.makedirs(sys.argv[1]); "
                            "open(sys.argv[1] + '/crate', 'wb').write(b'x' * 2_000_000)", str(grown)],
                     machine={"shared_caches_gb": 0.001, "min_free_gb": 0}, out=quiet, cwd=tiny)
        if status != OVER_BUDGET:
            fail(f"REVIEW 4: a command that filled the shared caches past their budget returned {status}")
        expect("REVIEW 4: and the next check refuses", preflight(tiny, 0.0, machine={"shared_caches_gb": 0.001, "min_free_gb": 0}),
               "refuse", "caches --evict")
        shutil.rmtree(grown)
        with state(machine_state_dir()) as data:
            data.pop("caches", None)
        # REVIEW 4: four projects racing for the machine's free space: reading and recording are one step
        contenders = [project(f"contender{i}", {"overrides": {"min_free_gb": 1, "justification": "fixture"}}) for i in range(4)]
        racers = [subprocess.Popen([sys.executable, "-B", "-c",
                                    "import sys, os, time; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1])\n"
                                    "import storage_guard as g\n"
                                    "f = lambda paths: {'allocated': 0, 'apparent': 0}\n"
                                    "r = g.preflight(sys.argv[2], 0.1, sizes=f, free=lambda p: 1_250_000_000, reserve_as='m%d' % os.getpid())\n"
                                    "print(r['verdict'], flush=True); time.sleep(30)", str(HERE), str(c)],
                                   stdout=subprocess.PIPE, text=True, env=env) for c in contenders]
        extra.extend(racers)
        verdicts = sorted(p.stdout.readline().strip() for p in racers)
        for p in racers:
            p.kill()
            p.wait()
        if verdicts != ["ok", "ok", "refuse", "refuse"]:
            fail(f"REVIEW 4: four projects needing 0.1 GB each with 0.25 GB above the minimum: {verdicts}")

        # ---- cleanup: what is removed, and what never is
        work = project("work", {"profile": "circuit-research", "overrides": roomy, "disposable": ["build", "target", "renders", "cited"]},
                       ignore="build/\ntarget/\ncache/\ncited/\n")
        s = session_start(work, "alpha", holder_pid=me)
        scratch = Path(s["scratch"])
        (scratch / "trace.raw").write_bytes(b"x" * 4096)
        for d in ("build", "target", "cache", "renders", "research", "cited"):
            (work / d).mkdir()
            (work / d / "out.o").write_bytes(b"x" * 4096)
        (work / "target" / "take-03.wav").write_bytes(b"RIFF")            # a recording left in a build tree
        (work / "research" / "sweep.csv").write_text("f,gain\n")          # unique research, classified nowhere
        (work / "research" / "provenance.json").write_text(json.dumps({"outputs": ["cited/out.o"]}))   # registered evidence
        os.symlink(work / "research", work / "linked")
        expect("the session's temporary artifacts are measured", preflight(work, session="alpha", machine={}), "ok")
        if preflight(work, session="alpha", machine={"session_temp_gb": 1e-6})["verdict"] != "refuse":
            fail("a session over its temporary budget was not refused")
        r = clean(work, session="alpha", disposable=True, dry_run=True, use=clear)
        if not scratch.exists() or not (work / "build").exists() or [x["path"] for x in r["removed"]] != [
                ".agent-state/scratch/session-alpha", "build"]:
            fail(f"a dry run removed something or proposed the wrong set: {r}")
        r = clean(work, session="alpha", disposable=True, use=clear)
        reasons = {x["path"]: x["reason"] for x in r["refused"]}
        if scratch.exists() or (work / "build").exists():
            fail(f"session scratch and a classified build directory were not removed: {r}")
        if not (work / "target" / "take-03.wav").exists() or "recordings" not in reasons.get("target", "") or "take-03.wav" not in reasons.get("target", ""):
            fail(f"a build directory holding a recording was removed, or the refusal does not name the file: {reasons}")
        if not (work / "renders").exists() or "does not ignore" not in reasons.get("renders", ""):
            fail(f"a classified directory that git does not ignore was removed: {reasons}")
        if not (work / "cited" / "out.o").exists() or "record" not in reasons.get("cited", ""):
            fail(f"a directory that a provenance record names was removed: {reasons}")
        if not (work / "research" / "sweep.csv").exists() or not (work / "cache").exists() or not (work / "src" / "main.c").exists():
            fail("unclassified research, an unclassified cache or source was touched")
        if r["freed"]["allocated_gb_removed"] <= 0 or "volume_free_change_gb" not in r["freed"]:
            fail(f"clean did not report what it removed and the volume's change: {r['freed']}")
        with state(work / STATE / "storage") as data:
            if "alpha" in data.get("sessions", {}):
                fail("a removed session is still recorded")

        # REVIEW P0: session scratch holding a recording and a staged source file is not deleted, by any path
        s = session_start(work, "risky", holder_pid=me)
        risky = Path(s["scratch"])
        (risky / "take.wav").write_bytes(b"RIFF")
        (risky / "filter.cpp").write_text("// unique\n")
        sh(work, "add", "-f", str(risky / "filter.cpp"))
        r = clean(work, session="risky", use=clear)
        if r["removed"] or not (risky / "take.wav").exists() or not (risky / "filter.cpp").exists() or "index" not in refusals(r):
            fail(f"REVIEW P0: session scratch with a staged source file was deleted or not explained: {r}")
        sh(work, "rm", "-q", "--cached", "-f", str(risky / "filter.cpp"))
        r = clean(work, session="risky", use=clear)
        if r["removed"] or not (risky / "take.wav").exists() or "take.wav" not in refusals(r):
            fail(f"REVIEW P0: session scratch with a recording was deleted or the refusal does not name it: {r}")
        (risky / "take.wav").rename(base / "take.wav")
        r = clean(work, session="risky", use=clear)
        (base / "take.wav").rename(risky / "take.wav")
        if r["removed"] or not (risky / "filter.cpp").exists() or "filter.cpp" not in refusals(r) or \
                [x["path"] for x in r["candidates"]] != [".agent-state/scratch/session-risky"]:
            fail(f"REVIEW P0: session scratch with an untracked source file was deleted: {r}")
        r = cli(work, "clean", "--session", "risky")
        if r.returncode != 1 or not (risky / "take.wav").exists():
            fail(f"REVIEW P0: the command line deleted session scratch with a recording: {r.returncode} {r.stderr[-200:]}")
        custom = project("custom", {"overrides": roomy, "disposable": ["build"], "protect": ["*.sweep"]})
        (custom / "build").mkdir()
        (custom / "build" / "ref.WAV").write_bytes(b"RIFF")
        r = clean(custom, disposable=True, use=clear)
        protect = effective(custom, True, {})["protect"]
        if r["removed"] or not (custom / "build" / "ref.WAV").exists() or "*.wav" not in protect or "*.sweep" not in protect:
            fail(f"REVIEW P0: custom protect patterns replaced the mandatory ones: {r}")
        (risky / "take.wav").unlink()                                    # the session deletes what it made itself
        (risky / "filter.cpp").unlink()
        # REVIEW 3: source in a build tree is not assumed generated; only what a build tool owns is identified
        srcs = project("srcs", {"overrides": roomy, "disposable": ["build", "target", "node_modules"]},
                       ignore="build/\ntarget/\nnode_modules/\n")
        (srcs / "build" / "CMakeFiles" / "3.28" / "CompilerIdC").mkdir(parents=True)
        (srcs / "build" / "CMakeFiles" / "3.28" / "CompilerIdC" / "CMakeCCompilerId.c").write_text("/* generated */\n")
        (srcs / "build" / "experiment.cpp").write_text("// written by hand, kept nowhere else\n")
        (srcs / "target" / "debug" / "build" / "x" / "out").mkdir(parents=True)
        (srcs / "target" / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
        (srcs / "target" / "debug" / "build" / "x" / "out" / "gen.rs").write_text("// generated\n")
        (srcs / "node_modules" / "left-pad").mkdir(parents=True)
        (srcs / "node_modules" / "left-pad" / "index.js").write_text("module.exports = 1\n")
        r = clean(srcs, disposable=True, use=clear)
        if [x["path"] for x in r["removed"]] != ["target"] or not (srcs / "build" / "experiment.cpp").exists() or \
                sorted(x["path"] for x in r["candidates"]) != ["build", "node_modules"] or "experiment.cpp" not in refusals(r):
            fail(f"REVIEW 3: unidentified source in a build tree must make it a candidate, not a removal: {r}")
        if cli(srcs, "clean", "--disposable").returncode != 1 or not (srcs / "build" / "experiment.cpp").exists():
            fail("REVIEW 3: the command line removed a build tree with unidentified source, or reported success")
        (srcs / "build" / "experiment.cpp").unlink()
        (srcs / "package.json").write_text("{}")
        r = clean(srcs, disposable=True, use=clear)
        if sorted(x["path"] for x in r["removed"]) != ["build", "node_modules"] or r["candidates"]:
            fail(f"REVIEW 3: build trees whose source is all identified should be removed: {r}")
        (risky / "sub").mkdir()
        os.chmod(risky / "sub", 0)
        r = clean(work, session="risky", use=clear)
        os.chmod(risky / "sub", 0o700)
        if os.geteuid() != 0 and (r["removed"] or "inspected" not in refusals(r)):
            fail(f"REVIEW P0: a directory that could not be inspected completely was removed: {r}")
        os.environ["GIT_DIR"] = str(base / "no-such-git-dir")            # every git query now fails
        try:
            r = clean(work, session="risky", use=clear)
            fail(f"REVIEW P0: cleanup went ahead although git could not be queried: {r}")
        except Unknown:
            pass
        finally:
            del os.environ["GIT_DIR"]
        if not risky.exists():
            fail("REVIEW P0: scratch was removed while git could not be queried")

        # ownership: another live session's scratch is not removed, by name or as abandoned, whatever its lease says
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        extra.append(sleeper)
        with state(work / STATE / "storage") as data:
            data["sessions"]["risky"]["holder"] = holder_record(sleeper.pid)
            data["sessions"]["risky"]["lease_until"] = time.time() - 1
        r = clean(work, session="risky", abandoned=True, use=clear)
        if r["removed"] or "another live session" not in refusals(r):
            fail(f"REVIEW P0: another live session's scratch was removed on an expired lease: {r}")
        try:
            session_start(work, "risky", holder_pid=me)
            fail("another live session's scratch was taken over by starting a session with its ID")
        except Unknown:
            pass
        with state(work / STATE / "storage") as data:
            data["sessions"]["risky"]["lease_until"] = time.time() + 3600
        sleeper.kill()
        sleeper.wait()
        if clean(work, session="risky", abandoned=True, use=clear)["removed"]:
            fail("scratch of a dead session was removed inside its lease")
        with state(work / STATE / "storage") as data:
            data["sessions"]["risky"]["lease_until"] = time.time() - 1
            reserve(data, "running", 0.0, str(work), "risky")
        r = clean(work, session="risky", abandoned=True, use=clear)
        if r["removed"] or "still running" not in refusals(r):
            fail(f"scratch was removed while a guarded command of its session was running: {r}")
        release(work / STATE / "storage", "running")
        r = clean(work, abandoned=True, use=clear)
        if [x["path"] for x in r["removed"]] != [".agent-state/scratch/session-risky"] or risky.exists():
            fail(f"scratch whose holder died and whose lease passed was not removed as abandoned: {r}")
        stray = work / STATE / "scratch" / "session-stray"
        stray.mkdir(parents=True)
        (stray / MARKER).write_text(json.dumps({"kind": "session-scratch", "id": "session-stray"}))
        r = clean(work, session="stray", abandoned=True, use=clear)
        if r["removed"] or not stray.exists() or "not a session this project recorded" not in refusals(r):
            fail(f"a folder with a marker but no recorded owner was removed: {r}")

        guarded = project("guarded", {"overrides": roomy, "disposable": ["build", "vendor", "linkdir", "tracked"]},
                          ignore="build/\nvendor/\nlinkdir\n")
        (guarded / "build").mkdir()
        (guarded / "vendor" / "dep" / ".git").mkdir(parents=True)
        (guarded / "elsewhere").mkdir()
        os.symlink(guarded / "elsewhere", guarded / "linkdir")
        (guarded / "tracked").mkdir()
        (guarded / "tracked" / "kept.txt").write_text("x")
        sh(guarded, "add", "tracked")
        r = clean(guarded, disposable=True, use=lambda path: (False, "IN USE: pid 1"))
        reasons = {x["path"]: x["reason"] for x in r["refused"]}
        if r["removed"] or not all(frag in reasons.get(path, "") for path, frag in [
                ("build", "may be using it"), ("vendor", "holds a repository"), ("linkdir", "not a real directory"),
                ("tracked", "index")]):
            fail(f"in-use, repository, symlink and tracked directories must all be refused: {r}")
        real = clean(guarded, disposable=True)        # the real in-use check: CLEAR removes, UNKNOWN refuses, never a guess
        if (guarded / "build").exists() == (not any(x["path"] == "build" for x in real["refused"])):
            fail(f"the real in-use check neither removed nor refused: {real}")
        if (guarded / "build" / MARKER).exists():
            fail("a refused removal left its marker in the directory")
        s = session_start(work, "fresh", holder_pid=me)
        report = session_report(work, "fresh")
        if "volume_net_change" not in report or "scratch_allocated" not in report:
            fail(f"the session report lacks its figures: {report}")
        r = cli(work, "run", "--session", "fresh", "--", sys.executable, "-c", "import os; print(os.environ['TMPDIR'])")
        if r.returncode != 0 or r.stdout.strip() != s["scratch"]:
            fail(f"run --session did not point the command's temporary files at the session's scratch: {r.returncode} {r.stdout!r} {r.stderr[-200:]}")

        # ---- build trees and worktrees are found by evidence; unique-looking files inside are reported
        many = project("many", {"overrides": roomy, "max_build_trees": 2}, ignore="build*/\ntarget/\nnode_modules/\n")
        for name in ("build", "build-debug", "build-asan"):
            (many / name).mkdir()
            (many / name / "CMakeCache.txt").write_text("")
        (many / "app" / "src-tauri" / "target").mkdir(parents=True)
        (many / "app" / "src-tauri" / "Cargo.toml").write_text("[package]\n")
        (many / "app" / "node_modules").mkdir()
        (many / "app" / "package.json").write_text("{}")
        (many / "build" / "reference.wav").write_bytes(b"RIFF")
        (many / "builds-of-ideas").mkdir()                 # a name without evidence is not a build tree
        sh(many, "worktree", "add", "-q", str(base / "many-wt"), "-b", "side")
        found = scan(many)
        kinds = {b["path"]: b["kind"] for b in found["builds"]}
        if kinds != {"build": "cmake", "build-debug": "cmake", "build-asan": "cmake", "app/src-tauri/target": "cargo",
                     "app/node_modules": "node"}:
            fail(f"scan found the wrong build trees: {kinds}")
        text = " ".join(found["findings"])
        if "4 build trees" not in text or "reference.wav" not in text or "many-wt" not in text or len(found["worktrees"]) != 1:
            fail(f"scan missed the build tree count, a unique-looking file or the worktree: {found['findings']}")

        # ---- shared caches are bounded, enforced before work starts, and evicted only through each tool's own command
        (base / "home" / ".cargo" / "registry").mkdir(parents=True)
        calls = []
        r = caches({"shared_caches_gb": 1}, evict=True, home=base / "home", sizes=fake(2),
                   runner=lambda cmd, **k: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0),
                   which=lambda name: "/usr/bin/" + name if name == "pnpm" else None)
        if r["verdict"] != "refuse" or calls != [["pnpm", "store", "prune"]] or r["total_gb"] != 2:
            fail(f"caches over their budget, evicted through the installed tool only: {r} {calls}")
        expect("caches over their budget refuse storage-heavy work, with the way out",
               preflight(tiny, 0.0, machine={"shared_caches_gb": 1}, sizes=fake(0.01)), "refuse", "caches --evict")
        if caches({}, home=base / "home", sizes=fake(2))["verdict"] != "ok":
            fail("2 GB of caches should be within the default 30 GB")
        expect("and within their budget they refuse nothing", preflight(tiny, 0.0, machine={}, sizes=fake(0.01)), "ok")
    except Exception as e:  # noqa: BLE001 - an unexpected state is a failure, reported rather than raised
        fail(f"unexpected {type(e).__name__}: {e} ({' | '.join(traceback.format_exc().splitlines()[-5:-1])})")
    finally:
        for p in extra:
            if p.poll() is None:
                p.kill()
                p.wait()
        os.environ.clear()
        os.environ.update(saved_env)
        os.chdir(saved_cwd)
        quiet.close()
        for wt, repo in (("many-wt", "many"), ("shared-wt", "shared")):
            subprocess.run(["git", "-C", str(base / repo), "worktree", "remove", "--force", str(base / wt)], capture_output=True)
        shutil.rmtree(base, ignore_errors=True)
    return failures


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main(sys.argv[1:]))
