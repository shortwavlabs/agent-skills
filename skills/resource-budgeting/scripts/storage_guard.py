#!/usr/bin/env python3
"""Storage guard: default budgets that are checked before work starts, watched while it runs, and cleaned up after.

    storage_guard.py preflight [--project DIR] [--need GB] [--session ID] [--cached]
    storage_guard.py run       [--project DIR] [--need GB] [--session ID] -- COMMAND...
    storage_guard.py scan      [--project DIR]                 (build trees, worktrees, unique-looking files in them)
    storage_guard.py session   start [--project DIR] [--id ID] | report --id ID [--project DIR]
    storage_guard.py clean     [--project DIR] [--session ID] [--abandoned] [--disposable] [--dry-run]
    storage_guard.py caches    [--evict]
    storage_guard.py --self-test

Exit status: 0 within budget (warnings are printed); 2 unknown (a measurement or the configuration could not be
established); 3 refused (a budget is or would be exceeded); 125 `run` stopped its command. Otherwise `run` returns the
command's own status. Sizes are decimal: 1 GB = 10^9 bytes, 1 TB = 10^12 bytes.

Budgets, from the weakest source to the strongest:
  1. the defaults below (DEFAULTS, PROFILES);
  2. the owner's machine file, ~/.config/agent-skills/storage.json (min_free_gb, session_temp_gb, shared_caches_gb,
     caches);
  3. the project's `ops/storage.json`: {"kind": "storage", "version": 1, "profile": NAME, "overrides": {"project_gb": N,
     ..., "justification": TEXT}, "disposable": [PATH...], "protect": [PATTERN...], "max_build_trees": N};
  4. storage limits already declared with `budget.py project limit` (retained_gib, min_free_gib, scratch_gib): an
     existing exception stays in force, and where it meets an override the stricter of the two applies.
Inside a git checkout a relaxation counts only once it is committed: per value, the stricter of the committed file and
the working copy applies, and only committed `disposable` entries are ever cleaned. An override without a
justification is invalid, and an invalid file is unknown, never "no limit".

What is measured: apparent bytes (the sum of file sizes), allocated bytes (blocks on disk, each inode once: sparse
holes are not counted, and APFS clones are counted in every file that shares them, so it is an upper bound on what
removal would recover), and the volume's free space before and after, which is the actual net change and includes
every other writer. Budgets are compared with allocated bytes.

What `clean` removes, without asking: a session's own scratch directory (it carries this tool's marker, and is
either named by its ID or past its lease), and, with --disposable, directories that the committed `ops/storage.json`
lists as disposable. Every one must be a real directory inside the project, ignored by git, holding no tracked file,
no repository and no file matching `protect` (recordings, session files, design sources), and unused by any process.
Anything else is refused with its reason and left alone. Nothing else is ever deleted by this tool.

What this does not enforce: it stops only the commands it runs (their process group). A command started without it,
another user, another checkout and a write outside the project are seen only as falling free space at the next check.
Polling is not a quota: a burst between two looks overshoots. Standard library only; macOS and Linux.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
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
OVERRIDABLE = ("project_gb", "min_free_gb", "session_temp_gb")
PROTECT = ("*.wav", "*.aif", "*.aiff", "*.flac", "*.caf", "*.als", "*.logicx", "*.ptx", "*.rpp", "*.blend",
           "*.kicad_sch", "*.kicad_pcb", "*.asc", "*.cir")
REPOSITORIES = (".git", ".hg", ".svn", ".jj")
NEVER = {".", ".git", STATE, "ops", "src", "source", "docs"}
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
MARKER = ".session-scratch.json"
LEASE_HOURS = 24.0
MEASURE_SECONDS = 120.0
CACHE_SECONDS = 600.0


class Unknown(Exception):
    """Something a verdict needs could not be established. Never treated as within budget."""


def _sibling(name: str):
    spec = importlib.util.spec_from_file_location(f"storage_guard_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ops, _identity = _sibling("artifact_ops"), _sibling("process_identity")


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
                          env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def project_root(path) -> tuple[Path, bool]:
    """(the project folder, whether it is a git checkout): the checkout's top level, or the folder itself."""
    path = Path(path).resolve()
    try:
        r = git(path, "rev-parse", "--show-toplevel")
    except (OSError, subprocess.SubprocessError):
        return path, False
    return (Path(r.stdout.strip()).resolve(), True) if r.returncode == 0 and r.stdout.strip() else (path, False)


# ------------------------------------------------------------------------------------------------ configuration

def parse_config(text: str, where: str) -> dict:
    """A validated `ops/storage.json`. Raises Unknown: an invalid file is never read as "no limit"."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise Unknown(f"{where} is not JSON: {e}") from None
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
    numbers = {k: v for k, v in over.items() if k != "justification"}
    if any(type(v) not in (int, float) or v < 0 for v in numbers.values()):
        raise Unknown(f"{where}: an override is a number of GB, zero or more")
    if numbers and not (isinstance(over.get("justification"), str) and over["justification"].strip()):
        raise Unknown(f"{where}: an override needs a recorded justification")
    for key in ("disposable", "protect"):
        if not (isinstance(data.get(key, []), list) and all(isinstance(x, str) and x for x in data.get(key, []))):
            raise Unknown(f"{where}: {key} is a list of strings")
    for rel in data.get("disposable", []):
        parts = Path(rel).parts
        if Path(rel).is_absolute() or ".." in parts or not parts or parts[0] in NEVER or rel != Path(rel).as_posix():
            raise Unknown(f"{where}: {rel!r} cannot be classified as disposable (a relative folder below the project, "
                          "never the project itself, its source, records or repository)")
    trees = data.get("max_build_trees", DEFAULTS["max_build_trees"])
    if type(trees) is not int or trees < 1:
        raise Unknown(f"{where}: max_build_trees is a whole number, one or more")
    return data


def limits_of(config: dict | None, machine: dict) -> dict:
    """Limits in GB from one configuration: the defaults, the machine file, then the profile and its overrides."""
    config = config or {}
    out = {k: float(machine.get(k, DEFAULTS[k])) for k in ("min_free_gb", "session_temp_gb", "shared_caches_gb")}
    out["project_gb"] = PROFILES[config.get("profile", DEFAULT_PROFILE)]
    out.update({k: float(v) for k, v in config.get("overrides", {}).items() if k != "justification"})
    out["max_build_trees"] = config.get("max_build_trees", DEFAULTS["max_build_trees"])
    return out


def stricter(a: dict, b: dict) -> dict:
    return {k: max(a[k], b[k]) if k == "min_free_gb" else min(a[k], b[k]) for k in a}


def machine_config(home: Path | None = None) -> dict:
    path = (home or Path.home()) / ".config" / "agent-skills" / "storage.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Unknown(f"{path} cannot be read: {e}") from None
    ok = isinstance(data, dict) and all(type(data.get(k, 0)) in (int, float) and data.get(k, 0) >= 0
                                        for k in ("min_free_gb", "session_temp_gb", "shared_caches_gb"))
    if not ok or not isinstance(data.get("caches", []), list):
        raise Unknown(f"{path} is not a valid machine storage file")
    return data


def effective(root: Path, in_git: bool, machine: dict | None = None) -> dict:
    """{"limits": GB values, "profile", "disposable", "protect", "notes"} for a project. Raises Unknown."""
    machine = machine_config() if machine is None else machine
    rel, notes = "ops/storage.json", []
    file = root / rel
    working = parse_config(file.read_text(encoding="utf-8"), rel) if file.is_file() else None
    committed = working
    if in_git:
        shown = git(root, "show", f"HEAD:{rel}")
        committed = parse_config(shown.stdout, f"the committed {rel}") if shown.returncode == 0 else None
        if working != committed:
            notes.append(f"{rel} differs from its committed version: per value the stricter applies, and only "
                         "committed disposable entries are cleaned")
    elif working:
        notes.append("not a git checkout: overrides are taken as written")
    if not committed and not working:
        notes.append(f"no {rel}: the {DEFAULT_PROFILE} profile's defaults apply; commit one to choose a profile")
    limits = limits_of(committed, machine)
    if working is not None and working != committed:
        limits = stricter(limits, limits_of(working, machine))
    record = root / STATE / "budget" / "project.json"         # limits declared earlier with budget.py: still in force
    if record.is_file():
        try:
            declared = json.loads(record.read_text(encoding="utf-8"))["storage"]["limits"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise Unknown(f"the project's budget record cannot be read: {e}") from None
        gib, explicit = 2 ** 30 / GB, set((committed or {}).get("overrides", {}))
        for theirs, ours in (("retained_gib", "project_gb"), ("min_free_gib", "min_free_gb"), ("scratch_gib", "session_temp_gb")):
            if theirs in declared:
                value = declared[theirs] * gib
                limits[ours] = stricter({ours: limits[ours]}, {ours: value})[ours] if ours in explicit else value
                notes.append(f"{theirs}={declared[theirs]:g} from the project's budget record applies")
    disposable = [d for d in (committed or {}).get("disposable", []) if working is None or d in working.get("disposable", [])]
    return {"limits": limits, "profile": (committed or working or {}).get("profile", DEFAULT_PROFILE),
            "disposable": disposable, "protect": list((committed or {}).get("protect", PROTECT)), "notes": notes}


# ------------------------------------------------------------------------------------- shared state, under a lock

@contextmanager
def state(root: Path):
    """The checkout's shared storage state (reservations, the last measurement), read and written under one lock, so
    that concurrent sessions cannot both take the same remainder."""
    if fcntl is None:
        raise Unknown("file locking is unavailable on this platform: budgets cannot be shared between sessions")
    folder = root / STATE / "storage"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        ignore = root / STATE / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n")
        fd = os.open(folder / "lock", os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as e:
        raise Unknown(f"the storage state cannot be opened: {e}") from None
    try:
        deadline = time.monotonic() + 10
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise Unknown("the storage state stayed locked for 10 s") from None
                time.sleep(0.02)
        path = folder / "state.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if not isinstance(data, dict) or not isinstance(data.get("reservations", []), list):
                raise ValueError("not a storage state")
        except (OSError, ValueError) as e:
            raise Unknown(f"the storage state is malformed ({e}): nothing is reserved against it; move "
                          f"{path.relative_to(root)} aside once no session is running") from None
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
    keep = [r for r in data.get("reservations", []) if r.get("until", 0) > now and _identity.liveness(
        r.get("pid"), r.get("start"), r.get("host"), r.get("boot"), local)[0] != "dead"]
    if keep != data.get("reservations", []):
        data["reservations"] = keep
    return keep


def reserve(data: dict, gb: float, hours: float = 12.0, pid: int | None = None) -> str:
    pid, local, rid = pid or os.getpid(), _identity.here(), secrets.token_hex(6)
    data.setdefault("reservations", []).append({"id": rid, "gb": gb, "pid": pid, "start": _identity.process_start(pid),
                                                "host": local["host"], "boot": local["boot"],
                                                "until": time.time() + hours * 3600})
    return rid


def release(data: dict, rid: str) -> None:
    data["reservations"] = [r for r in data.get("reservations", []) if r.get("id") != rid]


# ------------------------------------------------------------------------------------------------------ sessions

def scratch_dir(root: Path, sid: str) -> Path:
    if not sid or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in sid):
        raise Unknown(f"invalid session ID {sid!r}: letters, digits, - and _")
    return root / STATE / "scratch" / f"session-{sid}"


def session_start(root: Path, sid: str | None = None, lease_hours: float = LEASE_HOURS) -> dict:
    """Create (or renew the lease of) a session's own scratch directory. Its marker is what `clean` goes by."""
    sid = sid or secrets.token_hex(6)
    folder = scratch_dir(root, sid)
    with state(root):                                 # also makes .agent-state ignore itself
        folder.mkdir(parents=True, exist_ok=True)
    marker = folder / MARKER
    record = json.loads(marker.read_text()) if marker.exists() else {
        "kind": "session-scratch", "id": sid, "created": time.time(), "free_at_start": free_bytes(root)}
    record["lease_until"] = time.time() + lease_hours * 3600
    marker.write_text(json.dumps(record, indent=2) + "\n")
    return {"id": sid, "scratch": str(folder), "lease_until": record["lease_until"], "free_at_start": record["free_at_start"]}


def session_report(root: Path, sid: str) -> dict:
    """What a session's scratch holds, and the volume's net change since it started (every other writer included)."""
    folder = scratch_dir(root, sid)
    try:
        record = json.loads((folder / MARKER).read_text())
    except (OSError, ValueError) as e:
        raise Unknown(f"session {sid} has no readable scratch marker: {e}") from None
    return {"id": sid, **{f"scratch_{k}": v for k, v in measure([folder]).items()},
            "volume_net_change": record["free_at_start"] - free_bytes(root),
            "note": "volume_net_change is the fall in free space since the session started: it includes every other writer"}


# ------------------------------------------------------------------------------------------------------ preflight

def preflight(root, need_gb: float = 0.0, session: str | None = None, cached: bool = False, machine: dict | None = None,
              free=free_bytes, sizes=measure, reserve_as: int | None = None) -> dict:
    """{"verdict": "ok"|"warn"|"refuse"|"unknown", "reasons", "limits", "measured", "reservation"}.

    need_gb: what the operation about to start is expected to add. With reserve_as (a process ID), a passing check
    reserves that amount under the lock for that process, so that the next session sees it."""
    root, in_git = project_root(root)
    out = {"verdict": "ok", "reasons": [], "limits": {}, "measured": {}, "reservation": None, "project": str(root)}

    def worse(verdict: str, why: str) -> None:
        rank = ("ok", "warn", "unknown", "refuse")
        out["verdict"] = max(out["verdict"], verdict, key=rank.index)
        out["reasons"].append(why)

    try:
        cfg = effective(root, in_git, machine)
        limits = out["limits"] = cfg["limits"]
        out["profile"], out["reasons"] = cfg["profile"], list(cfg["notes"])
        with state(root) as data:
            held = sum(r["gb"] for r in live_reservations(data))
            last = data.get("measured")
            if cached and last and time.time() - last["at"] < CACHE_SECONDS:
                size = last
            else:
                size = data["measured"] = {**sizes([root]), "at": time.time()}
            avail = free(root)
            used, need = size["allocated"] / GB, float(need_gb)
            out["measured"] = {"allocated_gb": used, "apparent_gb": size["apparent"] / GB, "free_gb": avail / GB,
                               "reserved_gb": held, "measured_at": size["at"]}
            if avail / GB - held - need < limits["min_free_gb"]:
                worse("refuse", f"free space {avail / GB:.1f} GB less {held + need:.2f} GB reserved or needed is below "
                                f"the minimum of {limits['min_free_gb']:g} GB")
            if used > limits["project_gb"]:
                worse("refuse", f"the project already holds {used:.2f} GB allocated, over its {cfg['profile']} budget "
                                f"of {limits['project_gb']:g} GB: clean disposable artifacts, or record a justified "
                                "override in ops/storage.json")
            elif used + held + need > limits["project_gb"]:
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
            if reserve_as and need and out["verdict"] in ("ok", "warn"):
                out["reservation"] = reserve(data, need, pid=reserve_as)
    except Unknown as e:
        worse("unknown", str(e))
    return out


EXIT = {"ok": 0, "warn": 0, "unknown": 2, "refuse": 3}


def show(result: dict, out=sys.stdout) -> None:
    print(f"storage: {result['verdict']}", file=out)
    m, lim = result.get("measured", {}), result.get("limits", {})
    if m:
        print(f"project: {m['allocated_gb']:.2f} GB allocated ({m['apparent_gb']:.2f} GB apparent) of "
              f"{lim['project_gb']:g} GB ({result.get('profile')}); free {m['free_gb']:.1f} GB, minimum "
              f"{lim['min_free_gb']:g} GB; reserved by running work {m['reserved_gb']:.2f} GB", file=out)
    for line in result["reasons"]:
        print(f"note: {line}", file=out)


# ------------------------------------------------------------------------------------------------------------ run

def run(root, command: list[str], need_gb: float = 0.0, session: str | None = None, machine: dict | None = None,
        free=free_bytes, sizes=measure, interval: float = 1.0, out=sys.stderr) -> int:
    """Check, reserve, run the command in its own process group, watch free space and growth, and stop the group when
    a budget is reached. Reports apparent, allocated and volume figures at the end."""
    root, _ = project_root(root)
    pre = preflight(root, need_gb, session, machine=machine, free=free, sizes=sizes, reserve_as=os.getpid())
    show(pre, out)
    if EXIT[pre["verdict"]]:
        print(f"storage: not started ({pre['verdict']}): {' '.join(command)}", file=out)
        return EXIT[pre["verdict"]]
    limits, before, free0 = pre["limits"], pre["measured"], free(root)
    env, watched = dict(os.environ), [root]
    if session:
        folder = scratch_dir(root, session)
        session_start(root, session)
        env.update(TMPDIR=str(folder), TMP=str(folder), TEMP=str(folder))
    stopped, warned, last_look, look_cost = None, False, 0.0, 0.0
    try:
        proc = subprocess.Popen(command, env=env, start_new_session=True)
    except OSError as e:
        print(f"storage: {command[0]} could not be started: {e}", file=out)
        proc = None
    try:
        while proc is not None and proc.poll() is None:
            time.sleep(interval)
            try:
                if free(root) / GB < limits["min_free_gb"]:
                    stopped = f"free space fell below the minimum of {limits['min_free_gb']:g} GB"
                elif time.monotonic() - last_look >= max(5 * interval, 20 * look_cost):   # walking stays near 5 % of the time
                    t0 = time.monotonic()
                    used = sizes(watched)["allocated"] / GB
                    look_cost, last_look = time.monotonic() - t0, time.monotonic()
                    if used > limits["project_gb"]:
                        stopped = f"the project reached {used:.2f} GB, over its budget of {limits['project_gb']:g} GB"
                    elif used > WARN_AT * limits["project_gb"] and not warned:
                        warned = True
                        print(f"storage: warning: {used:.2f} GB of {limits['project_gb']:g} GB in use", file=out)
                    if session and not stopped:
                        temp = sizes([scratch_dir(root, session)])["allocated"] / GB
                        if temp > limits["session_temp_gb"]:
                            stopped = f"the session's temporary artifacts reached {temp:.2f} GB, over {limits['session_temp_gb']:g} GB"
            except Unknown as e:
                stopped = f"monitoring was lost ({e})"
            if stopped:
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(proc.pid, sig)
                    except ProcessLookupError:
                        break
                    try:
                        proc.wait(timeout=2)
                        break
                    except subprocess.TimeoutExpired:
                        continue
    finally:
        if proc is not None and proc.poll() is None:  # interrupted: the command does not outlive its monitor
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        try:
            with state(root) as data:
                release(data, pre["reservation"])
                after = data["measured"] = {**sizes([root]), "at": time.time()}
            print(f"storage: this command: allocated {after['allocated'] / GB - before['allocated_gb']:+.3f} GB, "
                  f"apparent {after['apparent'] / GB - before['apparent_gb']:+.3f} GB, volume free space "
                  f"{(free(root) - free0) / GB:+.3f} GB (the volume's figure includes every other writer)", file=out)
        except Unknown as e:
            print(f"storage: the end could not be measured ({e}): its growth is unknown, not zero", file=out)
    if stopped:
        print(f"storage: stopped the command: {stopped}. Partial output was kept; nothing was deleted", file=out)
        return 125
    return 127 if proc is None else proc.returncode


# ----------------------------------------------------------------------------------------------------------- scan

def scan(root, sizes=measure) -> dict:
    """Build trees (by evidence, not by name alone), worktrees beyond the primary checkout, and files in build trees
    that look unique. Read-only: it proposes nothing for removal."""
    root, in_git = project_root(root)
    cfg = effective(root, in_git, {})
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
    """Why a directory must not be removed automatically, or None. Every test must pass; any doubt refuses."""
    try:
        if path.is_symlink() or not path.is_dir():
            return "not a real directory"
        real = path.resolve()
        if real == root or root not in real.parents or real != root / path.relative_to(root):
            return "it does not resolve to a folder inside the project"
        rel = real.relative_to(root).as_posix()
        if in_git:
            if git(root, "ls-files", "--", rel).stdout.strip():
                return "git tracks files in it"
            if git(root, "check-ignore", "-q", rel + "/probe").returncode != 0:
                return "git does not ignore it: only ignored, untracked artifacts are disposable"
        for folder, dirs, files in os.walk(real, followlinks=False):
            for name in dirs + files:
                if name in REPOSITORIES:
                    return f"it holds a repository ({Path(folder, name).relative_to(root)})"
                if name != MARKER and any(fnmatch.fnmatch(name.lower(), pat) for pat in protect):
                    return (f"it holds {Path(folder, name).relative_to(root)}, which looks like a recording, a session "
                            "or a design source: move it out, or have the owner decide")
        clear, report = use(real)
        if not clear:
            return f"a process may be using it ({report})"
    except OSError as e:
        return f"it cannot be inspected: {e}"
    return None


def clean(root, session: str | None = None, abandoned: bool = False, disposable: bool = False, dry_run: bool = False,
          use=in_use, free=free_bytes, sizes=measure, now: float | None = None) -> dict:
    """Remove a session's own scratch, scratch past its lease, and committed-classified disposable directories.
    {"removed": [...], "refused": [{"path", "reason"}], "freed": {...}}. A failed removal stops the rest."""
    root, in_git = project_root(root)
    cfg, now = effective(root, in_git, {}), time.time() if now is None else now
    candidates: list[tuple[Path, tuple]] = []
    base = root / STATE / "scratch"
    if session:
        candidates.append((scratch_dir(root, session), ()))
    if abandoned and base.is_dir():
        for folder in sorted(base.glob("session-*")):
            try:
                if json.loads((folder / MARKER).read_text())["lease_until"] < now and (folder, ()) not in candidates:
                    candidates.append((folder, ()))
            except (OSError, ValueError, KeyError, TypeError):
                continue                              # no readable marker: not this tool's, so not touched
    if disposable:
        candidates += [(root / rel, tuple(cfg["protect"])) for rel in cfg["disposable"]]
    out = {"removed": [], "refused": [], "freed": None, "dry_run": dry_run}
    free0, gone = free(root), 0
    for path, protect in candidates:
        rel = path.relative_to(root).as_posix()
        if not path.exists():
            continue
        if not protect and not (path.parent == base and (path / MARKER).is_file()):
            out["refused"].append({"path": rel, "reason": "it does not carry a session scratch marker"})
            continue
        why = removal_problem(root, path, in_git and bool(protect), protect, use)
        if why:
            out["refused"].append({"path": rel, "reason": why})
            continue
        size = sizes([path])
        if not dry_run:
            shutil.rmtree(path)                       # errors propagate: nothing depends on a removal that failed
        gone += size["allocated"]
        out["removed"].append({"path": rel, "allocated_gb": size["allocated"] / GB, "apparent_gb": size["apparent"] / GB})
    out["freed"] = {"allocated_gb_removed": gone / GB, "volume_free_change_gb": (free(root) - free0) / GB,
                    "note": "allocated is an upper bound on recovery (clones share blocks); the volume's change is the "
                            "actual figure and includes every other writer"}
    return out


# --------------------------------------------------------------------------------------------------------- caches

def caches(machine: dict | None = None, evict: bool = False, home: Path | None = None, sizes=measure,
           runner=subprocess.run, which=shutil.which) -> dict:
    """Shared dependency and compiler caches against their budget. Eviction runs only each tool's own documented
    pruning command; nothing is removed by path."""
    machine = machine_config(home) if machine is None else machine
    home = home or Path.home()
    limit = float(machine.get("shared_caches_gb", DEFAULTS["shared_caches_gb"]))
    rows, total, unknown = [], 0.0, []
    for raw in (*CACHES, *machine.get("caches", [])):
        path = Path(str(raw).replace("~", str(home), 1))
        if not path.is_dir():
            continue
        try:
            gb = sizes([path])["allocated"] / GB
            total += gb
            rows.append({"path": str(path), "allocated_gb": gb})
        except Unknown as e:
            unknown.append(f"{path}: {e}")
    verdict = "unknown" if unknown else "refuse" if total > limit else "warn" if total > WARN_AT * limit else "ok"
    ran = []
    if evict:
        for tool, command in EVICT:
            if which(tool):
                r = runner(command, capture_output=True, text=True, timeout=600)
                ran.append({"command": " ".join(command), "exit": r.returncode})
    return {"verdict": verdict, "total_gb": total, "limit_gb": limit, "caches": rows, "unknown": unknown, "evicted": ran,
            "advice": ["sccache bounds itself: set SCCACHE_CACHE_SIZE", "ccache: `ccache --max-size SIZE` bounds it",
                       "Cargo prunes its own registry and git caches; a shared target directory is not bounded by any tool"]}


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
    for name in ("preflight", "run", "scan", "session", "clean", "caches"):
        p = sub.add_parser(name)
        if name != "caches":
            p.add_argument("--project", default=".")
        if name in ("preflight", "run"):
            p.add_argument("--need", type=float, default=0.0, metavar="GB")
            p.add_argument("--session")
        if name == "preflight":
            p.add_argument("--cached", action="store_true", help="reuse a measurement up to ten minutes old")
        if name == "session":
            p.add_argument("action", choices=("start", "report"))
            p.add_argument("--id")
        if name == "clean":
            p.add_argument("--session")
            p.add_argument("--abandoned", action="store_true", help="session scratch past its lease")
            p.add_argument("--disposable", action="store_true", help="directories the committed ops/storage.json lists")
            p.add_argument("--dry-run", action="store_true")
        if name == "caches":
            p.add_argument("--evict", action="store_true", help="run each cache tool's own pruning command")
    a = parser.parse_args(argv)
    try:
        if a.command == "preflight":
            r = preflight(a.project, a.need, a.session, a.cached)
            show(r)
            return EXIT[r["verdict"]]
        if a.command == "run":
            return run(a.project, command, a.need, a.session)
        root = project_root(a.project)[0] if a.command != "caches" else None
        if a.command == "scan":
            r = scan(root)
        elif a.command == "session":
            if a.action == "report" and not a.id:
                parser.error("session report needs --id")
            r = session_start(root, a.id) if a.action == "start" else session_report(root, a.id)
        elif a.command == "clean":
            if not (a.session or a.abandoned or a.disposable):
                parser.error("clean needs --session ID, --abandoned or --disposable")
            r = clean(root, a.session, a.abandoned, a.disposable, a.dry_run)
        else:
            r = caches(evict=a.evict)
        print(json.dumps(r, indent=2))
        return {"refuse": 3, "unknown": 2}.get(r.get("verdict"), 1 if r.get("refused") else 0)
    except Unknown as e:
        print(f"storage: unknown: {e}", file=sys.stderr)
        return 2


# ------------------------------------------------------------------------------------------------------ self-test

def self_test() -> list[str]:
    """Small fixtures and tiny thresholds: no test writes more than a few kilobytes, and none judges the real disk
    against the real defaults. Explicit checks, so it runs under -O."""
    failures: list[str] = []
    if os.name != "posix" or fcntl is None or shutil.which("git") is None:
        return ["this self-test needs a POSIX system with fcntl and git"]
    base = Path(tempfile.mkdtemp(prefix="storage-guard-")).resolve()
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
               HOME=str(base / "home"))
    saved_env = dict(os.environ)
    os.environ.update(env)                            # the fixtures' git identity and an empty home, for this process too
    quiet, clear, mb = open(os.devnull, "w"), (lambda path: (True, "CLEAR")), 1e-3

    def fail(msg: str) -> None:
        failures.append(msg)

    def project(name: str, config: dict | None = None, ignore: str = "build/\ntarget/\n") -> Path:
        root = base / name
        (root / "src").mkdir(parents=True)
        (root / "src" / "main.c").write_text("int main(void) { return 0; }\n")
        (root / ".gitignore").write_text(ignore)
        if config is not None:
            (root / "ops").mkdir()
            (root / "ops" / "storage.json").write_text(json.dumps({"kind": "storage", "version": 1, **config}))
        for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "init"]):
            subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
        return root

    def expect(label: str, result: dict, verdict: str, fragment: str = "") -> None:
        if result["verdict"] != verdict or fragment not in " ".join(result["reasons"]):
            fail(f"{label}: expected {verdict} {fragment!r}, got {result['verdict']} {result['reasons']}")

    roomy = {"min_free_gb": 0, "justification": "fixture: the test machine's disk is not the subject"}
    try:
        (base / "home").mkdir()
        # ---- defaults, profiles, overrides, and what counts only once committed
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
        expect("the machine file can set the minimum", preflight(plain, machine={"min_free_gb": 100}, free=lambda p: 200 * GB), "ok")
        research = project("research", {"profile": "circuit-research", "overrides": {**roomy, "project_gb": 80,
                           "justification": "fixture: an existing exception for sealed reference sweeps"}})
        cfg = effective(research, True, {})
        if cfg["limits"]["project_gb"] != 80 or cfg["profile"] != "circuit-research":
            fail(f"a committed, justified project override is not honoured: {cfg['limits']}")
        raised = json.loads((research / "ops" / "storage.json").read_text())
        raised["overrides"]["project_gb"] = 500
        raised["disposable"] = ["build"]
        (research / "ops" / "storage.json").write_text(json.dumps(raised))
        cfg = effective(research, True, {})
        if cfg["limits"]["project_gb"] != 80 or cfg["disposable"]:
            fail(f"an uncommitted relaxation or classification took effect: {cfg['limits']} {cfg['disposable']}")
        raised["overrides"]["project_gb"] = 20
        (research / "ops" / "storage.json").write_text(json.dumps(raised))
        if effective(research, True, {})["limits"]["project_gb"] != 20:
            fail("an uncommitted tightening should apply at once")
        for label, bad in [("no justification", {"overrides": {"project_gb": 99}}), ("unknown profile", {"profile": "huge"}),
                           ("unknown key", {"limit": 1}), ("disposable source", {"disposable": ["src"]}),
                           ("disposable outside", {"disposable": ["../elsewhere"]}), ("the project itself", {"disposable": ["."]})]:
            expect(f"invalid configuration ({label}) is unknown, not unlimited",
                   preflight(project(f"bad-{label.replace(' ', '-')}", bad), machine={}), "unknown")
        legacy = project("legacy", {"overrides": roomy})
        (legacy / STATE / "budget").mkdir(parents=True)
        (legacy / STATE / "budget" / "project.json").write_text(json.dumps({"storage": {"limits": {"retained_gib": 40}}}))
        cfg = effective(legacy, True, {})
        if abs(cfg["limits"]["project_gb"] - 40 * 2 ** 30 / GB) > 1e-9 or "retained_gib=40" not in " ".join(cfg["notes"]):
            fail(f"a limit declared earlier with budget.py no longer applies: {cfg['limits']}")

        # ---- a storage-intensive operation is refused when its budget would be exceeded; warnings come first
        tiny = project("tiny", {"overrides": {**roomy, "project_gb": 0.05}})
        fake = lambda gb: (lambda paths: {"allocated": int(gb * GB), "apparent": int(gb * GB)})   # noqa: E731
        expect("within budget", preflight(tiny, 0.01, sizes=fake(0.01)), "ok")
        expect("a warning before the limit", preflight(tiny, 0.01, sizes=fake(0.035)), "warn", "warning at 80%")
        expect("refused when the operation would pass the budget", preflight(tiny, 0.03, sizes=fake(0.03)), "refuse", "would pass")
        expect("refused when the project is already over", preflight(tiny, sizes=fake(0.2)), "refuse", "already holds")

        def unmeasurable(paths):
            raise Unknown("a folder could not be read")
        expect("an unmeasurable project is unknown, not within", preflight(tiny, sizes=unmeasurable), "unknown", "could not be read")
        sentinel = tiny / "ran"
        touch = [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", str(sentinel)]
        if run(tiny, touch, need_gb=1.0, out=quiet) != 3 or sentinel.exists():
            fail("run started a command whose need exceeds the budget")
        if run(tiny, touch, sizes=unmeasurable, out=quiet) != 2 or sentinel.exists():
            fail("run started a command although the project could not be measured")
        if run(tiny, touch, out=quiet) != 0 or not sentinel.exists():
            fail("run refused a command that fits")
        cli = subprocess.run([sys.executable, "-B", str(HERE / "storage_guard.py"), "run", "--need", "1", "--", *touch],
                             cwd=tiny, env=env, capture_output=True, text=True, timeout=120)
        if cli.returncode != 3 or "not started (refuse)" not in cli.stderr:
            fail(f"the command line did not refuse: {cli.returncode} {cli.stderr[:200]}")

        # ---- growth is watched while a command runs: a warning, then a stop of the whole process group
        grow = project("grow", {"overrides": {**roomy, "project_gb": 0.002}})        # 2 MB
        # the writer rests at about 88 % of the budget for many looks, so the warning does not depend on timing
        writer = ("import sys, time\nfor i in range(400):\n    open(sys.argv[1] + '/build/f%d' % i, 'wb').write(b'x' * 16384)\n"
                  "    time.sleep(3 if i == 109 else 0.005)\n")
        (grow / "build").mkdir()
        log = open(base / "grow.log", "w+")
        status = run(grow, [sys.executable, "-c", writer, str(grow)], interval=0.05, out=log)
        log.seek(0)
        text = log.read()
        written = len(list((grow / "build").iterdir()))
        if status != 125 or "stopped the command" not in text or "warning:" not in text or written >= 400:
            fail(f"a command growing past its budget was not warned about and stopped: {status}, {written} files, {text[-300:]}")
        if "allocated +" not in text or "apparent +" not in text or "volume free space" not in text:
            fail(f"run did not report allocated, apparent and volume figures: {text[-300:]}")
        with state(grow) as data:
            if data.get("reservations"):
                fail("a finished run left its reservation behind")
        low = iter([10 * GB, 10 * GB, 10 * GB] + [1] * 1000)
        slow = [sys.executable, "-c", "import time; time.sleep(30)"]
        t0 = time.monotonic()
        machine_low = project("headroom", {"overrides": {"min_free_gb": 1, "justification": "fixture"}})
        if run(machine_low, slow, free=lambda p: next(low), interval=0.05, out=quiet) != 125 or time.monotonic() - t0 > 20:
            fail("a command was not stopped when free space fell below the minimum")

        # ---- sparse files and hard links: apparent, allocated and each inode once
        sparse = project("sparse", {"overrides": roomy})
        with open(sparse / "build.bin", "wb") as fh:
            fh.truncate(64 * 1024 * 1024)
        (sparse / "data.bin").write_bytes(b"x" * 200_000)
        os.link(sparse / "data.bin", sparse / "data-link.bin")
        m = measure([sparse])
        if m["apparent"] < 64 * 1024 * 1024 or m["allocated"] > 8 * 1024 * 1024:
            fail(f"a 64 MiB sparse file should be 64 MiB apparent and nearly nothing allocated: {m}")
        if m["apparent"] > 64 * 1024 * 1024 + 300_000:
            fail(f"a hard link was counted twice: {m}")
        expect("the budget goes by allocated bytes, so a sparse file does not exhaust it",
               preflight(project("sparse-budget", {"overrides": {**roomy, "project_gb": 0.03}}), machine={}), "ok")

        # ---- concurrent sessions share one budget: the second sees the first one's reservation
        shared = project("shared", {"overrides": {**roomy, "project_gb": 0.1}})
        first = preflight(shared, 0.06, sizes=fake(0.01), reserve_as=os.getpid())
        expect("the first session reserves", first, "ok")
        expect("the second session cannot take the same remainder", preflight(shared, 0.06, sizes=fake(0.01)), "refuse",
               "reserved by running work")
        race = project("race", {"overrides": {**roomy, "project_gb": 1}})
        racers = [subprocess.Popen([sys.executable, "-B", "-c",
                                    "import sys, os, time; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1])\n"
                                    "import storage_guard as g\n"
                                    "f = lambda paths: {'allocated': 0, 'apparent': 0}\n"
                                    "r = g.preflight(sys.argv[2], 0.3, sizes=f, reserve_as=os.getpid()); print(r['verdict'], flush=True)\n"
                                    "time.sleep(30)", str(HERE), str(race)],
                                   stdout=subprocess.PIPE, text=True, env=env) for _ in range(6)]
        verdicts = sorted(p.stdout.readline().strip() for p in racers)
        for p in racers:
            p.kill()
            p.wait()
        if verdicts.count("refuse") != 3 or verdicts.count("ok") + verdicts.count("warn") != 3:
            fail(f"six simultaneous sessions of 0.3 GB in a 1 GB budget: {verdicts}")
        # ---- interrupted sessions: a dead holder's reservation is dropped, and malformed state is unknown
        with state(race) as data:
            if live_reservations(data):
                fail("reservations of killed sessions still count")
        with state(shared) as data:
            data["reservations"][0]["until"] = time.time() - 1
        expect("an expired reservation no longer counts", preflight(shared, 0.06, sizes=fake(0.01)), "ok")
        (shared / STATE / "storage" / "state.json").write_text("{not json")
        expect("malformed state is unknown", preflight(shared, 0.01, sizes=fake(0.01)), "unknown", "malformed")
        if run(shared, touch, sizes=fake(0.01), out=quiet) != 2:
            fail("run started a command against malformed state")

        # ---- temporary artifact cleanup works; unique research and user data stay
        work = project("work", {"profile": "circuit-research", "overrides": roomy, "disposable": ["build", "target", "renders"]},
                       ignore="build/\ntarget/\ncache/\n")
        s = session_start(work, "alpha")
        scratch = Path(s["scratch"])
        (scratch / "trace.raw").write_bytes(b"x" * 4096)
        for d in ("build", "target", "cache", "renders", "research"):
            (work / d).mkdir()
            (work / d / "out.o").write_bytes(b"x" * 4096)
        (work / "target" / "take-03.wav").write_bytes(b"RIFF")            # a recording left in a build tree
        (work / "research" / "sweep.csv").write_text("f,gain\n")          # unique research, classified nowhere
        os.symlink(work / "research", work / "linked")
        expect("the session's temporary artifacts are measured", preflight(work, session="alpha", machine={}), "ok")
        over = effective(work, True, {})["limits"]
        if preflight(work, session="alpha", machine={"session_temp_gb": 1e-6})["verdict"] != "refuse" or over["session_temp_gb"] != 5:
            fail("a session over its temporary budget was not refused")
        r = clean(work, session="alpha", disposable=True, dry_run=True, use=clear)
        if not scratch.exists() or not (work / "build").exists() or [x["path"] for x in r["removed"]] != [
                ".agent-state/scratch/session-alpha", "build"]:
            fail(f"a dry run removed something or proposed the wrong set: {r}")
        r = clean(work, session="alpha", disposable=True, use=clear)
        reasons = {x["path"]: x["reason"] for x in r["refused"]}
        if scratch.exists() or (work / "build").exists():
            fail(f"session scratch and a classified build directory were not removed: {r}")
        if not (work / "target" / "take-03.wav").exists() or "recording" not in reasons.get("target", ""):
            fail(f"a build directory holding a recording was removed or not explained: {reasons}")
        if not (work / "renders").exists() or "does not ignore" not in reasons.get("renders", ""):
            fail(f"a classified directory that git does not ignore was removed: {reasons}")
        if not (work / "research" / "sweep.csv").exists() or not (work / "cache").exists() or not (work / "src" / "main.c").exists():
            fail("unclassified research, an unclassified cache or source was touched")
        if r["freed"]["allocated_gb_removed"] <= 0 or "volume_free_change_gb" not in r["freed"]:
            fail(f"clean did not report what it removed and the volume's change: {r['freed']}")
        guarded = project("guarded", {"overrides": roomy, "disposable": ["build", "vendor", "linkdir", "tracked"]},
                          ignore="build/\nvendor/\nlinkdir\n")
        (guarded / "build").mkdir()
        (guarded / "vendor" / "dep" / ".git").mkdir(parents=True)
        (guarded / "elsewhere").mkdir()
        os.symlink(guarded / "elsewhere", guarded / "linkdir")
        (guarded / "tracked").mkdir()
        (guarded / "tracked" / "kept.txt").write_text("x")
        subprocess.run(["git", "-C", str(guarded), "add", "tracked"], check=True, capture_output=True)
        r = clean(guarded, disposable=True, use=lambda path: (False, "IN USE: pid 1"))
        reasons = {x["path"]: x["reason"] for x in r["refused"]}
        if r["removed"] or not all(frag in reasons.get(path, "") for path, frag in [
                ("build", "may be using it"), ("vendor", "holds a repository"), ("linkdir", "not a real directory"),
                ("tracked", "git tracks")]):
            fail(f"in-use, repository, symlink and tracked directories must all be refused: {r}")
        real = clean(guarded, disposable=True)        # the real in-use check: CLEAR removes, UNKNOWN refuses, never a guess
        if (guarded / "build").exists() == (not any(x["path"] == "build" for x in real["refused"])):
            fail(f"the real in-use check neither removed nor refused: {real}")
        stray = work / STATE / "scratch" / "session-stray"
        stray.mkdir(parents=True)
        (stray / "notes.txt").write_text("not this tool's")
        if clean(work, session="stray", use=clear)["removed"] or not stray.exists():
            fail("a folder without a scratch marker was removed")
        old = session_start(work, "old")
        session_start(work, "fresh")
        r = clean(work, abandoned=True, use=clear, now=time.time() + (LEASE_HOURS - 1) * 3600)
        if r["removed"]:
            fail("scratch inside its lease was removed as abandoned")
        marker = json.loads((Path(old["scratch"]) / MARKER).read_text())
        marker["lease_until"] = time.time() - 1
        (Path(old["scratch"]) / MARKER).write_text(json.dumps(marker))
        r = clean(work, abandoned=True, use=clear)
        if [x["path"] for x in r["removed"]] != [".agent-state/scratch/session-old"] or not (work / STATE / "scratch" / "session-fresh").exists():
            fail(f"only scratch past its lease is abandoned: {r}")
        report = session_report(work, "fresh")
        if "volume_net_change" not in report or "scratch_allocated" not in report:
            fail(f"the session report lacks its figures: {report}")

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
        subprocess.run(["git", "-C", str(many), "worktree", "add", "-q", str(base / "many-wt"), "-b", "side"], check=True,
                       capture_output=True)
        found = scan(many)
        kinds = {b["path"]: b["kind"] for b in found["builds"]}
        if kinds != {"build": "cmake", "build-debug": "cmake", "build-asan": "cmake", "app/src-tauri/target": "cargo",
                     "app/node_modules": "node"}:
            fail(f"scan found the wrong build trees: {kinds}")
        text = " ".join(found["findings"])
        if "4 build trees" not in text or "reference.wav" not in text or "many-wt" not in text or len(found["worktrees"]) != 1:
            fail(f"scan missed the build tree count, a unique-looking file or the worktree: {found['findings']}")

        # ---- shared caches are bounded, and evicted only through each tool's own command
        (base / "home" / ".cargo" / "registry").mkdir(parents=True)
        calls = []
        r = caches({"shared_caches_gb": 1}, evict=True, home=base / "home", sizes=fake(2),
                   runner=lambda cmd, **k: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0),
                   which=lambda tool: "/usr/bin/" + tool if tool == "pnpm" else None)
        if r["verdict"] != "refuse" or calls != [["pnpm", "store", "prune"]] or r["total_gb"] != 2:
            fail(f"caches over their budget, evicted through the installed tool only: {r} {calls}")
        if caches({}, home=base / "home", sizes=fake(2))["verdict"] != "ok":
            fail("2 GB of caches should be within the default 30 GB")
    except Exception as e:  # noqa: BLE001 - an unexpected state is a failure, reported rather than raised
        fail(f"unexpected {type(e).__name__}: {e}")
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
        quiet.close()
        subprocess.run(["git", "-C", str(base / "many"), "worktree", "remove", "--force", str(base / "many-wt")],
                       capture_output=True)
        shutil.rmtree(base, ignore_errors=True)
    return failures


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main(sys.argv[1:]))
