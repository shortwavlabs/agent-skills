#!/usr/bin/env python3
"""Resource budgeting: task budgets, a project storage budget, live storage enforcement, and honest accounting.

    budget.py declare [--limit DIM=N]... [--hard DIM=N]... [--owner-quote TEXT --by ID]
    budget.py check --estimate DIM=LOW:HIGH... --basis TEXT
    budget.py run [--op ID] [--what TEXT] [--estimate DIM=LOW:HIGH]... [--basis TEXT] [--write PATH]... [--scratch]
                  [--remove-scratch --cleanup-quote TEXT --by ID] [--max-wall-hours H] [--none DIM]...
                  [--owner-quote TEXT --by ID] -- COMMAND...
    budget.py record --op ID --what TEXT --set DIM=VALUE|unknown... --label L --basis TEXT [--correct REASON]
    budget.py settle --op ID            release an operation that holds a reservation, once its processes are provably gone
    budget.py ingest MANIFEST           a research-provenance run manifest, once
    budget.py ci --run ID [--repo OWNER/NAME]
    budget.py status [--handoff | --all]
    budget.py project init --name NAME | limit KEY=GIB... | root PATH... | measure | suspend --reason TEXT --by ID
                      | resume | registers PATH...|--none         (relaxing anything: --owner-quote TEXT --by ID)
                      | shared PATH [--role R] [--rebase REASON [--charge GIB]]           (always the owner's words)
    budget.py workspace add PATH --purpose TEXT --retention CLASS [...] | list | state ID STATE | candidates
                        | cleanup ID --owner-quote TEXT --by ID
    budget.py --self-test
Task commands take --task T before them (default: the current branch). No option, environment variable or file selects
another budget file, ledger or measurement: ops/budget.json and .agent-state/budget/ are fixed.

Verdicts (the worst wins; exit): within 0; unknown, reassess 1; needs-authorization 3; hard-stop, remediation-required,
suspended 4. `run` refuses on 3 and 4, and on 1 when a required value is unknown. While a command runs: 124 stopped at
its wall time, 125 at a storage or headroom threshold or because monitoring became unavailable, 130 interrupted.

Restrictions are free; relaxations need the owner. A limit only restricts. What lets an operation at a threshold start is
the owner's words given with that very command (--owner-quote, --by), in the session that heard them; a recorded
quotation is history and is never counted again, by anyone. The tool cannot verify a quotation: an agent that invents one
defeats it. Standing references are recorded and never counted here: agent-handoff's verify-auth verifies them. Unknown
is unknown, never zero.

Storage enforcement polls: it stops an ordinary growing workload near its threshold and records the overshoot. It is not
a quota or a security boundary. A burst between polls, detached processes, undeclared paths and other sessions escape
it. An observed peak is not an exact peak, and observed growth is a lower bound of what was written. After a command
ends, its final measurements are judged too: one that passed a limit, or cannot be measured, is not a success (125), and
the command's own exit status is kept beside that verdict. Nothing is deleted except one marked run-owned scratch
directory, with the owner's words given to that command and complete dependency coverage, by artifact_ops.py.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DIMS = ("cpu_hours", "wall_hours", "storage_gib", "network_gib", "ci_usd", "api_usd", "paid_gpu_usd")
STORAGE_KEYS = ("operation_growth_gib", "scratch_gib", "retained_gib", "min_free_gib", "reassess_gib", "safety_margin_gib")
TIGHTER_WHEN_LARGER = ("min_free_gib", "safety_margin_gib")
RANK = {"within": 0, "unknown": 1, "reassess": 2, "needs-authorization": 3, "hard-stop": 4, "remediation-required": 5,
        "suspended": 6}
EXIT = {"within": 0, "unknown": 1, "reassess": 1, "needs-authorization": 3, "hard-stop": 4, "remediation-required": 4,
        "suspended": 4}
FINISHED = ("completed", "failed", "stopped")
DEFAULT_OVERRUN = 1.25           # RFC 0001 D9: the approved material-deviation factor, when no budget file says otherwise
STANDARD_RUNNER = re.compile(r"^(ubuntu|windows|macos)-(latest|[0-9][0-9.]*)$")
GIB = 2 ** 30
OCCUPANCY_MAX_AGE_S = 3600       # a full project measurement is reused this long, plus what operations added since
POLL_S, SCAN_MIN_S, SCAN_FACTOR = 0.25, 1.0, 20          # headroom often; directories at most about 5 % of the time
STORAGE_GRACE_S, WALL_GRACE_S = 0.5, 5.0                 # between SIGTERM and SIGKILL
STORAGE_LIMITATIONS = ["polled: growth between two observations is not seen until the second",
                       "allocated bytes count shared copy-on-write blocks once per clone; snapshots are not counted",
                       "detached processes and undeclared output paths are not measured",
                       "free space is shared with every other writer on the volume"]
SHARED_LIMITATIONS = ["a shared location has other writers: what this operation really added to it is unknown",
                      "a file with several hard links can be in the private and in each shared figure: they are neither added nor subtracted",
                      "combined_growth (at the end) and combined_peak (the highest observed) are the largest growth of everything declared together, each "
                      "inode once, or of any part alone: not a size, and not what was charged"]
CLASSES = ("1-source", "2-evidence", "3-release", "4-state", "8-unknown", "6-dependency", "5-intermediate", "7-scratch")    # most protected first
ROLES = ("workspaces", "builds", "dependencies", "scratch", "research", "models")
_modules: dict = {}
NOTES: list[str] = []            # what the self-test observed that depends on the platform


def module(name: str):
    """A shared module: the generated copy beside this script, or the repository's own source."""
    if name not in _modules:
        path = HERE / f"{name}.py"
        if not path.exists():
            repo = HERE.parent.parent.parent
            path = {"operational_records": repo / "scripts", "artifact_ops": repo / "skills/workspace-housekeeping/scripts"
                    }.get(name, repo / "operational") / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"budget_{name}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _modules[name] = mod
    return _modules[name]


def utc() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def now() -> str:
    return utc().strftime("%Y-%m-%dT%H:%M:%SZ")


def git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def primary(root: Path) -> Path:
    """The primary checkout: every branch, session and authorized worktree of it shares one project record."""
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common).parent if common and Path(common).name == ".git" else Path(root)


def checker():
    rec = module("operational_records")
    return rec.Checker(rec.load_formats())


def parse(items, ranges: bool, names=DIMS) -> dict:
    out = {}
    for item in items or []:
        name, _, value = item.partition("=")
        if name not in names:
            raise SystemExit(f"error: unknown dimension {name!r} (known: {', '.join(names)})")
        try:
            if ranges:
                low, _, high = value.partition(":")
                low, high = float(low), float(high or low)
                if not 0 <= low <= high < math.inf:
                    raise ValueError
                out[name] = {"low": low, "high": high}
            else:
                out[name] = None if value == "unknown" else float(value)
                if out[name] is not None and not 0 <= out[name] < math.inf:
                    raise ValueError
        except ValueError:
            raise SystemExit(f"error: bad value for {name}: {value!r}") from None
    return out


# --- files --------------------------------------------------------------------------------------------------------

class Ledger:
    """One task's ledger, in this checkout's private .agent-state/budget/."""
    volumes = None                                                  # the self-test's stand-in; nothing else sets it

    def __init__(self, root: Path, task: str):
        self.root, self.task = Path(root), task
        self.path = self.state(self.root) / (f"{urllib.parse.quote(task, safe='-_.')}."
                                             f"{hashlib.sha256(task.encode()).hexdigest()[:10]}.json")
        self.budget_path = self.root / "ops" / "budget.json"

    @staticmethod
    def state(root: Path) -> Path:
        return root / ".agent-state" / "budget"

    def budget(self) -> dict | None:
        """The owner's budget file, or None (thresholds unknown). An invalid file is an error, never ignored."""
        if not self.budget_path.exists():
            return None
        data = module("operational_records").strict_json(self.budget_path.read_text(encoding="utf-8"))
        problems = checker().check_json(data, self.budget_path.name)
        if not problems:
            if data["kind"] != "budget":
                problems = [f"{self.budget_path.name}: not a budget"]
            else:
                problems = [f"{self.budget_path.name}: unknown dimension {k!r}" for k in data["per_operation"]
                            if k not in DIMS]
        if problems:
            raise SystemExit("error: the budget file is invalid:\n  " + "\n  ".join(problems))
        return data

    def empty(self) -> dict:
        return {"kind": "ledger", "version": 1, "task": self.task, "limits": {}, "hard": {}, "authorizations": [],
                "operations": []}

    def load(self) -> dict:
        if not self.path.exists():
            return self.empty()
        try:
            data = module("operational_records").strict_json(self.path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise SystemExit(f"error: the ledger is invalid; it is never trusted or rewritten: {e}") from None
        problems = checker().check_json(data, self.path.name)
        if not problems and data["kind"] != "ledger":
            problems.append(f"{self.path.name}: not a ledger")
        if not problems and data["task"] != self.task:
            problems.append(f"{self.path.name}: the ledger belongs to task {data['task']!r}")
        if not problems:
            for where, dims in [("limits", data["limits"]), ("hard", data["hard"])] + \
                    [(f"operations.{o['id']}.actual", o["actual"]) for o in data["operations"]]:
                problems += [f"{where}: unknown dimension {k!r}" for k in dims if k not in DIMS]
            problems += [f"storage.limits: unknown key {k!r}" for k in data.get("storage", {}).get("limits", {})
                         if k not in STORAGE_KEYS]
        if problems:
            raise SystemExit("error: the ledger is invalid; it is never trusted or rewritten:\n  " + "\n  ".join(problems))
        return data

    def save(self, data: dict) -> None:
        problems = checker().check_json(data, self.path.name)
        if problems:
            raise SystemExit("error: refusing to write an invalid ledger: " + "; ".join(problems))
        state = self.path.parent.parent
        if not (state / ".gitignore").exists():
            state.mkdir(parents=True, exist_ok=True)
            (state / ".gitignore").write_text("*\n")           # self-ignoring, before anything else is written there
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self.path.name}.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, indent=2) + "\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise

    @contextlib.contextmanager
    def locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            import fcntl
        except ImportError:                                        # Windows: atomic replacement only
            yield
            return
        with open(self.path.with_name(self.path.name + ".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)


class Project(Ledger):
    """The project's storage budget: one record in the primary checkout, for every task. Locked before any task ledger."""

    def __init__(self, root: Path):
        super().__init__(primary(root), "project")
        self.path = self.state(self.root) / "project.json"

    def exists(self) -> bool:
        return os.path.lexists(self.path)

    def load(self) -> dict:
        data = super().load()
        if "storage" not in data or "project" not in data:
            raise SystemExit("error: the project record is invalid; it is never trusted or rewritten")
        return data

    def resolve(self, path: str) -> Path:
        return Path(os.path.realpath(path if os.path.isabs(path) else self.root / path))


def project_of(led: Ledger) -> Project | None:
    """The project record that applies, or None when none was ever declared. A task that belonged to a project refuses
    to run without its record: a missing record is not an unlimited one."""
    proj = Project(led.root)
    proj.volumes = led.volumes
    if proj.exists():
        return proj
    name = led.load().get("project")
    if name:
        raise SystemExit(f"error: this task belongs to project {name!r}, whose record is missing: its limits cannot be "
                         "checked; ask the owner")
    return None


@contextlib.contextmanager
def both_locked(led: Ledger, proj: Project | None):
    with proj.locked() if proj else contextlib.nullcontext(), led.locked():
        yield


def find_op(data: dict, op_id: str) -> dict | None:
    return next((o for o in data["operations"] if o["id"] == op_id), None)


def unresolved(op: dict) -> bool:
    """Ended by its executor, but its process group was alive or unknown then, or the volume it wrote to was lost, and nobody
    has settled it since: an executor ending does not establish that its processes have, nor what is on that volume."""
    return op["status"] in FINISHED and "settled" not in op and \
        (op.get("process_group") in ("alive", "unknown") or "volume_lost" in op)


def holding(op: dict) -> bool:
    """Whether an operation still holds its reservation."""
    return op["status"] == "running" or unresolved(op)


def new_op_id(data: dict, prefix: str = "op") -> str:
    taken = {o["id"] for o in data["operations"]}
    n = len(taken) + 1
    while f"{prefix}-{n}" in taken:
        n += 1
    return f"{prefix}-{n}"


# --- verdicts -----------------------------------------------------------------------------------------------------

def tracked(data: dict, extra: dict | None = None) -> list[str]:
    seen = set(data["limits"]) | set(data["hard"]) | set(extra or {})
    for o in data["operations"]:
        seen |= set(o.get("estimate", {})) - {"basis"}
        seen |= set(o["actual"])
    return [d for d in DIMS if d in seen]


def evaluate(data: dict, budget: dict | None, planned: dict | None = None, approved: bool = False) -> tuple[str, dict, list[str]]:
    """(overall verdict, per-dimension rows, reasons) for the ledger, plus an optional planned estimate. `approved`: the
    owner's words for this operation were given with this command. Recorded references are history and never count."""
    overrun = budget["material_overrun"] if budget else DEFAULT_OVERRUN
    thresholds = budget["per_operation"] if budget else None
    rows, reasons = {}, []
    for dim in tracked(data, planned):
        known = sum(o["actual"][dim] for o in data["operations"]
                    if o["status"] in FINISHED and o["actual"].get(dim) is not None)
        unknown = [o["id"] for o in data["operations"] if o["status"] in FINISHED and dim in o["actual"]
                   and o["actual"][dim] is None]
        pending = sum(max(0, o.get("estimate", {}).get(dim, {}).get("high", 0) - (o["actual"].get(dim) or 0))
                      for o in data["operations"] if o["status"] == "planned" or holding(o))
        new = (planned or {}).get(dim, {}).get("high", 0)
        total = known + pending + new
        limit, hard = data["limits"].get(dim), data["hard"].get(dim)
        verdict, why = "within", []
        if hard is not None and known > 0 and known >= hard:
            verdict, why = "hard-stop", [f"{dim}: {known:g} already reaches the hard limit {hard:g}"]
        elif hard is not None and total > hard:
            verdict, why = "needs-authorization", [f"{dim}: {known:g} + planned {pending + new:g} would pass the hard "
                                                   f"limit {hard:g}; only the owner can raise it"]
        elif limit is not None and total > limit:
            verdict, why = "needs-authorization", [f"{dim}: {known:g} + planned {pending + new:g} would pass the task "
                                                   f"budget {limit:g}"]
        elif new > 0 and not approved:
            threshold = thresholds.get(dim) if thresholds is not None else None
            if thresholds is None:
                verdict, why = "unknown", [f"{dim}: no budget file, so the per-operation threshold is unknown"]
            elif threshold is not None and total >= threshold:
                verdict, why = "needs-authorization", [f"{dim}: {total:g} for this task's related operations reaches the "
                                                       f"per-operation threshold {threshold:g} (R2)"]
        late = [o["id"] for o in data["operations"] if o["status"] in FINISHED and o["actual"].get(dim) is not None
                and dim in o.get("estimate", {}) and o["actual"][dim] > overrun * o["estimate"][dim]["high"]]
        if RANK[verdict] < RANK["reassess"] and late:
            verdict, why = "reassess", [f"{dim}: {', '.join(late)} passed {overrun:g} x the high estimate: reassess "
                                        "before continuing"]
        declared = limit is not None or hard is not None or dim in (planned or {})
        if verdict == "within" and unknown and declared:          # an undeclared dimension never poisons the verdict
            verdict, why = "unknown", [f"{dim}: unknown for {', '.join(unknown)}; {known:g} is a lower bound"]
        rows[dim] = {"known": known, "unknown": len(unknown), "planned": pending + new, "limit": limit, "hard": hard,
                     "verdict": verdict}
        reasons += why
    overall = max((r["verdict"] for r in rows.values()), key=RANK.get, default="within")
    return overall, rows, reasons


def locations(proj: Project, pdata: dict) -> list[tuple[Path, dict | None, dict | None]]:
    """Every registered location that may hold project storage (roots, then workspaces not yet removed), with its workspace
    and its volume record, exactly as it was registered, so that a later redirection shows."""
    known = {x["path"]: x["volume"] for x in pdata["storage"].get("locations", [])}
    out = [(r, None, known.get(r)) for r in pdata["storage"]["roots"]] + \
        [(w["path"], w, w.get("volume")) for w in pdata.get("workspaces", []) if w["state"] != "removed"]
    return [(Path(os.path.abspath(proj.root / path)), w, rec) for path, w, rec in out]


def registered(proj: Project, pdata: dict) -> list[tuple[Path, dict | None]]:
    return [(p, w) for p, w, _ in locations(proj, pdata)]


# --- shared locations ---------------------------------------------------------------------------------------------
# Used by others too, so never part of private occupancy. Four quantities, never used for one another: what a location measures, its
# growth between two observations, the budget charge derived from that growth by one fixed rule, and what this project caused (unknown).

def shared_of(pdata: dict) -> list[dict]:
    return pdata["storage"].get("shared", [])


def lies_in(path, top) -> bool:
    """Whether a path is `top` or in it: by name, or by identity, because a directory can have several names (another case, a
    second mount)."""
    path, top = Path(os.path.abspath(path)), Path(os.path.abspath(top))
    if path == top or top in path.parents:
        return True
    for p in (path, *path.parents):
        with contextlib.suppress(OSError):
            if os.path.samestat(os.stat(p), os.stat(top)):
                return True
    return False


def another_name(pdata: dict, write) -> str | None:
    """Why a declared path is refused: it leads into or around a shared location by identity and not by name, so that the location's volume,
    directory and size would be checked under one name and written under another."""
    for p in write:
        for s in shared_of(pdata):
            for inside, top in ((Path(p), Path(s["path"])), (Path(s["path"]), Path(p))):
                if inside != top and top not in inside.parents and lies_in(inside, top):
                    return f"{p} is another name of the shared location {s['path']}, or of what holds it: declare it by its registered path"
    return None


def read_shared(measure, volumes, path: str, without, **kw) -> dict:
    """One shared location, on the mount it stands on and no other: anything mounted in it that is not carved out, a folder or a file, makes it
    unmeasurable. An entry that is gone when its mount is asked for holds nothing of another one."""
    ops = module("artifact_ops")
    volumes = volumes or ops.VOLUMES
    try:
        held = volumes.mount(path)
    except (OSError, ops.Unmeasurable) as e:
        raise ops.NotWithin(f"{path}: {e}") from None

    def within(x) -> bool:
        for last in (False, True):
            try:
                return volumes.mount(x, False) == held
            except (OSError, ops.Unmeasurable) as e:
                if not os.path.lexists(x):
                    return True
                if last:
                    raise ops.NotWithin(str(e)) from None
    try:
        return measure([path], exclude=without, within=within, **kw)
    except ops.VolumeUnavailable:
        raise
    except ops.Unmeasurable as e:
        raise (ops.NotWithin if isinstance(e, ops.NotWithin) else ops.Unmeasurable)(f"{path}: {e}") from None


def not_shared(pdata: dict, path) -> None:
    for s in shared_of(pdata):
        if lies_in(path, s["path"]):
            raise SystemExit(f"refused: {path} is in the shared location {s['path']}: one path has one accounting")


def inner(pdata: dict, path) -> list[str]:
    """The other shared locations in a folder: each is carved out of it, whether the folder is private or shared."""
    return [s["path"] for s in shared_of(pdata) if lies_in(s["path"], path) and not lies_in(path, s["path"])]


def carved(proj: Project, pdata: dict) -> list[dict]:
    """The shared locations in a private one. What stands there is left out, so it must be established to be them."""
    return [s for s in shared_of(pdata) if any(lies_in(s["path"], p) for p, _ in registered(proj, pdata))]


def touched(pdata: dict, write) -> list[dict]:
    """The shared locations that writing there may grow: the innermost one that holds a path, and all that a path holds."""
    out = []
    for p in write:
        around = [s for s in shared_of(pdata) if lies_in(p, s["path"])]
        closest = max(around, key=lambda s: sum(lies_in(s["path"], x["path"]) for x in around), default=None)
        out += [s for s in shared_of(pdata) if (s is closest or lies_in(s["path"], p)) and s not in out]
    return out


def at_work(pdata: dict, path: str, but: str | None = None) -> list[str]:
    """This project's operations that declared a shared location and are not established to have ended, whoever executes them."""
    return [o["id"] for o in pdata["operations"] if o["id"] != but and any(x["path"] == path for x in o.get("storage", {}).get("shared", []))
            and (o["status"] == "running" or (unresolved(o) and o.get("process_group") != "empty"))]


def observe(pdata: dict, s: dict, value: int | None, ident: str | None = None, begins: bool = False) -> int:
    """One observation of a shared location, always under the project lock, so each interval between two of them is judged once, however
    many operations overlap in it. An increase is charged to the project when one of its operations was at work (`ident`, unless it only
    `begins`, or another), and otherwise it is unattributed: nobody's. A decrease refunds nothing. An interval that could not be
    measured is unknown and stays so: no later measurement fills it in. Returns what was added to the charge."""
    others, last = at_work(pdata, s["path"], ident), s["last"]["allocated"]
    added = 0
    if value is not None and last is not None:
        kind = "shrunk" if value < last else "charged" if others or not begins else "unattributed"
        s[kind] += abs(value - last)
        added = left = value - last if kind == "charged" else 0
        for o in sorted((o for o in pdata["operations"] if o["id"] in others or (o["id"] == ident and not begins)), key=lambda o: o["id"] != ident):
            used = min(left, remaining(o))                          # its own first, then those at work in the order they began
            left -= used
            o.update({"reserved_charged": o.get("reserved_charged", 0) + used} if used else {})
    if ident and ident not in s["unknown"] and (not others if value is None else last is None and not begins):
        s["unknown"].append(ident)
    if value is not None or not others:                             # another one's interval goes on, and its end will cover this one
        s["last"] = {"at": now(), "allocated": value}
    return added


def begin(pdata: dict, shared: list[dict], read: dict, ident: str) -> list[dict]:
    """What an operation's record says of the shared locations it declared, as it begins."""
    return [{"path": s["path"], "baseline": read.get(s["path"]), "overlaps": at_work(pdata, s["path"]), "causal_contribution": "unknown",
             "charge_added": observe(pdata, s, read.get(s["path"]), ident, True)} for s in shared]


def overlapped(pdata: dict, s: dict, ident: str, at_start: list[str]) -> list[str]:
    """Every operation of this project that overlapped one that ends now: those at work when it began, and those that began since."""
    ids = [o["id"] for o in pdata["operations"] if any(x["path"] == s["path"] for x in o.get("storage", {}).get("shared", []))]
    return at_start + (ids[ids.index(ident) + 1:] if ident in ids else [])


def charges(pdata: dict) -> tuple[int, list[str]]:
    """(the budget charge of this project, the operations whose intervals are unknown). Not a measurement, a bound or a cause."""
    return sum(s["charged"] for s in shared_of(pdata)), [f"{o} in {s['path']}" for s in shared_of(pdata) for o in s["unknown"]]


class Declared:
    """Everything one operation declared as written, in one pass: its private paths, and each shared location apart and on its mount, each inode
    once within each. Three figures that are never one another: `allocated` is a growth since the first pass, not a size (the largest of any part
    alone and of all of them together, each inode once over all, so that what shrinks hides nothing that grew); `private` is that of the private paths;
    `consumed` is what `retained_gib` would be compared with, beyond its start, if it were observed now: a projection, kept nowhere."""

    def __init__(self, measure, private: list, proj: Project, pdata: dict, shared: list[dict]):
        self.measure, self.private, self.volumes = measure, private, proj.volumes
        self.parts = [("", private, [x for p in private for x in inner(pdata, p)])] + \
            [(s["path"], [s["path"]], inner(pdata, s["path"])) for s in shared]
        self.first, self.now, self.peak, self.logical = None, {}, {}, None
        self.start, self.seen, self.ident = {}, {}, None

    def follow(self, pdata: dict, ident: str, new: int = 0) -> None:
        """What was charged and observed since it began, by the record as it is now, whoever observed it; and the reservations that cover growth there:
        its own (`new`), and those of the operations that were at work when it began or began since."""
        some, ops = [s for s in shared_of(pdata) if any(s["path"] == x[0] for x in self.parts)], pdata["operations"]
        ids, others = [o["id"] for o in ops], {i for s in some for i in at_work(pdata, s["path"], ident)}
        if self.ident is None:
            self.ident, self.own, self.start = ident, new, {s["path"]: s["charged"] for s in some}
            self.held = sum(remaining(o) for o in ops if o["id"] in others)
        self.pool = self.own + self.held + sum(o.get("reserved_bytes", 0) for o in (ops[ids.index(ident) + 1:] if ident in ids else ())
                                               if any(x["path"] in self.start for x in o.get("storage", {}).get("shared", [])))
        for s in some:
            last = s["last"]["allocated"]
            self.seen[s["path"]] = (s["charged"] - self.start[s["path"]], self.seen.get(s["path"], (0, 0))[1] if last is None else last)

    def __call__(self, _=None) -> dict:
        ops, also, failed, out = module("artifact_ops"), set(), None, {"entries": 0, "seconds": 0.0, "new": 0}
        self.now, self.logical = {}, None
        for name, paths, without in self.parts:
            try:
                m = read_shared(self.measure, self.volumes, name, without, also=also) if name else self.measure(paths, exclude=without, also=also)
            except ops.Unmeasurable as e:
                failed = e if failed is None or isinstance(e, ops.NotWithin) else failed     # a known boundary is not hidden by what cannot be read
                continue
            self.now[name] = m["allocated"]
            self.logical = self.logical if name else m["logical"]
            self.peak[name] = max(self.peak.get(name, 0), m["allocated"])
            out = {k: v + m[k] for k, v in out.items()}
        if failed:
            raise failed
        now_ = {**self.now, None: out["new"]}
        self.first = self.first or now_
        private = self.now[""] - self.first[""]
        return {**out, "logical": self.logical, "allocated": max(now_[k] - self.first[k] for k in now_), "private": private,
                "consumed": private + sum(charged + max(0, self.now[path] - last) for path, (charged, last) in self.seen.items())}


class Guard:
    """The volumes of some locations: is each still the one it was registered on? Asked before anything acts on them, at every
    look while a command runs, and before its result is judged. Between two looks nothing is prevented."""

    def __init__(self, proj: Project, entries):
        self.proj, self.entries = proj, list(entries)               # (path, workspace, volume record)
        self.external = any(rec and rec["place"] == "external" for _, _, rec in self.entries)

    @classmethod
    def everything(cls, proj: Project, pdata: dict) -> "Guard":
        return cls(proj, locations(proj, pdata))

    @classmethod
    def of(cls, proj: Project, pdata: dict, paths, scratch: bool = False, named=()) -> "Guard":
        """The given paths, each with the record of the closest registered location that holds it. An unregistered path is
        not guarded: limits refuse it, and without limits nothing is judged by it. `named` are the paths as they were given: one
        that names a registered location which is now redirected, or leads off its volume, is refused, wherever it leads."""
        places, entries = locations(proj, pdata) + [(Path(s["path"]), s, s["volume"]) for s in shared_of(pdata)], []

        def closest(p):
            return max([x for x in places if p == x[0] or x[0] in p.parents], key=lambda x: len(x[0].parts), default=None)
        for p, n in zip(paths, named or paths):
            held, meant = closest(p), closest(n)
            if held:
                entries.append((p, held[1] if p == held[0] else None, held[2]))
            if n != p and meant:
                entries += ([(p, None, meant[2])] if meant[2] and meant != held else []) + [meant]
        if scratch:                                                 # always in the checkout, so on its volume
            entries.append((scratch_base(proj), None, {"place": "local"}))
        return cls(proj, entries)

    @classmethod
    def workspace(cls, proj: Project, w: dict) -> "Guard":
        """One workspace as it was registered, not where its path leads now."""
        return cls(proj, [(Path(os.path.abspath(proj.root / w["path"])), w, w.get("volume"))])

    def record(self) -> list[dict]:
        """What an operation begins on, kept with it. A location registered before identities was just seen to be local."""
        return [{"path": str(p), "volume": rec or {"place": "local"}, **({"ino": w["ino"]} if w and "retention" not in w else {})}
                for p, w, rec in self.entries]

    def problem(self):
        """None, or the VolumeUnavailable of the first location whose volume is not verified."""
        ops = module("artifact_ops")
        for p, w, rec in self.entries:
            state, why = ops.volume_state(p, self.proj.root, rec, self.proj.volumes, (w or {}).get("ino"))
            if state != "verified":
                return ops.VolumeUnavailable(p, state, why)
            if w and "retention" not in w:                          # a shared location: gone or replaced is not empty
                try:
                    if os.lstat(p).st_ino == w["ino"]:
                        continue
                    state, why = "wrong", "another directory stands at the path of this shared location"
                except OSError as e:
                    state, why = "absent", f"the directory of this shared location is not there ({e.strerror})"
                lost = ops.VolumeUnavailable(p, state, why)
                lost.args = (f"{p}: {why}",)
                return lost
        return None

    def check(self) -> None:
        found = self.problem()
        if found:
            raise found


def is_scratch(w: dict | None) -> bool:
    return w is not None and w["retention"] in ("diagnostic", "disposable")


def estimated(pdata: dict) -> dict | None:
    """A recent full measurement, plus what operations added since, never minus what they removed; None where that is not known."""
    seen = pdata["storage"].get("observed")
    stamp = module("operational_records").parse_timestamp
    if not seen or not 0 <= (utc() - stamp(seen["at"])).total_seconds() < OCCUPANCY_MAX_AGE_S:
        return None
    grown = []
    for o in pdata["operations"]:
        s = o.get("storage")
        if o["status"] in FINISHED and s and not s.get("counted"):
            grown.append((None if s.get("end") is None or s.get("baseline") is None
                          else max(0, s["end"] - s["baseline"]), bool(o.get("workspace"))))
    if any(g is None for g, _ in grown):
        return None
    return dict(seen, retained=seen["retained"] + sum(g for g, _ in grown), scratch=seen["scratch"] + sum(g for g, s in grown if s), estimated=True)


def occupancy(proj: Project, pdata: dict, measure, fresh: bool = False) -> dict:
    """Allocated bytes of everything registered, each inode once. A recent full measurement is reused (`estimated`). Raises
    Unmeasurable: also when the volume of any registered location is not verified, before and after measuring, because what is
    not there now would count as nothing."""
    guard, out = Guard.everything(proj, pdata), carved(proj, pdata)
    guard.entries += [(Path(s["path"]), s, s["volume"]) for s in out]
    guard.check()
    recent = None if fresh else estimated(pdata)
    if recent:
        return recent
    places = registered(proj, pdata)
    without = {"exclude": [s["path"] for s in out]} if out else {}
    every = measure([p for p, _ in places], **without)
    scratch = measure([p for p, w in places if is_scratch(w)], **without)
    guard.check()
    for o in pdata["operations"]:
        if o["status"] in FINISHED and "storage" in o:
            o["storage"]["counted"] = True                          # this measurement already includes it
    pdata["storage"]["observed"] = {"at": now(), "retained": every["allocated"], "scratch": scratch["allocated"],
                                    "entries": every["entries"] + scratch["entries"],
                                    "seconds": round(every["seconds"] + scratch["seconds"], 4)}
    return pdata["storage"]["observed"]


def occupancy_basis(occ: dict) -> str:
    return (f"estimated: the full measurement of {occ['at']} plus what operations recorded since; anything changed outside "
            "this tool since then is not in it") if occ.get("estimated") else f"measured {occ['at']}"


def reserved_bytes(pdata: dict) -> int:
    """What operations may still add (a settled one keeps what it had reserved, as history). A running operation counts
    whoever holds it, and so does an ended one whose process group is alive or unknown, until it is settled."""
    return sum(remaining(o) for o in pdata["operations"] if holding(o))


def remaining(o: dict) -> int:
    """What is left of a reservation: an increase that was charged under it is in the charge, and is not counted twice."""
    return max(0, o.get("reserved_bytes", 0) - o.get("reserved_charged", 0))


def retained_now(proj: Project, pdata: dict, measure):
    """What `retained_gib` is compared with at an operation's end, by the record as it is now, under its lock: private occupancy plus the accumulated
    charge, and no reservation. None where it does not apply, (used, charge, limit), or why it is not established. Only a measurement, never an
    estimate, says that it was passed."""
    if "retained_gib" not in pdata["storage"]["limits"] or not shared_of(pdata):
        return None
    limit, (charge, unknown) = pdata["storage"]["limits"]["retained_gib"] * GIB, charges(pdata)
    if unknown:
        return f"the budget charge for shared locations is unknown: {', '.join(unknown)}"
    try:
        occ = occupancy(proj, pdata, measure)                       # an estimate too stands on the volumes of everything it is of
        if occ.get("estimated") and occ["retained"] + charge > limit:
            occ = occupancy(proj, pdata, measure, True)
    except module("artifact_ops").Unmeasurable as e:
        return f"retained storage cannot be established: {e}"
    return occ["retained"] + charge, charge, limit


def project_verdict(pdata: dict, occ: dict | None, new: int = 0, scratch: bool = False) -> tuple[str, list[str]]:
    limits = {k: v * GIB for k, v in pdata["storage"]["limits"].items()}
    if "moratorium" in pdata:
        m = pdata["moratorium"]
        return "suspended", [f"the project is suspended since {m['declared']}: {m['reason']}; only the owner resumes it"]
    if occ is None:
        return ("unknown", ["the project's occupancy is unknown"]) if limits else ("within", [])
    verdict, why, held = "within", [], reserved_bytes(pdata)
    charge, unknown = charges(pdata)
    part = f"; {charge / GIB:.3g} of it is the budget charge for shared locations, not a measurement" if shared_of(pdata) else ""

    def worse(v: str, text: str) -> None:
        nonlocal verdict
        why.append(text)
        verdict = max(verdict, v, key=RANK.get)

    hard = "retained_gib" in limits
    if unknown and (hard or "reassess_gib" in limits):
        worse("unknown" if hard else "reassess", f"the budget charge for shared locations is unknown: not observed throughout, or not to its end: {', '.join(unknown)}. "
              + ("" if hard else "Whether the reassessment level is reached is not established. ") + "Only the owner re-bases it (project shared PATH --rebase REASON)")
    for key, used, applies in (("retained_gib", occ["retained"] + charge, True), ("scratch_gib", occ["scratch"], scratch)):
        if key not in limits:
            continue
        name = key[:-4]
        if used > limits[key]:
            worse("remediation-required", f"{name} storage {used / GIB:.3g} GiB ({occupancy_basis(occ)}{part if key == 'retained_gib' else ''}) already exceeds its limit "
                  f"{limits[key] / GIB:.3g}: nothing is deleted or re-baselined; remediate or ask the owner")
        elif applies and used + held + new > limits[key]:
            worse("needs-authorization", f"{name} storage {used / GIB:.3g}{' (' + part[2:] + ')' if part and key == 'retained_gib' else ''} + reserved {held / GIB:.3g} + planned "
                  f"{new / GIB:.3g} GiB would pass its limit {limits[key] / GIB:.3g}")
    if new and "operation_growth_gib" in limits and new > limits["operation_growth_gib"]:
        worse("needs-authorization", f"planned growth {new / GIB:.3g} GiB would pass the per-operation limit")
    if "reassess_gib" in limits and occ["retained"] + charge + held + new >= limits["reassess_gib"]:
        worse("reassess", f"retained storage {(occ['retained'] + charge + held + new) / GIB:.3g} GiB reaches the reassessment level")
    if unknown and hard and RANK[verdict] < RANK["needs-authorization"]:
        verdict = "unknown"                                         # a reassessment level that is reached does not hide it
    return verdict, why


# --- monitoring ---------------------------------------------------------------------------------------------------

class Monitor:
    """Free space at every tick; allocated size of the written paths at most SCAN_FACTOR times less often than it costs,
    and at once when free space falls quickly. Stops early enough that the recent rate, until the next look and through
    the termination grace, would not pass the limit; but never, for growth, inside the operation's own reservation, which
    preflight showed to fit. Headroom has no such floor: other writers share it."""

    def __init__(self, paths, limits: dict, baseline: int, retained: int, scratch: int | None, measure, free, clock,
                 allowance: int = 0, verify=lambda: None, pool=None):
        self.paths, self.limits, self.baseline = paths, limits, baseline
        self.retained, self.scratch = retained, scratch             # project occupancy besides this operation's growth
        self.measure, self.free, self.clock, self.allowance = measure, free, clock, allowance
        self.verify = verify                                        # after each reading, before any of it is kept or acted on
        self.pool = pool or (lambda: allowance)                     # the reservations that retained growth may come under
        self.used = {"operation_growth_gib": 0, "retained_gib": 0, "scratch_gib": 0}
        self.private = 0                                            # the highest observed growth of its own paths
        self.current = self.peak = baseline
        self.growth = self.logical = 0
        self.margin = limits.get("safety_margin_gib", 0)
        self.checks = self.scans = self.entries = 0
        self.scan_s, self.interval = 0.0, SCAN_MIN_S
        t = clock()
        self.last_scan = self.last_free_at = t
        self.volumes = {p: [free(p)] * 2 for p in {module("artifact_ops").existing(p) for p in paths}}   # [start, min]
        self.last_free = {p: v[0] for p, v in self.volumes.items()}
        self.free_at_scan = dict(self.last_free)

    def tick(self, force: bool = False):
        """None, or (reason, measured, limit, threshold) when the operation must stop. Raises Unmeasurable."""
        t = self.clock()
        dt, fell = max(t - self.last_free_at, 1e-6), 0
        hit, read = None, {p: self.free(p) for p in self.volumes}
        self.verify()
        for p, f in read.items():
            self.checks += 1
            rate = max(0, self.last_free[p] - f) / dt
            self.volumes[p][1] = min(self.volumes[p][1], f)
            fell = max(fell, self.free_at_scan[p] - f)
            self.last_free[p] = f
            if "min_free_gib" in self.limits:
                threshold = self.limits["min_free_gib"] + self.margin + rate * (POLL_S + STORAGE_GRACE_S)
                if f <= threshold:
                    hit = hit or ("headroom", f, int(self.limits["min_free_gib"]), int(threshold))
        self.last_free_at = t
        room = min([self.limits[k] - start - self.used[k] for k, start in (("operation_growth_gib", 0), ("retained_gib", self.retained))
                    if k in self.limits], default=math.inf)
        quick = fell >= max(room / 4, 1 << 20) and t - self.last_scan >= POLL_S
        if force or hit or quick or t - self.last_scan >= self.interval:
            hit = self.scan(t) or hit
        return hit

    def uses(self, m: dict) -> dict:
        """What a measurement says of each limit, beyond its start. Only an operation that declared a shared location has several figures (Declared)."""
        grown = m["allocated"] - self.baseline
        return {"operation_growth_gib": grown, "retained_gib": m.get("consumed", grown), "scratch_gib": m.get("private", grown)}

    def scan(self, t: float):
        m = self.measure(self.paths)
        self.verify()
        self.scans, self.entries, self.scan_s = self.scans + 1, self.entries + m["entries"], self.scan_s + m["seconds"]
        step, before, self.used = m["allocated"] - self.current, self.used, self.uses(m)
        since, self.private = max(t - self.last_scan, POLL_S), max(self.private, self.used["scratch_gib"])
        self.interval = max(SCAN_MIN_S, SCAN_FACTOR * m["seconds"])
        self.growth += max(0, step)
        self.current, self.logical = m["allocated"], m["logical"]
        self.peak = max(self.peak, self.current)
        self.last_scan, self.free_at_scan = t, dict(self.last_free)
        for key, start, allowance in (("operation_growth_gib", 0, self.allowance), ("retained_gib", self.retained, self.pool()), ("scratch_gib", self.scratch, self.allowance)):
            if key in self.limits and start is not None:
                value, last, rate = start + self.used[key], self.limits[key] - self.margin, max(0, self.used[key] - before[key]) / since
                if value + rate * (self.interval + STORAGE_GRACE_S) >= last:
                    self.interval = max(POLL_S, SCAN_FACTOR * m["seconds"])          # close: look as often as affordable
                threshold = max(last - rate * (self.interval + STORAGE_GRACE_S), min(start + allowance, last))
                if self.used[key] > 0 and (value > threshold or value >= last):
                    return key[:-4], value, int(self.limits[key]), int(max(0, threshold))
        return None


def group_members(pgid: int) -> list[int] | None:
    """Live (not zombie) processes of a process group, from ps. None when the listing failed or cannot be complete (it
    must at least show this process): unknown is never an empty group."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,pgid=,stat="], capture_output=True, text=True, timeout=10)
        rows = [line.split() for line in r.stdout.splitlines() if line.strip()]
        listed = {int(row[0]): (int(row[1]), row[2]) for row in rows}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None
    if r.returncode != 0 or os.getpid() not in listed:
        return None
    return [pid for pid, (group, stat_) in listed.items() if group == pgid and not stat_.startswith("Z")]


def stop_group(child: subprocess.Popen, grace: float) -> str:
    """Stops this executor's own process group: SIGTERM, then SIGKILL to whatever is left, its leader or not. The leader is
    reaped last, so its group ID cannot be another's meanwhile. Returns empty, alive or unknown."""
    pgid = child.pid                                               # start_new_session made the child its group's leader
    if child.returncode is not None and not group_members(pgid):   # already reaped: never signal a possibly reused group
        return "unknown" if group_members(pgid) is None else "empty"
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signal.SIGTERM)
    end = time.monotonic() + grace
    while time.monotonic() < end and group_members(pgid) != []:    # unknown waits the whole grace
        time.sleep(0.02)
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signal.SIGKILL)
    with contextlib.suppress(subprocess.TimeoutExpired):
        child.wait(timeout=5)
    for _ in range(50):
        left = group_members(pgid)
        if not left:
            break
        time.sleep(0.02)
    return "unknown" if left is None else "alive" if left else "empty"


class Interrupted(BaseException):
    """The executor itself was told to stop."""


@contextlib.contextmanager
def stop_signals():
    """SIGTERM and SIGHUP reach the running operation as an interruption, so it is stopped and settled."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def handler(signum, _):
        raise Interrupted(signum)
    old = {s: signal.signal(s, handler) for s in (signal.SIGTERM, getattr(signal, "SIGHUP", signal.SIGTERM))}
    try:
        yield
    finally:
        for s, h in old.items():
            signal.signal(s, h)


# --- scratch workspaces -------------------------------------------------------------------------------------------

def scratch_base(proj: Project) -> Path:
    return Path(os.path.realpath(proj.root)) / ".agent-state" / "scratch"


def make_scratch(proj: Project, op: dict, task: str, purpose: str) -> dict:
    """A marked directory this run owns, with its own work/ and tmp/."""
    base = scratch_base(proj)
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    ident = f"{utc().strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(4)}"
    path = base / ident
    path.mkdir(mode=0o700)
    (path / "work").mkdir()
    (path / "tmp").mkdir()
    (path / module("artifact_ops").MARKER).write_text(json.dumps({"id": ident, "task": task, "operation": op["id"]}))
    st = os.lstat(path)
    return {"id": ident, "path": str(path), "purpose": purpose, "retention": "disposable", "state": "active",
            "created": now(), "task": task, "operation": op["id"], "dev": st.st_dev, "ino": st.st_ino, "run_owned": True,
            "holder": op["executor"], "volume": {"place": "local"}}


def dependency_records(proj: Project, pdata: dict) -> tuple[dict[str, str], list[tuple[str, str]], set[str]]:
    """(paths that records rely on and the kind of record, (name, text) of every record, digests whose only copy may be anywhere), from the
    whole authoritative scope: the registers the project declared, their run manifests, the release records (release_records), the
    handoff records and the registered workspaces of this checkout. Raises Unmeasurable when any of it is missing, invalid, unreadable or
    undeclared: coverage that is not established protects everything. Records outside this scope are not known to it."""
    ops, rec = module("artifact_ops"), module("operational_records")

    def fail(why: str):
        raise ops.Unmeasurable(why)
    declared = pdata["storage"].get("registers")
    if declared is None:
        fail("the project has not declared which provenance registers apply (project registers PATH... or --none)")
    registers = {os.path.realpath(proj.resolve(r)) for r in declared}
    found = _registers_in_checkout(proj.root)
    if isinstance(found, str):
        fail(found)
    if found - registers:
        fail("an undeclared provenance register exists: " + ", ".join(sorted(os.path.basename(os.path.dirname(x)) + "/" +
                                                                         os.path.basename(x) for x in found - registers)))
    paths, texts, digests = [], [], set()

    def read(path: Path, kind: str) -> dict:
        try:
            text = path.read_text(encoding="utf-8")
            record_ = rec.strict_json(text)
        except (OSError, ValueError) as e:
            fail(f"{path.name}: {e.__class__.__name__}")
        problems = checker().check_json(record_, path.name)
        if problems or record_.get("kind") != kind:
            fail(f"{path.name} is not a valid {kind} record: " + "; ".join(problems[:2] or ["another kind"]))
        texts.append((path.name, text))
        return record_
    for r in sorted(registers):
        data = read(Path(r), "research")
        top = Path(git(Path(r).parent, "rev-parse", "--show-toplevel") or Path(r).parent)
        paths += [str(top / s["preserved"]) for s in data["sources"] if s["preserved"]]
        digests |= {s["sha256"] for s in data["sources"] if not s["preserved"]}
        for ref in data["runs"]:
            paths.append(str(top / ref["path"]))
            m = read(top / ref["path"], "run")
            for item in [*m["inputs"], *m.get("config", []), *m["outputs"], *([m["criteria"]] if "criteria" in m else []),
                         *([m["criteria"]["amendment"]] if "amendment" in m.get("criteria", {}) else [])]:
                if item.get("path"):
                    paths.append(str(top / item["path"]))
    handoffs = proj.root / ".agent-state" / "handoffs"
    if os.path.lexists(handoffs):
        for top, dirs, names in os.walk(handoffs, onerror=lambda e: fail(f"handoff records: {e.strerror}")):
            for name in (d for d in dirs if os.path.islink(os.path.join(top, d))):
                fail(f"handoff records: {name} is a link to a folder, which is not read")
            for name in names:
                try:
                    texts.append((name, (Path(top) / name).read_text(encoding="utf-8", errors="surrogateescape")))
                except OSError as e:
                    fail(f"handoff record {name}: {e.strerror}")
    texts += [(f"workspace {w['id']}", "\n".join(w.get("depends_on", []))) for w in pdata.get("workspaces", []) if w["state"] != "removed"]
    released, more, bytes_ = release_records(proj.root, fail)
    return {**{os.path.realpath(x): "release" for x in released}, **{os.path.realpath(x): "provenance" for x in paths}}, texts + more, digests | bytes_


def _git_search(root: Path, *args):
    """A finished `git` search (0 found, 1 not) of the repository there, whatever the environment names (a hook's does); or None: also when it
    complained, since what it could not read may hold what is searched for."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True, timeout=60, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return None if r.returncode not in (0, 1) or r.stderr else r


def _in_git(path: str) -> bool:
    """Whether a folder holds what git tracks: in the index or the last commit of any repository that it lies in; or is one itself, which is not asked
    (nor is one further down: _holds). Raises Unmeasurable."""
    found = os.path.lexists(os.path.join(path, ".git"))
    for top in Path(path).parents:
        if os.path.lexists(top / ".git"):
            spec = ["--", ":(icase,literal)" + os.path.relpath(path, top)]
            r = _git_search(top, "ls-files", "-z", "--with-tree=HEAD", *spec)       # the index, and what it lacks of the last commit
            if r is None and getattr(_git_search(top, "rev-parse", "--verify", "-q", "HEAD"), "returncode", 0):
                r = _git_search(top, "ls-files", "-z", *spec)       # no commit yet
            if r is None or r.returncode:
                raise module("artifact_ops").Unmeasurable(f"what git tracks of it in {top} could not be read")
            found |= bool(r.stdout)
    return found


def _release_folder(root: Path) -> Path | None:
    """`ops/releases` of a checkout, or None: established not to be there. Raises Unmeasurable for anything else, such as a link or no permission."""
    for p in (root / "ops", root / "ops" / "releases"):
        try:
            plain = stat.S_ISDIR(os.lstat(p).st_mode)
        except FileNotFoundError:
            return None
        except OSError as e:
            raise module("artifact_ops").Unmeasurable(f"{os.path.relpath(p, root)}: {e.strerror}") from None
        if not plain:
            raise module("artifact_ops").Unmeasurable(f"{os.path.relpath(p, root)} is not a plain folder")
    return p


def _blobs(root: Path, names: list[bytes]):
    """[(name, content)] of `REVISION:PATH` names, each content once; None when one of them cannot be read."""
    if not names:
        return []
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "cat-file", "--batch"], input=b"\n".join(names) + b"\n", capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    out, rest = {}, r.stdout
    for name in names:
        head, _, rest = rest.partition(b"\n")
        parts = head.split(b" ")
        if r.returncode or r.stderr or len(parts) != 3 or parts[1] != b"blob":
            return None
        out.setdefault(parts[0], (name, rest[:int(parts[2])]))
        rest = rest[int(parts[2]) + 1:]
    return list(out.values())


RELEASES = {"artifact-manifest": (), "publication-plan": ("release",), "rollback-plan": ("withdraws", "target"), "release": ("candidate",)}     # the records each one needs
RELEASE_KIND = re.compile(rb'"(artifact-manifest|publication-plan|rollback-plan)"')
REPOSITORY = {".git", ".hg", ".svn", ".jj"}                       # a folder or a file: what is in it, or where it points, is not looked at
RECORD_MAX = 4 * 2 ** 20                                          # no record is larger: a manifest of thousands of subjects is not


def _named(value):
    """(path, digest) of every file or folder that a record names, by the formats: `path`, or `id` of an artifact that is a file."""
    if isinstance(value, dict):
        where = value.get("path", value.get("id") if value.get("type") == "file" else None)
        if isinstance(where, str):
            yield where, value.get("sha256")
    for v in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
        yield from _named(v)


def release_records(root: Path, fail) -> tuple[set[str], list[tuple[str, str]], set[str]]:
    """The same three of the release records of a checkout, whatever their class or state. In `ops/releases`, where release records belong, every
    JSON file is a valid record or is named by one; elsewhere, what a search of the checkout shows: JSON files, ignored ones too, and files
    of any name that git does not ignore. What a record needs is followed, its digest compared; what it names is protected. The tips of all local
    refs are read as they are. Not seen: ignored files of other names, history that no ref holds, another checkout, a nested repository."""
    rec, base, paths, texts, digests = module("operational_records"), root / "ops" / "releases", set(), [], set()
    known, done, stray, queue, kinds = set(), set(), set(), [], checker().f["json"]

    def parsed(raw: bytes):
        try:
            record_ = rec.strict_json(raw.decode("utf-8"))
        except ValueError:
            return None
        return record_ if isinstance(record_, dict) and isinstance(record_.get("kind"), str) else {}

    def read(path: Path, kind=None, sha=None, named=False) -> None:
        """Queues a record: of the kind that another one needs, or whatever valid one it is. What is merely `named` need not be one."""
        real, raw = os.path.realpath(path), None
        try:
            if stat.S_ISREG(os.stat(path).st_mode) and os.stat(path).st_size <= RECORD_MAX:
                raw = path.read_bytes()
        except FileNotFoundError:
            pass
        except OSError as e:
            fail(f"release record {os.path.relpath(path, root)}: {e.strerror}")
        record_ = None if raw is None else parsed(raw)
        if not record_ or record_["kind"] not in kinds:
            if kind or (record_ is None and not named):
                fail(f"release record {os.path.relpath(path, root)} is missing, or not readable as one")
            stray.add(real)
            return
        problems = checker().check_json(record_, path.name)
        if problems or (kind and record_["kind"] != kind):
            fail(f"{os.path.relpath(path, root)} is not a valid {kind or record_['kind']} record: " + "; ".join(problems[:2] or ["another kind"]))
        if sha and hashlib.sha256(raw).hexdigest() != sha:
            fail(f"release record {os.path.relpath(path, root)} changed since it was recorded")
        if real not in done:
            done.add(real)
            queue.append((path, record_, raw))

    if _release_folder(root):
        for top, dirs, names in os.walk(base, onerror=lambda e: fail(f"release records: {e.strerror}")):
            for x in (Path(top) / n for n in dirs + names):
                if x.is_symlink():
                    fail(f"{x.name} in ops/releases is a link")
                if x.suffix == ".json" and not x.is_dir():
                    read(x)
    for flag, spec in (("--no-exclude-standard", ["--", "*.json"]), ("-I", [])):
        r = _git_search(root, "grep", "--untracked", flag, "-l", "-z", "-E", "-e", RELEASE_KIND.pattern.decode(), *spec)
        if r is None:
            fail("the checkout could not be searched for release records")
        for x in (root / os.fsdecode(n) for n in r.stdout.split(b"\0") if n):
            if base in x.parents:
                continue
            record_ = parsed(x.read_bytes()) if os.path.isfile(x) and os.path.getsize(x) <= RECORD_MAX else None
            if record_ is None and x.suffix == ".json":
                fail(f"{os.path.relpath(x, root)} may be a release record, and is not readable as one")
            if record_ and record_["kind"] in RELEASES:
                read(x)
    unnamed = set(stray)
    while queue:
        path, record_, raw = queue.pop()
        paths.add(os.path.realpath(path))
        texts.append((path.name, raw.decode("utf-8")))
        known.add(hashlib.sha256(raw).hexdigest())
        digests |= {d["sha256"] for d in record_.get("dependencies", ())}
        for key in RELEASES.get(record_["kind"], ()):
            if record_[key]:
                read(root / record_[key]["path"], "artifact-manifest" if key == "candidate" else "release", record_[key].get("sha256"))
        for where, sha in _named(record_):
            paths.add(os.path.realpath(root / where))
            if os.path.isfile(root / where):
                read(root / where, named=True)
            elif sha and not os.path.lexists(root / where):
                digests.add(sha)                                    # what it names is gone: a copy may be anywhere
    if unnamed - paths:
        fail(f"{os.path.basename(min(unnamed - paths))} in ops/releases is no record, and none names it")
    refs, head = _git_search(root, "for-each-ref", "--format=%(objectname)"), _git_search(root, "rev-parse", "--verify", "-q", "HEAD")
    if refs is None or head is None:
        fail("the refs of this repository could not be read")
    tips = sorted({*refs.stdout.decode().split(), *head.stdout.decode().split()})
    for spec, pattern in (("*.json", RELEASE_KIND.pattern.decode()), ("ops/releases/*.json", '"release"')) if tips else ():
        r = _git_search(root, "grep", "-l", "-z", "-E", "-e", pattern, *tips, "--", spec)
        blobs = _blobs(root, [n for n in r.stdout.split(b"\0") if n]) if r else None
        if blobs is None:
            fail("the refs of this repository could not be searched for release records")
        for name, raw in blobs:
            record_, sha = parsed(raw), hashlib.sha256(raw).hexdigest()
            if record_ and record_["kind"] in RELEASES and sha not in known:      # as it is: not checked, and not followed
                known.add(sha)
                texts.append((f"{os.fsdecode(name).rsplit('/', 1)[-1]} of another revision", raw.decode("utf-8")))
                paths |= {os.path.realpath(root / where) for where, _ in _named(record_)}
                digests |= {x["sha256"] for x in record_.get("dependencies", ()) if isinstance(x, dict) and isinstance(x.get("sha256"), str)}
    return paths, texts, digests - known


def _registers_in_checkout(root: Path) -> set[str] | str:
    """Provenance registers git sees in the checkout (tracked or untracked, not ignored), or why that is not established.
    A cross-check of the declaration, not an index: ignored files and other places are only covered by declaring them."""
    def grep(*args):
        r = _git_search(root, "grep", "--untracked", *args)
        return r and subprocess.CompletedProcess(r.args, r.returncode, os.fsdecode(r.stdout))
    r = grep("-l", "-z", "-E", '"kind"[[:space:]]*:[[:space:]]*"research"', "--", "*.json")
    if r is None:
        return "the checkout could not be searched for registers"
    if r.returncode == 1:
        control = grep("-q", "-e", ".")                             # the same search must be able to find something
        return set() if control is not None and control.returncode == 0 else \
            "the search for registers has no known positive here, so an empty result establishes nothing"
    out = set()
    for name in filter(None, r.stdout.split("\0")):
        path = os.path.realpath(root / name)
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return f"{name} may be a register and cannot be read"
        if isinstance(data, dict) and data.get("kind") == "research" and isinstance(data.get("sources"), list):
            out.add(path)
    return out


def _holds(path: str, digests: set[str]) -> str | None:
    """Why a workspace's own contents protect it: a repository, a release record in it, or the content of something that a record knows by its digest only, a
    file's or a whole tree's (release-governance's digest of a folder). Raises Unmeasurable."""
    ops = module("artifact_ops")
    if digests and ops.measure([path])["logical"] > 2 * GIB:
        raise ops.Unmeasurable("sources kept by digest only exist, and this workspace is too large to compare with them")
    entries: list[tuple[str, str, str]] = []                        # (folder, path, its line in a tree's digest), in the order of that digest
    tops = [path]
    for top, dirs, names in os.walk(path, onerror=lambda e: (_ for _ in ()).throw(ops.Unmeasurable(str(e.strerror)))):
        here = {n.casefold() for n in dirs + names}
        if here & REPOSITORY or {"head", "objects", "refs"} <= here:          # a bare one has no name of its own
            return f"it holds a repository (in {os.path.relpath(top, path)})"
        dirs.sort()
        tops += [os.path.join(top, d) for d in dirs if not os.path.islink(os.path.join(top, d))]
        for name in sorted(dirs + names):
            f = os.path.join(top, name)
            try:
                st = os.lstat(f)
                mode = stat.S_IMODE(st.st_mode)
                if stat.S_ISLNK(st.st_mode):
                    entries.append((top, f, f"L {{}} {mode:o} {os.readlink(f)}\n"))
                elif stat.S_ISDIR(st.st_mode):
                    entries.append((top, f, f"D {{}} {mode:o}\n"))
                elif not stat.S_ISREG(st.st_mode):
                    raise OSError(0, "not a regular file")
                else:
                    with open(f, "rb") as fh:
                        start = fh.read(RECORD_MAX + 1) if st.st_size <= RECORD_MAX else b""
                    if RELEASE_KIND.search(start) or re.search(rb'"kind"\s*:\s*"release"', start):
                        return f"it holds what may be a release record ({name})"
                    if digests:
                        h = hashlib.sha256(start)
                        if st.st_size > RECORD_MAX:
                            with open(f, "rb") as fh:
                                for block in iter(lambda: fh.read(1 << 20), b""):
                                    h.update(block)
                        if h.hexdigest() in digests:
                            return "it holds the content of a source kept by digest only"
                        entries.append((top, f, f"F {{}} {mode:o} {h.hexdigest()}\n"))
            except OSError as e:
                raise ops.Unmeasurable(f"{name}: {e.strerror}") from None
    for top in tops if digests else ():
        h = hashlib.sha256()
        for folder, f, line in entries:
            if folder == top or folder.startswith(top + os.sep):
                h.update(line.replace("{}", os.path.relpath(f, top), 1).encode())
        if h.hexdigest() in digests:
            return "it holds the content of a folder kept by digest only"
    return None


def dependency_scope(proj: Project, pdata: dict):
    """dependency_records, or the reason coverage is not established: computed once for any number of workspaces."""
    try:
        return dependency_records(proj, pdata)
    except module("artifact_ops").Unmeasurable as e:
        return str(e)


def cleanup_blockers(proj: Project, pdata: dict, w: dict, scope=None, contents: bool = True) -> list[str]:
    """Why a workspace is not eligible for cleanup. Age is not among the reasons, for or against. The same for a listing and a removal; what can be
    removed here (a run's own) is also looked into (`contents`). Only a run's own scratch can be eligible, established as such: nothing else here
    establishes a class, and a registration, a retention or a recorded class does not."""
    out, ops = [], module("artifact_ops")
    lost = Guard.workspace(proj, w).problem()
    if lost:
        return [str(lost)]
    if w["state"] not in ("completed", "eligible", "cleanup-failed"):
        out.append(f"its state is {w['state']}")
    if w["retention"] not in ("reference", "diagnostic", "disposable"):
        out.append(f"it holds {w['retention']} evidence")
    if w.get("storage_class") in CLASSES[:5]:                       # a class can only protect: no class, or a lower one, makes nothing eligible
        out.append(f"its storage class is {w['storage_class']}")
    if w.get("run_owned") and w["retention"] == "disposable":
        out += ops.scratch_problems(Path(w["path"]), scratch_base(proj), w["id"], w.get("dev"), w.get("ino"), use=lambda _: (True, ""), resuming=w["state"] == "cleanup-failed")
    else:
        out.append("its class is not established, by its registration, retention or recorded class (workspace-housekeeping: classify it first)")
    out += [f"it holds the shared location {s['path']}" for s in shared_of(pdata) if lies_in(s["path"], w["path"])]
    out += [f"operation {o['id']} is not established to have ended" for o in pdata["operations"]
            if o.get("workspace") == w["id"] and holding(o)]
    if w.get("depends_on"):
        out.append("it depends on " + ", ".join(w["depends_on"]))
    h = w.get("holder")
    if h:
        state, why = module("process_identity").liveness(h.get("pid"), h.get("process_start"), h.get("host"), h.get("boot"))
        if state != "dead" and h.get("pid") != os.getpid():
            out.append(f"its holder is {state} ({why})")
    scope = dependency_scope(proj, pdata) if scope is None else scope
    if isinstance(scope, str):
        return out + [f"dependency coverage is not established: {scope}"]
    try:
        real, root = os.path.realpath(w["path"]), os.path.realpath(proj.root)
        paths, texts, digests = scope
        if _in_git(real):
            out.append("git tracks files in it (committed, staged or both), or it is a repository")
        places, recorded = locations(proj, pdata), {x["path"]: x for x in pdata["storage"].get("locations", [])}
        for p, other, _ in places:                                  # what is registered to be kept, in it or around it (not around the whole checkout)
            rec = other or recorded.get(str(p), {})
            kept = [x for x in (rec.get("storage_class"), rec.get("retention")) if x in (*CLASSES[:5], "original", "qualification")]
            if kept and rec.get("id") != w["id"] and (lies_in(p, real) or (lies_in(real, p) and not lies_in(root, p))):
                out.append(f"it {'holds' if lies_in(p, real) else 'lies in'} {p}, registered as {kept[0]}")
        tops = [Path(root), *(Path(os.path.realpath(p)) for p, other, _ in places if other is None)]
        around = [(os.path.relpath(a, root), str(a)) for a in Path(real).parents if any(t in a.parents for t in tops) and not lies_in(root, a)]

        def named(text: str) -> bool:
            return w["id"] in text or ops.names(text, os.path.relpath(real, root), real) or any(ops.names(text, *a, True) for a in around)
        for p in sorted(paths):
            if lies_in(p, real) or lies_in(real, p):
                out.append(f"a {paths[p]} record references {os.path.basename(p)}" + (", which contains it" if not lies_in(p, real) else "") +
                           (" (words for a cleanup do not cover that: workspace-housekeeping, release-governance)" if paths[p] == "release" else ""))
        out += [f"{n} names it" for n in sorted({n for n, text in texts if n != f"workspace {w['id']}" and named(text)})]
        held = _holds(w["path"], digests) if contents and not out and w.get("run_owned") and os.path.lexists(w["path"]) else None
        out += [held] if held else []
    except module("artifact_ops").Unmeasurable as e:
        out.append(f"dependency coverage is not established: {e}")
    return out


@contextlib.contextmanager
def _release_lock(root: Path):
    """release-governance's lock on this checkout's release records, without waiting: None when it is held, or when there are established to be none;
    else why not. The commands that create a manifest or a record do not take it."""
    with contextlib.ExitStack() as held:
        try:
            base = _release_folder(root)
            if base:
                import fcntl
                fd = os.open(base, os.O_RDONLY)
                held.callback(os.close, fd)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            why = None
        except BlockingIOError:
            why = "a release record of this checkout is being changed"
        except (ImportError, OSError, module("artifact_ops").Unmeasurable) as e:
            why = f"the lock of the release records of this checkout cannot be taken ({e})"
        yield why


def cleanup(proj: Project, ident: str, approval: dict | None, use=None) -> tuple[bool, str]:
    """Removes one run-owned disposable scratch directory, with the owner's words given to this command. The record is set
    to cleanup-failed before the first deletion, so an interruption stays discoverable and resumable."""
    ops = module("artifact_ops")
    with proj.locked(), _release_lock(proj.root) as unlocked:
        pdata = proj.load()
        w = next((x for x in pdata.get("workspaces", []) if x["id"] == ident), None)
        if w is None:
            raise SystemExit(f"error: no workspace {ident}")
        if unlocked:
            return False, f"refused: {unlocked}"
        lost = Guard.workspace(proj, w).problem()
        if lost:                                                    # before "already gone": what is not mounted, or redirected, is not gone
            return False, f"refused: {lost}"
        if w["state"] == "cleanup-failed" and not os.path.lexists(w["path"]):
            w.update(state="removed", outcome="found already gone when an interrupted removal was resumed; that removal's "
                                              "counts were not recorded")
            pdata["storage"].pop("observed", None)
            proj.save(pdata)
            return True, w["outcome"]
        why = cleanup_blockers(proj, pdata, w, contents=True)
        if approval is None or approval.get("source") != "owner-session":
            why.append("the owner's words were not given with this command (--owner-quote, --by): eligibility is not "
                       "authorization, and a recorded quotation is not either")
        else:
            check_reference(approval)
        if not w.get("run_owned") or w["retention"] != "disposable":
            why.append("only a run's own disposable scratch is removed here; anything else goes through "
                       "workspace-housekeeping and an owner-approved manifest")
        if why:
            return False, "refused: " + "; ".join(why)
        previous = w["state"]
        w.update(state="cleanup-failed", outcome="removal started, not finished", authorization=approval)
        proj.save(pdata)

        def unused(path) -> tuple[bool, str]:                       # the last question before the first deletion: is it in use, and is it still no record's
            clear, report = (use or ops.in_use)(path)
            since = cleanup_blockers(proj, pdata, w) if clear else []
            return clear and not since, "; ".join(since) or report
        result = ops.remove_scratch(Path(w["path"]), scratch_base(proj), w["id"], w["dev"], w["ino"], [s["path"] for s in shared_of(pdata)],
                                    resuming=previous == "cleanup-failed", volumes=proj.volumes, use=unused)
        removed = result["status"] == "removed"
        text = f"{result['status']}, {result['removed_entries']} entries" + \
            (": " + "; ".join(result["problems"]) if result["problems"] else "") + \
            (f"; free space {result['free_before']} -> {result['free_after']} bytes, other writers included" if removed else "")
        w.update(state="removed" if removed else previous if result["status"] == "refused" else "cleanup-failed", outcome=text)
        if removed:
            pdata["storage"].pop("observed", None)
        proj.save(pdata)
        return removed, text


# --- the executor -------------------------------------------------------------------------------------------------

def declare(led: Ledger, limits: dict, hard: dict, reference: dict | None) -> list[str]:
    """Sets the task budget. Declaring or lowering only restricts; raising a declared value needs the owner's words.
    Returns notes."""
    notes, proj = [], project_of(led)
    with led.locked():
        data = led.load()
        raised = []
        for kind, values in (("limits", limits), ("hard", hard)):
            for dim, value in values.items():
                if value is None:
                    raise SystemExit(f"error: a limit cannot be unknown ({dim})")
                previous = data[kind].get(dim)
                if previous is not None and value > previous:
                    raised.append(f"{dim} ({kind})")
        merged_limits, merged_hard = {**data["limits"], **limits}, {**data["hard"], **hard}
        for dim in set(merged_limits) & set(merged_hard):
            if merged_limits[dim] > merged_hard[dim]:
                raise SystemExit(f"error: the task budget for {dim} ({merged_limits[dim]:g}) cannot exceed its hard limit "
                                 f"({merged_hard[dim]:g})")
        if raised and (reference is None or reference["source"] != "owner-session"):
            raise SystemExit(f"needs-authorization: raising {', '.join(raised)} needs the owner's words in this session "
                             "(--owner-quote with --by)")
        if reference is not None:
            notes.append(add_reference(data, reference))
        data["limits"].update(limits)
        data["hard"].update(hard)
        if proj:
            data["project"] = proj.load()["project"]
        led.save(data)
    return notes


def check_reference(reference: dict) -> None:
    problems, c = [], checker()
    c.check_object(reference, "authorization-reference", "authorization", problems)
    if problems:
        raise SystemExit("error: " + "; ".join(problems))


def add_reference(data: dict, reference: dict) -> str:
    check_reference(reference)
    data["authorizations"].append(reference)
    if reference["source"] != "owner-session":
        return "recorded, never counted here: agent-handoff's verify-auth verifies a standing reference"
    return "recorded as history: a quotation this tool cannot verify, and which permits nothing in a later command or session"


def refuse(out, verdict: str, reasons) -> int:
    for r in reasons:
        out(f"  {r}")
    out(f"refused: {verdict}")
    return EXIT[verdict]


def run(led: Ledger, command: list[str], *, op_id: str | None = None, what: str | None = None, estimate=None,
        basis: str | None = None, write=(), max_wall_hours: float | None = None, none=(), scratch: bool = False,
        remove_scratch: bool = False, approval: dict | None = None, cleanup_approval: dict | None = None, out=print,
        measure=None, free=None, clock=time.monotonic) -> int:
    """Executes COMMAND as one operation: refuses, reserves, measures, monitors, stops, judges, settles. `approval` is the
    owner's words, given with this command, for reaching a threshold; `cleanup_approval` those for removing its scratch:
    neither is the other. `measure`, `free` and `clock` exist for the self-test; nothing on the command
    line reaches them."""
    ops, pi = module("artifact_ops"), module("process_identity")
    measure, free = measure or ops.measure, free or ops.free_bytes
    estimate, budget, proj = estimate or {}, led.budget(), project_of(led)
    named, write = [Path(os.path.abspath(p)) for p in write], [Path(os.path.realpath(p)) for p in write]
    monitor = workspace = guard = declared = None
    shared: list[dict] = []
    with both_locked(led, proj):
        data, pdata = led.load(), proj.load() if proj else None
        if approval is not None:
            need_owner("this operation", approval)
            check_reference(approval)
        verdict, rows, reasons = evaluate(data, budget, estimate or None, approval is not None)
        if RANK[verdict] >= RANK["needs-authorization"]:
            return refuse(out, verdict, reasons)
        if remove_scratch and (cleanup_approval is None or cleanup_approval.get("source") != "owner-session"):
            return refuse(out, "needs-authorization", ["removing scratch needs the owner's words for that, with this command "
                                                       "(--cleanup-quote, --by); a recorded quotation is not authority"])
        blind = [d for d, r in rows.items() if r["hard"] is not None and r["unknown"]]
        blind += [f"{d} (no estimate)" for d in data["hard"] if d in ("wall_hours", "cpu_hours", "storage_gib")
                  and d not in estimate and d not in none]
        if blind:
            return refuse(out, "unknown", [f"under a hard limit, but not established: {', '.join(blind)}"])
        op_id = op_id or new_op_id(data)
        if find_op(data, op_id) is not None:
            raise SystemExit(f"error: operation {op_id} already exists in this task")
        if scratch and not proj:
            raise SystemExit("error: --scratch needs a project record (budget.py project init)")
        limits = {k: v * GIB for k, v in pdata["storage"]["limits"].items()} if proj else {}
        new_bytes = int(estimate.get("storage_gib", {}).get("high", 0) * GIB)
        if proj:
            verdict, why = project_verdict(pdata, None if limits else {"retained": 0, "scratch": 0})
            if verdict == "suspended":
                return refuse(out, verdict, why)
            alias = another_name(pdata, write)                      # before anything is measured or asked under another name
            if alias:
                return refuse(out, "unknown", [alias])
            shared = touched(pdata, write)
            also = [Path(s["path"]) for s in shared if Path(s["path"]) not in write]
            guard = Guard.of(proj, pdata, write + also, scratch, named + also)     # first: nothing below may act on an unverified volume
            guard.entries += [(Path(x["path"]), x, x["volume"]) for s in shared for x in shared_of(pdata)      # what is carved out of them
                              if x not in shared and x["path"] in inner(pdata, s["path"])]
            if guard.problem():
                return refuse(out, "unknown", [str(guard.problem())])
        occ, to_scratch = None, scratch
        private = [p for p in write if not any(lies_in(p, s["path"]) for s in shared)]
        if limits:
            to_scratch = scratch or any(is_scratch(w) and (p == r or r in p.parents) for p in private
                                        for r, w in registered(proj, pdata))
            missing = [] if write or scratch else ["no writable output or scratch path is declared (--write, --scratch)"]
            if "storage_gib" not in estimate and "storage_gib" not in none:
                missing.append("no storage estimate (--estimate storage_gib=LOW:HIGH)")
            elif not basis and "storage_gib" in estimate:
                missing.append("the storage estimate states no basis (a pilot, a measured rate, a scaling model)")
            places = [p for p, _ in registered(proj, pdata)]
            missing += [f"{p} is not under a registered root, workspace or shared location" for p in private
                        if not any(p == r or r in p.parents for r in places)]
            if missing:
                return refuse(out, "unknown", missing)
        here, start = pi.here(), pi.process_start(os.getpid())
        executor = {"agent": "agent", "host": here["host"], "pid": os.getpid() if start else None, "process_start": start,
                    **({"boot": here["boot"]} if here["boot"] else {})}
        op = {"id": op_id, "what": what or " ".join(command)[:200], "status": "running", "started": now(), "actual": {},
              "executor": executor, **({"authorization": approval} if approval else {}),
              **({"guarded": guard.record()} if guard and guard.entries else {})}
        if estimate:
            op["estimate"] = {"basis": basis or "not stated", **estimate}
        wall_left = None
        if "wall_hours" in data["hard"]:                           # the reservation is the cap, so concurrent ones add up
            wall_left = estimate["wall_hours"]["high"] * 3600 if "wall_hours" in estimate else 0.0
        if max_wall_hours is not None:
            wall_left = min(wall_left, max_wall_hours * 3600) if wall_left is not None else max_wall_hours * 3600
        paths, whole, base, begun = private + [Path(s["path"]) for s in shared], measure, None, []
        if limits or write or scratch:
            try:
                if shared:                                          # observed first, so that what is charged by now is judged below
                    whole = declared = Declared(measure, private, proj, pdata, shared)
                    try:
                        base = declared()
                    except ops.Unmeasurable as e:
                        if limits or isinstance(e, ops.NotWithin):  # something else is mounted there: no limit is needed to refuse that
                            raise
                    guard.check()
                    begun = begin(pdata, shared, declared.now, f"{led.task}/{op_id}")
                    declared.follow(pdata, f"{led.task}/{op_id}", new_bytes)
                if limits:
                    occ = occupancy(proj, pdata, measure)
                    verdict, why = project_verdict(pdata, occ, new_bytes, to_scratch)
                    held = reserved_bytes(pdata)
                    for p in {ops.existing(x) for x in paths + ([scratch_base(proj)] if scratch else [])}:
                        have, floor = free(p), limits.get("min_free_gib", 0) + limits.get("safety_margin_gib", 0)
                        if "min_free_gib" in limits and have <= floor:
                            verdict = max(verdict, "hard-stop", key=RANK.get)
                            why.append(f"{have / GIB:.3g} GiB free is already at or below the minimum {floor / GIB:.3g}")
                        elif "min_free_gib" in limits and have - held - new_bytes < floor:
                            verdict = max(verdict, "needs-authorization", key=RANK.get)
                            why.append(f"{have / GIB:.3g} GiB free, less {(held + new_bytes) / GIB:.3g} reserved and planned, "
                                       f"would fall below the minimum {floor / GIB:.3g}")
                if guard:
                    guard.check()                                   # after the free space was read, before it is judged
                if limits:
                    if verdict == "unknown" or RANK[verdict] >= RANK["needs-authorization"]:
                        proj.save(pdata)
                        return refuse(out, verdict, why)
                    reasons += why
                for p in write if not limits else ():              # declared, and known not to be there: no budget allows that
                    if ops.unmounted_folder(p, os.path.realpath(led.root), led.volumes or ops.VOLUMES):
                        return refuse(out, "unknown", [f"{p} lies where volumes are mounted, and nothing is mounted there"])
                if scratch:
                    workspace = make_scratch(proj, op, led.task, op["what"])
                    paths.append(Path(workspace["path"]))
                    if declared:
                        declared.private.append(paths[-1])
                        declared.first = None
                base = whole(paths) if base is None or scratch else base
                if limits:                                          # (reads the free space it starts from)
                    held = reserved_bytes(pdata) - (declared.held if declared else 0)      # what those may add there is in what is observed there
                    monitor = Monitor(paths, limits, base["allocated"], occ["retained"] + charges(pdata)[0] + held,
                                      occ["scratch"] + reserved_bytes(pdata) if to_scratch else None, whole, free, clock,
                                      new_bytes, guard.check, (lambda: declared.pool) if declared else None)
                if guard:
                    guard.check()
            except ops.Unmeasurable as e:
                if workspace:                                      # created, so registered: nothing is left untracked
                    pdata.setdefault("workspaces", []).append(dict(workspace, state="interrupted"))
                    proj.save(pdata)
                if limits or workspace or isinstance(e, ops.NotWithin):
                    return refuse(out, "unknown", [f"a required measurement is unavailable: {e}"])
                base, begun = None, begun or begin(pdata, shared, {}, f"{led.task}/{op_id}")
            op["storage"] = {"paths": [str(p) for p in paths], "baseline": None if base is None else declared.now[""] if declared else base["allocated"],
                             "limitations": STORAGE_LIMITATIONS + (SHARED_LIMITATIONS if declared else []), **({"shared": begun} if declared else {}),
                             **({"occupancy_basis": occupancy_basis(occ)} if occ else {})}
        if workspace:
            op["workspace"] = workspace["id"]
            pdata.setdefault("workspaces", []).append(workspace)
        data["operations"].append(op)
        if proj:
            data["project"] = pdata["project"]
        led.save(data)                                              # first, so a reservation never exists without it
        if proj:
            pdata["operations"].append(dict(op, id=f"{led.task}/{op_id}", reserved_bytes=new_bytes))
            proj.save(pdata)
    for r in reasons:
        out(f"  note: {r}")
    env, temp0, temp_mtime = None, set(), None
    if workspace:
        tmp = Path(workspace["path"]) / "tmp"
        env = {**os.environ, "TMPDIR": str(tmp), "TMP": str(tmp), "TEMP": str(tmp),
               "BUDGET_SCRATCH": str(Path(workspace["path"]) / "work")}
        temp0, temp_mtime = _temp_entries(), os.stat(tmp).st_mtime_ns
    usage0, self0, t0 = _cpu(children=True), _cpu(children=False), time.monotonic()
    reason = hit = None
    reaction, leftover, code, group, stamp, child = None, False, 127, "empty", _stamp(proj), None
    lost = guard.problem() if guard else None                       # once more, just before anything is started
    if lost:
        reason, code = f"volume lost: {lost}", 125
    else:
        try:
            child = subprocess.Popen(command, start_new_session=True, env=env)
        except OSError as e:
            out(f"error: cannot start {command[0]}: {e}")
    if child is not None:
        try:
            with stop_signals():
                try:                                               # bookkeeping never leaves the child unwatched
                    cstart = pi.process_start(child.pid)
                    _update(led, op_id, job={**executor, "pid": child.pid if cstart else None, "process_start": cstart})
                except (Exception, SystemExit) as e:  # noqa: BLE001
                    out(f"  note: the job's identity was not recorded ({e})")
                while True:
                    left = None if wall_left is None else wall_left - (time.monotonic() - t0)
                    if left is not None and left <= 0:
                        reason, code = "wall time", 124
                        break
                    step = POLL_S if monitor or (guard and guard.external) else 1.0 if proj else left
                    try:
                        code = child.wait(timeout=step if left is None or step is None else min(step, left))
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    if proj and _stamp(proj) != stamp:             # another session changed the project record
                        stamp = _stamp(proj)
                        try:
                            current = proj.load()
                        except (SystemExit, OSError):
                            reason, code = "monitoring unavailable: the project record cannot be read", 125
                            break
                        if "moratorium" in current:
                            reason, code = "suspended", 125
                            break
                        if monitor:
                            monitor.limits = {k: v * GIB for k, v in current["storage"]["limits"].items()}
                            monitor.margin = monitor.limits.get("safety_margin_gib", 0)
                        if declared:
                            declared.follow(current, f"{led.task}/{op_id}")
                    lost = guard.problem() if guard else None
                    if lost:
                        reason, code = f"volume lost: {lost}", 125
                        break
                    if monitor:
                        try:
                            hit = monitor.tick()
                        except ops.Unmeasurable as e:
                            lost = e if isinstance(e, ops.VolumeUnavailable) else guard.problem() if guard else None
                            reason, code = f"volume lost: {lost}" if lost else f"monitoring unavailable: {e}", 125
                            break
                        if hit:
                            reason, code = hit[0], 125
                            break
        except (KeyboardInterrupt, Interrupted):
            reason, code = "interrupted", 130
        except BaseException:
            reason, code = "executor error", 130
            raise
        finally:
            elapsed = time.monotonic() - t0
            if child.returncode is None:
                reason = reason or "executor error"
            if reason:
                t1 = time.monotonic()
                group = stop_group(child, STORAGE_GRACE_S if code == 125 else WALL_GRACE_S)
                reaction = time.monotonic() - t1
                elapsed = time.monotonic() - t0
            else:
                left_ = group_members(child.pid)
                leftover, group = bool(left_), "unknown" if left_ is None else "alive" if left_ else "empty"
                if leftover and monitor:                           # unmonitored writers of our own group do not outlive it
                    group = stop_group(child, STORAGE_GRACE_S)
    else:
        elapsed = time.monotonic() - t0
    cpu = _cpu(children=True)
    actual, labels = {"wall_hours": elapsed / 3600}, {"wall_hours": "VERIFIED"}
    actual["cpu_hours"] = None if cpu is None or usage0 is None else max(0.0, cpu[0] - usage0[0]) / 3600
    if actual["cpu_hours"] is not None:                # reaped children, and this executor's own few process listings
        labels["cpu_hours"] = "OBSERVED"
    exit_code = child.returncode if child is not None else None    # the command's own; the verdict is kept apart from it
    with contextlib.ExitStack() as held:
        if declared:                                                # a shared location is observed in the order of the project lock
            held.enter_context(both_locked(led, proj))
            with contextlib.suppress(SystemExit, OSError):
                declared.follow(proj.load(), f"{led.task}/{op_id}")
            declared.now = {}
        if "storage" in op:
            lost = _finish_storage(op["storage"], paths, monitor, whole, free, hit, reaction, self0, ops, guard, lost)
            s = op["storage"]
            start = s.get("baseline") if not declared or s.get("baseline") is None else 0       # (a Declared measures growth)
            actual["storage_gib"] = None if s.get("end") is None or start is None else max(0, s["end"] - start) / GIB
            if actual["storage_gib"] is not None:
                labels["storage_gib"] = "OBSERVED"
        for dim in (set(data["limits"]) | set(data["hard"]) | set(estimate)) - set(actual):
            actual[dim] = 0.0 if dim in none else None                 # unmeasured stays unknown, unless declared none
            if dim in none:
                labels[dim] = "INFERRED"
        if not declared:
            held.enter_context(both_locked(led, proj))
        if declared:
            _shared_end(op["storage"], declared, lost)
        data, pdata, unread, retained = led.load(), None, None, None
        if proj:                                                    # the accounting first, so that it is what the result is judged by
            try:
                pdata = proj.load()
            except (SystemExit, OSError) as e:
                unread = e
                retained = f"the project record cannot be read: {e}"
        if pdata:
            for x in op["storage"]["shared"] if declared else ():   # its mirror still says it runs
                s = next((s for s in shared_of(pdata) if s["path"] == x["path"]), None)
                if s:
                    x["overlaps"] = overlapped(pdata, s, f"{led.task}/{op_id}", x["overlaps"])
                    x["charge_added"] += observe(pdata, s, x["end"], f"{led.task}/{op_id}")
            mirror = find_op(pdata, f"{led.task}/{op_id}")
            mirror.update(status="stopped", **({"storage": dict(op["storage"])} if "storage" in op else {}))      # ended, so that what is measured now counts it
            retained = retained_now(proj, pdata, measure) if monitor and not lost else None
        judged, why = _judge(data, op, op_id, actual, monitor, hit, reason, group, lost, retained)
        if judged in ("violated", "unknown") and not reason:
            code = 125
        status = "stopped" if reason else "completed" if code == 0 else "failed"
        fields = {"status": status, "ended": now(), "actual": actual, "labels": labels, "resource_verdict": judged,
                  "process_group": group, **({"exit_code": exit_code} if exit_code is not None else {}),
                  **({"stop_reason": reason or "; ".join(why)} if reason or why else {}),
                  **({"leftover_processes": True} if leftover else {}),
                  **({"volume_lost": str(lost)} if lost else {}),
                  **({"storage": op["storage"]} if "storage" in op else {})}
        find_op(data, op_id).update(fields)
        led.save(data)
        if unread:
            raise unread
        if proj:
            mirror.update({k: v for k, v in fields.items() if k not in ("actual", "labels", "storage")}, actual={})
            if "storage" in op:
                mirror["storage"] = {**op["storage"], **({"counted": True} if mirror["storage"].get("counted") else {})}
            if workspace:
                w = next(x for x in pdata["workspaces"] if x["id"] == workspace["id"])
                w.update(state="interrupted" if reason or code == 125 or group != "empty" else "completed",
                         unattributed_temp_entries=len(_temp_entries() - temp0))
                try:
                    used = os.stat(Path(w["path"]) / "tmp").st_mtime_ns != temp_mtime
                    w.update(temp_entries_seen=len(os.listdir(Path(w["path"]) / "tmp")),
                             isolation="demonstrated" if used else "not demonstrated: the command never used it")
                except OSError as e:
                    w["isolation"] = f"unknown: its temporary directory cannot be read ({e.strerror})"
            proj.save(pdata)
    out(f"{op_id}: {status} (command exit {exit_code}, resource verdict {judged}) in {elapsed:.1f} s"
        + (f", stopped: {reason}" if reason else ""))
    for text in why:
        out(f"  {text}")
    if group != "empty":
        out(f"  note: this operation's process group is {group}: it is not established that all its processes ended, so it keeps "
            f"its reservation until it is settled (budget.py settle --op {op_id})")
    if lost:
        out(f"  note: {lost}. What the command left there is neither measured nor known to be preserved; nothing was retried, moved or "
            f"recreated. It keeps its reservation until it is settled (budget.py settle --op {op_id})")
    if hit:
        s = op["storage"]
        projected = declared and hit[0] == "retained"               # private storage, plus what would be charged if it were observed then
        out(f"  {'projected' if projected else 'measured'} {hit[1]} bytes, declared limit {hit[2]}, stop threshold {hit[3]}, overshoot {s.get('overshoot')}, "
            f"stopped in {reaction:.2f} s; partial output is kept")
    if leftover:
        out("  note: processes of this operation's group outlived its command" + (" and were stopped" if monitor else ""))
    if workspace and remove_scratch and (reason or code == 125 or group != "empty"):
        out(f"  scratch {workspace['id']}: kept, the operation did not end within its limits, or is not established to have ended")
    elif workspace and remove_scratch:
        removed, text = cleanup(proj, workspace["id"], cleanup_approval)
        out(f"  scratch {workspace['id']}: {text}")
        if not removed and code == 0:
            return 1                                               # a cleanup that did not happen is not a success
    return code


def _stamp(proj: Project | None):
    """Identity of the project record as it is now, to notice another session's change."""
    try:
        st = os.stat(proj.path) if proj else None
        return None if st is None else (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return "missing"


def _judge(data: dict, op: dict, op_id: str, actual: dict, monitor, hit, reason, group: str, lost=None, retained=None) -> tuple[str, list[str]]:
    """The resource verdict from the final measurements: what was observed to pass a limit, or could not be established.
    A command's own success is not compliance. Allocation that came and went between two looks is in neither. `retained`: what the project's
    accounting says at the end (retained_now); what the monitor projected for it meanwhile is not a verdict."""
    task = {k: data[k].get("storage_gib") for k in ("limits", "hard") if "storage_gib" in data[k]}
    if monitor is None and not task and not lost:
        return "unconstrained", []
    s, why, unknown = op.get("storage", {}), [], [f"{lost}: compliance is not established"] if lost else []

    def passed(name: str, value, limit) -> None:
        if "limit" not in s:                                       # the first limit passed; every one is in the reasons
            s["limit"], s["overshoot"] = int(limit), int(value - limit)
        why.append(f"{name}: observed {value / GIB:.4g} GiB against a limit of {limit / GIB:.4g}; whatever came and went between "
                   "observations is not in it")

    if monitor is not None:
        if s.get("end") is None:
            unknown.append("the final measurement is unavailable: compliance is not established")
        if group != "empty":
            unknown.append(f"the process group is {group}: something may still be writing")
        end = s.get("end") if "shared" not in s or s.get("combined_growth") is None else s["combined_growth"]
        most = max([monitor.peak] + ([end] if end is not None else [])) - monitor.baseline
        own = max([monitor.private] + ([s["end"] - s["baseline"]] if s.get("end") is not None else []))      # of its private paths
        for key, start, grown in (("operation_growth_gib", 0, most), ("retained_gib", monitor.retained, own), ("scratch_gib", monitor.scratch, own)):
            if key in monitor.limits and start is not None and grown > 0 and start + grown > monitor.limits[key]:
                passed(key[:-4], start + grown, monitor.limits[key])
        if isinstance(retained, str):
            unknown.append(f"{retained}: compliance is not established")
        elif retained and retained[0] > retained[2]:
            s.setdefault("limit", int(retained[2]))
            s.setdefault("overshoot", int(retained[0] - retained[2]))
            why.append(f"retained: {retained[0] / GIB:.4g} GiB by the project's accounting, {retained[1] / GIB:.4g} of it the budget charge for shared locations, against a limit of {retained[2] / GIB:.4g}")
        if "min_free_gib" in monitor.limits:
            for v in s.get("volumes", []):
                if v["free_end"] is None:
                    unknown.append("a volume's final free space is unavailable: compliance is not established")
                elif v["free_min"] < monitor.limits["min_free_gib"]:
                    why.append(f"headroom: {v['free_min'] / GIB:.4g} GiB was observed free, below the minimum "
                               f"{monitor.limits['min_free_gib'] / GIB:.4g} (other writers share the volume)")
    for kind, limit in task.items():
        if "storage_gib" not in actual or actual["storage_gib"] is None:
            unknown.append("the task's storage use is unknown: compliance is not established")
            continue
        used = sum(o["actual"].get("storage_gib") or 0 for o in data["operations"] if o["status"] in FINISHED and o["id"] != op_id)
        if used + actual["storage_gib"] > limit:
            why.append(f"task storage: {used + actual['storage_gib']:.4g} GiB against its {'hard limit' if kind == 'hard' else 'budget'} {limit:g}")
    return "violated" if why else "unknown" if unknown else "within", why + unknown


def _finish_storage(s: dict, paths, monitor, measure, free, hit, reaction, self0, ops, guard=None, lost=None):
    """The final measurements, sizes and then free space, or unknown where a volume is not verified before the first and after the
    last of them: what was read in between may be another's. Returns that problem."""
    m, last = None, {}
    lost = lost or (guard.problem() if guard else None)
    if not lost:
        with contextlib.suppress(ops.Unmeasurable):
            m = measure(paths)
        for p in monitor.volumes if monitor else ():
            with contextlib.suppress(ops.Unmeasurable):
                last[p] = free(p)
        lost = guard.problem() if guard else None
        if lost:
            m, last = None, {}
    end, s["logical_end"] = (m["allocated"], m["logical"]) if m else (None, None)
    s["end"] = end
    if monitor is None:
        return lost
    s["observed_peak"] = None if end is None else max(monitor.peak, end)
    s["observed_growth"] = None if end is None else monitor.growth + max(0, end - monitor.current)
    s["volumes"] = []
    for p, (first, low) in monitor.volumes.items():
        s["volumes"].append({"path": str(p), "free_start": first, "free_min": min(low, last.get(p, low)), "free_end": last.get(p)})
    used = _cpu(children=False)
    s["monitor"] = {"cpu_s": None if used is None or self0 is None else round(used[0] - self0[0], 4),
                    "block_in": None if used is None or self0 is None else max(0, used[1] - self0[1]),
                    "block_out": None if used is None or self0 is None else max(0, used[2] - self0[2]),
                    "free_checks": monitor.checks, "scans": monitor.scans, "entries": monitor.entries,
                    "scan_s": round(monitor.scan_s, 4), "free_interval_s": POLL_S, "scan_interval_s": round(monitor.interval, 3)}
    if hit:
        s["limit"], s["stop_threshold"], s["reaction_s"] = hit[2], hit[3], round(reaction or 0, 3)
        if hit[0] == "headroom":
            lows = [v["free_min"] for v in s["volumes"]]
            s["overshoot"] = max(0, hit[2] - min(lows))
        else:
            s["overshoot"] = None if end is None else int(max(0, hit[1] + monitor.uses(m)[hit[0] + "_gib"] - monitor.used[hit[0] + "_gib"] - hit[2]))
    return lost


def _shared_end(s: dict, declared: Declared, lost) -> None:
    """Replaces the growths an operation was judged by with what may be recorded as sizes: its private paths, and each shared location apart.
    Nothing read before a lost volume is kept."""
    read, growth, most = {} if lost else declared.now, s["end"], s.pop("observed_peak", s["end"])
    s.pop("observed_growth", None)                                  # a sum of increases of a growth has no meaning of its own
    s.update(end=read.get("") if growth is not None else None, combined_growth=None if growth is None else max(0, growth),
             combined_peak=None if most is None else max(0, most))
    for x in s["shared"]:
        x["end"] = read.get(x["path"])
        x["increase"] = None if x["end"] is None or x["baseline"] is None else max(0, declared.peak[x["path"]] - x["baseline"])


def _temp_entries() -> set[str]:
    try:
        return set(os.listdir(tempfile.gettempdir()))
    except OSError:
        return set()


def _cpu(children: bool):
    """(CPU seconds, input blocks, output blocks), or None where they cannot be read."""
    try:
        import resource
    except ImportError:
        return None
    u = resource.getrusage(resource.RUSAGE_CHILDREN if children else resource.RUSAGE_SELF)
    return u.ru_utime + u.ru_stime, u.ru_inblock, u.ru_oublock


def _update(led: Ledger, op_id: str, **fields) -> None:
    with led.locked():
        data = led.load()
        find_op(data, op_id).update({k: v for k, v in fields.items() if v is not None})
        led.save(data)


def settle(led: Ledger, op_id: str, reference: dict | None = None) -> str:
    """Releases the reservation of an operation whose executor ended badly, or ended with its process group alive or unknown.
    Only when its processes are provably gone, and the volumes it began on verified again where one was lost or it never ended; what
    is unknown only with the owner's words, a live process never. An ended operation keeps its result, verdict and termination
    evidence; what an interrupted one consumed stays unknown. Nothing is signalled here."""
    pi, proj = module("process_identity"), project_of(led)
    with both_locked(led, proj):
        data = led.load()
        op = find_op(data, op_id)
        if op is None or not holding(op):
            raise SystemExit(f"error: {op_id} is not an operation of this task that holds a reservation")
        ended = op["status"] != "running"
        found = []
        gone = ended and op.get("process_group") == "empty"         # established at its end; only its volume is open
        for who in () if gone else ("job",) if ended else ("executor", "job"):     # an ended operation's executor has done its part
            h = op.get(who)
            state, why = pi.liveness(h.get("pid"), h.get("process_start"), h.get("host"), h.get("boot")) if h else \
                ("unknown", "not recorded")
            if who == "job" and state == "dead" and "rebooted" not in why and "reused" not in why:
                members = group_members(h["pid"])                  # (a PID is not reused while a group with its number exists)
                if members is None:
                    state, why = "unknown", "its process group is not established to be empty"
                elif members:
                    state, why = "live", f"its process group still has {len(members)} processes"
            if state == "live" or (state != "dead" and (reference is None or reference["source"] != "owner-session")):
                raise SystemExit(f"refused: the {who} is {state} ({why}); the reservation stays counted"
                                 + ("" if state == "live" else " (the owner may settle it: --owner-quote with --by)"))
            found.append(f"{who}: {state} ({why})")
        began = op.get("guarded")                                   # as they were when it began: what is registered there now is not evidence
        if "volume_lost" in op or (began and not ended):
            lost = Guard(proj, [(Path(x["path"]), x if "ino" in x else None, x["volume"]) for x in began]).problem() if proj and began else \
                "the volumes it began on were not recorded with it"
            if lost and (reference is None or reference["source"] != "owner-session"):
                raise SystemExit(f"refused: {lost}; the reservation stays counted (the owner may settle it: --owner-quote with --by)")
            found.append(f"volume: {lost}, settled by the owner" if lost else "volume: verified again")
        if reference is not None:
            add_reference(data, reference)
        settled = {"at": now(), "basis": "; ".join(found), **({"authorization": reference} if reference else {})}
        if ended:
            op["settled"] = settled
        else:
            dims = set(op.get("estimate", {})) - {"basis"} | set(data["limits"]) | set(data["hard"]) | {"wall_hours", "cpu_hours"}
            op.update(status="stopped", ended=now(), stop_reason="interrupted", actual={d: None for d in dims}, settled=settled)
        led.save(data)
        if proj:
            pdata = proj.load()
            mirror = find_op(pdata, f"{led.task}/{op_id}")
            if mirror:
                for s in shared_of(pdata):                          # at work until now: what became of it there is not measured afterwards
                    if f"{led.task}/{op_id}" in at_work(pdata, s["path"]):
                        observe(pdata, s, None, mirror["id"])
                mirror.update(settled=settled, **({} if ended else {"status": "stopped", "ended": now(), "stop_reason": "interrupted"}))
                for w in pdata.get("workspaces", []):
                    if w["id"] == mirror.get("workspace") and w["state"] == "active":
                        w["state"] = "interrupted"
                pdata["storage"].pop("observed", None)
                proj.save(pdata)
    return f"settled: {op_id} (" + ("its recorded result is kept; what its processes did after it is unknown)" if ended else
                                    "what it consumed is unknown)")


def note_change(op: dict, dim: str, after, label, basis: str, reason: str) -> None:
    """Keeps what a value was, how it was known and why it changed (or was not changed)."""
    entry = {"dim": dim, "before": op["actual"].get(dim), "after": after, "reason": reason, "at": now()}
    for key, value in (("before_label", op.get("labels", {}).get(dim)), ("after_label", label),
                       ("before_basis", op.get("bases", {}).get(dim) or op.get("basis")), ("after_basis", basis)):
        if value:
            entry[key] = value
    op.setdefault("corrections", []).append(entry)


def set_value(op: dict, dim: str, value, label: str | None, basis: str) -> None:
    op["actual"][dim] = value
    op.setdefault("labels", {}).pop(dim, None)
    if value is not None and label:
        op["labels"][dim] = label
    op.setdefault("bases", {})[dim] = basis


def record(led: Ledger, op_id: str, what: str, values: dict, label: str, basis: str, correct: str | None = None) -> list[str]:
    """Records actuals measured or reported elsewhere. A measured value is never changed. The same value again changes
    nothing, neither its label nor its basis. Anything else that is already known changes only with a reason, and the value,
    label and basis it had are kept. Returns notes."""
    proj, notes = project_of(led), []
    with led.locked():
        data = led.load()
        op = find_op(data, op_id)
        if op is None:
            op = {"id": op_id, "what": what, "status": "completed", "actual": {}}
            data["operations"].append(op)
        if op["status"] == "running":
            raise SystemExit(f"error: {op_id} is running; settle it or wait")
        for dim, value in values.items():
            before, held = op["actual"].get(dim), op.get("labels", {}).get(dim)
            if before is None:
                if dim in op["actual"] and value is not None:
                    note_change(op, dim, value, label, basis, correct or "unknown until now")
                set_value(op, dim, value, label, basis)
            elif before == value and (label == held or not correct):
                notes.append(f"{dim} of {op_id} is already {value:g} ({held or 'no label'}): its label and basis are kept")
            elif held == "VERIFIED":
                raise SystemExit(f"error: {dim} of {op_id} was measured; a measured value is not overwritten")
            elif not correct:
                raise SystemExit(f"error: {dim} of {op_id} is already {before:g}; changing it needs --correct REASON")
            else:
                note_change(op, dim, value, label, basis, correct)
                set_value(op, dim, value, label, basis)
        if op["status"] == "planned":
            op["status"] = "completed"
        if proj:
            data["project"] = proj.load()["project"]
        led.save(data)
    return notes


def ingest(led: Ledger, manifest_path: Path) -> str:
    """A research-provenance run manifest, once: the operation's ID is the run ID, so ingesting again updates it.
    Values measured here (by run) are kept; the manifest only fills what is missing or unknown."""
    manifest = module("operational_records").strict_json(manifest_path.read_text(encoding="utf-8"))
    problems = checker().check_json(manifest, manifest_path.name)
    if problems or manifest.get("kind") != "run":
        raise SystemExit("error: not a valid run manifest: " + "; ".join(problems or ["another kind"]))
    status = {"planned": "planned", "running": "running", "completed": "completed", "failed": "failed",
              "aborted": "stopped"}[manifest["status"]]
    with led.locked():
        data = led.load()
        op = find_op(data, manifest["id"])
        if op is None:
            op = {"id": manifest["id"], "what": manifest["question"][:200], "status": status, "actual": {},
                  "run": manifest["id"]}
            data["operations"].append(op)
        if op["status"] == "running" and op.get("executor"):
            raise SystemExit(f"error: {manifest['id']} is running here; ingest it when it has ended")
        op["status"] = status if op["status"] not in FINISHED else op["status"]
        op["run"] = manifest["id"]
        if "estimate" in manifest and "estimate" not in op:
            op["estimate"] = manifest["estimate"]
        for dim, value in manifest["cost"].items():
            if dim in DIMS and op["actual"].get(dim) is None:
                set_value(op, dim, value, "REPORTED", f"run manifest {manifest['id']}")
            elif dim in DIMS and value is not None and value != op["actual"][dim] and not any(
                    c["dim"] == dim and c.get("after_basis") == f"run manifest {manifest['id']}: {value:g}"
                    for c in op.get("corrections", [])):
                note_change(op, dim, op["actual"][dim], op.get("labels", {}).get(dim), f"run manifest {manifest['id']}: {value:g}",
                            "conflicting value not adopted; the earlier one is kept")
        for key in ("started", "ended"):
            if manifest.get(key) and key not in op:
                op[key] = manifest[key]
        led.save(data)
    return manifest["id"]


def ci(led: Ledger, run_id: str, repo: str | None = None, *, gh=None) -> tuple[float | None, str]:
    """Estimates a GitHub Actions run's spending from its jobs' durations (each rounded up to the minute), over every
    attempt, and runner labels, priced from the budget file's dated price list. Unknown when anything is missing."""
    gh = gh or _gh
    budget = led.budget()
    repo = repo or _repo_name(led.root)
    if repo is None:
        raise SystemExit("error: give --repo OWNER/NAME")
    info, jobs = gh(f"repos/{repo}"), gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100&filter=all")
    attempts = (gh(f"repos/{repo}/actions/runs/{run_id}") or {}).get("run_attempt")
    value, basis = None, ""
    seen = {j.get("run_attempt") for j in (jobs or {}).get("jobs", [])}
    if info is None or jobs is None or type(attempts) is not int:
        basis = "GitHub could not be read: unknown"
    elif jobs.get("total_count", 0) > len(jobs.get("jobs", [])):
        basis = "more than 100 jobs: unknown"
    elif seen != set(range(1, attempts + 1)):
        basis = f"jobs of attempts {sorted(x for x in seen if x)} were listed, of {attempts}: the others are unknown, not free"
    else:
        minutes, unknown = {}, []
        for job in jobs.get("jobs", []):
            labels = job.get("labels") or []
            if job.get("status") != "completed" or not job.get("started_at") or not job.get("completed_at"):
                unknown.append(f"{job.get('name')} not finished")
                continue
            secs = (_ts(job["completed_at"]) - _ts(job["started_at"])).total_seconds()
            if "self-hosted" in labels:
                minutes["self-hosted"] = minutes.get("self-hosted", 0) + math.ceil(max(secs, 0) / 60)
                continue
            kind = next((m.group(1) for m in map(STANDARD_RUNNER.match, labels) if m), None)
            if kind is None:
                unknown.append(f"{job.get('name')} on {labels or 'unlabelled'} (not a standard runner)")
                continue
            os_ = {"ubuntu": "linux", "windows": "windows", "macos": "macos"}[kind]
            minutes[os_] = minutes.get(os_, 0) + (math.ceil(secs / 60) if secs > 0 else 0)
        prices = (budget or {}).get("prices")
        public = info.get("visibility") == "public" or info.get("private") is False
        spent = {k: v for k, v in minutes.items() if k != "self-hosted"}
        basis = "billed minutes " + (", ".join(f"{k} {v}" for k, v in sorted(minutes.items())) or "none")
        if unknown:
            basis += "; unknown: " + "; ".join(unknown)
        elif prices is None:
            basis += "; no dated price list in the budget file: unknown"
        elif public and prices["public_repositories_free"]:
            value, basis = 0.0, basis + f"; public repository, standard runners free (price list of {prices['as_of']})"
        elif all(k in prices["ci_usd_per_minute"] for k in spent):
            value = round(sum(prices["ci_usd_per_minute"][k] * v for k, v in spent.items()), 4)
            basis += f"; priced from the list of {prices['as_of']} ({prices['source']})"
        else:
            basis += "; a runner type has no price in the budget file: unknown"
        if "self-hosted" in minutes:
            basis += "; self-hosted minutes are not billed by GitHub (the machine's own cost is not counted)"
    op_id = f"ci-{run_id}"
    with led.locked():
        data = led.load()
        op = find_op(data, op_id) or {"id": op_id, "what": f"GitHub Actions run {run_id} ({repo})",
                                      "status": "completed", "actual": {}}
        if op not in data["operations"]:
            data["operations"].append(op)
        before = op["actual"].get("ci_usd")
        if before is not None and (value is None or value < before):
            note_change(op, "ci_usd", before, "INFERRED", basis, f"a later reading gave {'unknown' if value is None else f'{value:g}'}: "
                        "attempts are only ever added, so the earlier value is kept")
            value, basis = before, f"kept from an earlier reading ({op.get('bases', {}).get('ci_usd', op.get('basis', ''))}); " + basis
        elif before != value or "ci_usd" not in op["actual"]:
            if "ci_usd" in op["actual"]:
                note_change(op, "ci_usd", value, "INFERRED", basis, "a later reading counted more")
            set_value(op, "ci_usd", value, "INFERRED", basis)
        led.save(data)
    return value, basis


def _ts(text: str) -> datetime.datetime:
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def _gh(path: str):
    try:
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _repo_name(root: Path) -> str | None:
    url = git(root, "remote", "get-url", "origin")
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url or "")
    return m.group(1) if m else None


# --- status -------------------------------------------------------------------------------------------------------

def shared_lines(proj: Project, pdata: dict) -> list[str]:
    """The four quantities of each shared location, each under its own name. What is shown as measured is the last observation."""
    lines, some = [], shared_of(pdata)
    for s in some:
        lost, last = Guard(proj, [(Path(s["path"]), s, s["volume"])]).problem(), s["last"]
        size = f"UNKNOWN ({lost})" if lost else f"UNKNOWN since {last['at']}" if last["allocated"] is None else \
            f"{last['allocated'] / GIB:.4g} GiB allocated at {last['at']}, in no total"
        lines.append(f"  shared {s['path']}{' [' + s['role'] + ']' if 'role' in s else ''}: measured {size}; since {s['registered']}"
                     + (f", re-based by the owner {s['rebased'][-1]['at']}" if "rebased" in s else "") + ": observed growth between operations "
                     f"{s['unattributed'] / GIB:.4g} GiB, unattributed, charged to nobody; shrinkage {s['shrunk'] / GIB:.4g} GiB, refunds nothing; "
                     f"budget charge {s['charged'] / GIB:.4g} GiB" + (f", and unknown for {', '.join(s['unknown'])}" if s["unknown"] else "")
                     + "; causal contribution unknown")
    return lines + ["  a budget charge is a number to apply limits with: not a measurement, not a lower or upper bound, not what this project caused. "
                    "Another project may be charged for the same growth: charges of different projects are never added"] * bool(some)


def project_lines(proj: Project, measure=None) -> tuple[str, list[str]]:
    ops = module("artifact_ops")
    with proj.locked():
        pdata = proj.load()
        try:
            occ = occupancy(proj, pdata, measure or ops.measure)
            proj.save(pdata)
            text = f"retained {occ['retained'] / GIB:.4g} GiB, scratch {occ['scratch'] / GIB:.4g} GiB allocated, an upper bound " \
                   f"on what deletion frees ({occupancy_basis(occ)})" + \
                   ("; private only, and a file with several hard links may be in a shared figure too" if shared_of(pdata) else "")
        except ops.Unmeasurable as e:
            occ, text = None, f"occupancy UNKNOWN ({e})"
    verdict, why = project_verdict(pdata, occ, scratch=True)
    peak = max((o["storage"]["observed_peak"] for o in pdata["operations"]
                if o.get("storage", {}).get("observed_peak") is not None), default=None)
    grown = [o["storage"].get("observed_growth") for o in pdata["operations"] if "storage" in o and o["status"] in FINISHED
             and not o["storage"].get("shared")]
    lines = [f"project {pdata['project']}: {verdict}; {text}; reserved {reserved_bytes(pdata) / GIB:.4g} GiB",
             f"  observed over operations: highest single-operation peak "
             f"{'none' if peak is None else format(peak / GIB, '.4g') + ' GiB'}, growth at least "
             f"{sum(g for g in grown if g is not None) / GIB:.4g} GiB"
             + (f" plus {sum(g is None for g in grown)} unknown" if any(g is None for g in grown) else "")
             + "; polled, so not exact" + ("; without the operations that declared a shared location" if shared_of(pdata) else "")]
    lines += [f"  reason: {w}" for w in why] + shared_lines(proj, pdata)
    scope = None
    for w in pdata.get("workspaces", []):
        if w["state"] == "removed":
            continue
        scope = dependency_scope(proj, pdata) if scope is None else scope
        blockers = cleanup_blockers(proj, pdata, w, scope)
        lines.append(f"  workspace {w['id']} [{w['state']}, {w['retention']}] {w['purpose'][:60]}: " +
                     ("eligible for cleanup review (eligibility is not authorization)" if not blockers else
                      "not eligible: " + "; ".join(blockers)) + (f"; {w['outcome']}" if w.get("outcome") else ""))
    return verdict, lines


def status(led: Ledger, handoff: bool = False) -> tuple[str, list[str]]:
    pi = module("process_identity")
    budget, proj = led.budget(), project_of(led)
    data = led.load()
    verdict, rows, reasons = evaluate(data, budget)
    lines, plines = [], []
    if proj:
        pverdict, plines = project_lines(proj)
        verdict = max(verdict, pverdict, key=RANK.get)
    local = pi.here()
    jobs = []
    for o in data["operations"]:
        if unresolved(o):
            jobs.append(f"unresolved {o['id']} ({o['what']}): {o['status']}, but its process group was {o['process_group']}"
                        f"{' and ' + o['volume_lost'] if 'volume_lost' in o else ''}; it keeps "
                        f"its reservation until budget.py settle --op {o['id']}")
        if o["status"] in ("running", "planned"):
            live = {}
            for who in ("job", "executor"):
                h = o.get(who)
                live[who] = pi.liveness(h.get("pid"), h.get("process_start"), h.get("host"), h.get("boot"), local) if h \
                    else ("unknown", "not recorded")
            alarm = "; UNMONITORED: its executor is gone" if live["executor"][0] == "dead" and live["job"][0] != "dead" else ""
            jobs.append(f"job {o['id']} ({o['what']}): {o['status']} since {o.get('started', '?')}; "
                        f"{live['job'][0]}: {live['job'][1]}{alarm}")
    if handoff:
        for dim, r in rows.items():
            limit = r["limit"] if r["limit"] is not None else r["hard"]
            spent = f"{r['known']:g}" + (f" plus {r['unknown']} unknown" if r["unknown"] else "")
            remains = f"{limit - r['known']:g} at most" if limit is not None else "no limit declared"
            lines.append(f"- {dim}: spent {spent}; limit {limit if limit is not None else 'none'}; remains {remains}")
        lines += ["- " + x.strip() for x in plines + jobs]
        quoted = len(data["authorizations"]) + (len(proj.load()["authorizations"]) if proj else 0)
        if quoted:
            lines.append(f"- {quoted} recorded authorization reference(s): history, not authority; ask the owner again")
        lines.append(f"- verdict: {verdict} (budget.py status --task {led.task}); this grants no capacity and no deletion")
        return verdict, lines
    lines.append(f"task {led.task}: {verdict}" + ("" if budget else " (no budget file: per-operation thresholds unknown)"))
    for dim, r in rows.items():
        lines.append(f"  {dim:13} known {r['known']:<10.4g} unknown {r['unknown']:<3} planned {r['planned']:<8.4g} "
                     f"limit {r['limit'] if r['limit'] is not None else '-':<6} hard {r['hard'] if r['hard'] is not None else '-':<6} "
                     f"{r['verdict']}")
    for r in reasons:
        lines.append(f"  reason: {r}")
    for o in data["operations"]:
        for dim, rng in o.get("estimate", {}).items():
            if dim == "basis" or o["status"] not in FINISHED or dim not in o["actual"]:
                continue
            value = o["actual"][dim]
            where = "unknown" if value is None else ("below the low estimate" if value < rng["low"] else
                    "above the high estimate" if value > rng["high"] else "within the estimate")
            lines.append(f"  estimate vs actual {o['id']} {dim}: {rng['low']:g} to {rng['high']:g}, actual "
                         f"{'unknown' if value is None else format(value, 'g')} ({where})")
    return verdict, lines + ["  " + j for j in jobs] + plines


# --- project and workspace commands -------------------------------------------------------------------------------

def need_owner(what: str, reference: dict | None) -> dict:
    if reference is None or reference["source"] != "owner-session":
        raise SystemExit(f"needs-authorization: {what} relaxes a constraint and needs the owner's words in this session "
                         "(--owner-quote with --by)")
    return reference


def project_init(proj: Project, name: str) -> None:
    with proj.locked():
        if proj.exists():
            raise SystemExit("error: this checkout already has a project record; it is not reset")
        proj.save({**proj.empty(), "project": name, "storage": {"limits": {}, "roots": []}, "workspaces": []})


def project_limit(proj: Project, values: dict, reference: dict | None) -> list[str]:
    with proj.locked():
        pdata = proj.load()
        limits = pdata["storage"]["limits"]
        relaxed = [k for k, v in values.items() if k in limits and
                   (v < limits[k] if k in TIGHTER_WHEN_LARGER else v > limits[k])]
        notes = [add_reference(pdata, need_owner("changing " + ", ".join(relaxed), reference))] if relaxed else []
        limits.update(values)
        proj.save(pdata)
    return notes


def volume_for(proj: Project, real: str, before: dict | None, known: bool, marker: bool, reference: dict | None) -> dict:
    """The volume record of a directory being registered. A new local or identified location is free to add. Recording or
    changing the identity of one already registered, unless it is local, and writing a marker need the owner."""
    ops = module("artifact_ops")
    if before and ops.volume_state(real, proj.root, before, proj.volumes)[0] == "verified":
        return before
    if marker:
        need_owner("writing a marker file in this location", reference)
        check_reference(reference)
    try:
        rec = ops.volume_record(real, proj.root, proj.volumes, marker)
    except ops.VolumeUnavailable as e:
        raise SystemExit(f"refused: {e}") from None
    if rec["place"] == "external":
        rec["recorded"] = now()
        if known or rec["method"] == "marker":
            check_reference(need_owner("the identity of a location that is already registered, or a marker,", reference))
            rec["authorization"] = reference
    elif before:
        raise SystemExit(f"refused: {real} is now on the checkout's volume, and was registered on another one")
    return rec


def project_root(proj: Project, paths, marker: bool = False, reference: dict | None = None, storage_class: str | None = None) -> None:
    with proj.locked():
        pdata = proj.load()
        store = pdata["storage"]
        for p in paths:
            real = os.path.realpath(p)
            if not os.path.isdir(real):
                raise SystemExit(f"error: {p} is not a directory")
            not_shared(pdata, real)
            places = {x["path"]: x for x in store.get("locations", [])}
            rec = volume_for(proj, real, places.get(real, {}).get("volume"), real in store["roots"], marker, reference)
            places[real] = {**places.get(real, {}), "path": real, "volume": rec}
            set_class(places[real], storage_class, reference)
            store["locations"] = list(places.values())
            if real not in store["roots"]:
                store["roots"].append(real)
        store.pop("observed", None)
        proj.save(pdata)


def set_class(rec: dict, new: str | None, reference: dict | None) -> None:
    """The optional storage class: not a retention, and it authorizes nothing. No class is no statement. Towards more protection is
    free; a recorded one is lowered only with the owner's words."""
    old = rec.get("storage_class")
    if new and old and CLASSES.index(new) > CLASSES.index(old):
        check_reference(need_owner(f"lowering the storage class from {old} to {new}", reference))
    if new:
        rec["storage_class"] = new


def project_shared(proj: Project, path, reference: dict | None, marker: bool = False, role: str | None = None, storage_class: str | None = None,
                   rebase: str | None = None, charge: float | None = None, measure=None) -> str:
    """Registers one shared location with a baseline that is charged to nobody, or re-bases one, always with the owner's words. Nothing is
    searched for, and registering allows no change of what is there: a later charge, never a deletion."""
    ops, real = module("artifact_ops"), os.path.realpath(path)
    measure = measure or ops.measure
    check_reference(need_owner("a shared location, or what it was charged,", reference))
    if not os.path.isdir(real):
        raise SystemExit(f"error: {path} is not a directory")
    with proj.locked():
        pdata = proj.load()
        some = pdata["storage"].setdefault("shared", [])
        s = next((x for x in some if lies_in(real, x["path"]) and lies_in(x["path"], real)), None)
        if s and s["path"] != real:
            return f"{path} is another name of the shared location {s['path']}: one entry"
        if (rebase and s is None) or (charge is not None and not rebase):
            raise SystemExit("error: --rebase REASON is for a location that is already registered, and --charge goes with it")
        if s and not rebase:
            lost, text = Guard(proj, [(Path(real), s, s["volume"])]).problem(), f"shared {real}: already registered; its baseline and its charge are unchanged"
            if lost:
                raise SystemExit(f"refused: {lost}; only --rebase REASON records what is there now")
        else:
            if s is None and (lies_in(proj.root, real) or lies_in(real, Ledger.state(proj.root).parent)):
                raise SystemExit("refused: a shared location neither contains the checkout nor lies in its .agent-state")
            for p, _ in registered(proj, pdata):
                if lies_in(p, real):
                    raise SystemExit(f"refused: the private location {p} is in it: one path has one accounting")
            busy = [o["id"] for o in pdata["operations"] if holding(o)]
            if busy:
                raise SystemExit(f"refused: an operation may be at work ({', '.join(busy)}); its accounting would change under it")
            st, outer = os.lstat(real), [x for x in some if x is not s and lies_in(real, x["path"])]
            rec = {"path": real, "volume": volume_for(proj, real, s and s["volume"], True, marker, reference), "dev": st.st_dev, "ino": st.st_ino}
            guard = Guard(proj, [(Path(x["path"]), x, x["volume"]) for x in
                                 [rec, *(x for x in some if x is not s and any(lies_in(x["path"], y["path"]) for y in [rec, *outer]))]])
            try:
                guard.check()
                mount = (proj.volumes or ops.VOLUMES).mount                # (what stands on another mount was never part of the outer one)
                before = [read_shared(measure, proj.volumes, x["path"], inner(pdata, x["path"]) + ([real] if mount(real) != mount(x["path"]) else []))["allocated"] for x in outer]
                value = read_shared(measure, proj.volumes, real, inner(pdata, real))["allocated"]
                after = [read_shared(measure, proj.volumes, x["path"], [real, *inner(pdata, x["path"])])["allocated"] for x in outer]
                guard.check()
            except ops.Unmeasurable as e:
                raise SystemExit(f"refused: a baseline needs a complete measurement: {e}") from None
            reading = {"at": now(), "allocated": value}
            if s is None:
                for x, old, new in zip(outer, before, after):       # observed as it was until now, then without its new inner one
                    observe(pdata, x, old, begins=True)
                    x["last"]["allocated"] = new
                s = {**rec, "registered": now(), "authorization": reference, "baseline": value, "last": reading, "charged": 0, "unattributed": 0,
                     "shrunk": 0, "unknown": []}
                some.append(s)
            else:
                s.setdefault("rebased", []).append({"at": now(), "reason": rebase, "authorization": reference, **{k: s[k] for k in ("baseline", "charged", "unknown", "ino", "volume")}})
                s.update(rec, baseline=value, last=reading, unknown=[], charged=s["charged"] if charge is None else int(charge * GIB))
            pdata["storage"].pop("observed", None)
            text = f"shared {real}: baseline {value / GIB:.4g} GiB, charged to nobody; budget charge {s['charged'] / GIB:.4g} GiB; this allows no change or cleanup there"
        set_class(s, storage_class, reference)
        s.update({"role": role} if role else {})
        proj.save(pdata)
        return text


def project_observe(proj: Project, pdata: dict, measure) -> list[str]:
    """An observation of every shared location that can be measured now. The others stay as they were: why is returned."""
    missed = []
    for s in shared_of(pdata):
        guard = Guard(proj, [(Path(x["path"]), x, x["volume"]) for x in shared_of(pdata) if lies_in(x["path"], s["path"])])
        try:
            guard.check()
            value = read_shared(measure, proj.volumes, s["path"], inner(pdata, s["path"]))["allocated"]
            guard.check()
            observe(pdata, s, value, begins=True)
        except module("artifact_ops").Unmeasurable as e:
            missed.append(f"not observed, its last reading is kept: {e}")
    return missed


def project_switch(proj: Project, on: bool, reason: str = "", by: str = "", reference: dict | None = None) -> None:
    """Suspending is free; resuming needs the owner."""
    with proj.locked():
        pdata = proj.load()
        if on:
            pdata.setdefault("moratorium", {"reason": reason, "declared": now(), "by": by})
        else:
            add_reference(pdata, need_owner("resuming the project", reference))
            pdata.pop("moratorium", None)
        proj.save(pdata)


def project_registers(proj: Project, paths, reference: dict | None = None) -> None:
    """Declares the provenance registers that apply (none, explicitly, with an empty list). Adding one is free; leaving out a
    declared one needs the owner."""
    with proj.locked():
        pdata = proj.load()
        real = []
        for p in paths:
            q = os.path.realpath(p)
            if not os.path.isfile(q):
                raise SystemExit(f"error: {p} is not a file")
            real.append(q)
        dropped = [x for x in pdata["storage"].get("registers", []) if x not in real]
        if dropped:
            add_reference(pdata, need_owner("no longer considering a declared register", reference))
        pdata["storage"]["registers"] = real
        proj.save(pdata)


def workspace_add(proj: Project, led: Ledger, path: str, purpose: str, retention: str, depends=(), identity=None,
                  expected: float | None = None, state: str = "active", marker: bool = False, reference: dict | None = None,
                  storage_class: str | None = None) -> str:
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise SystemExit(f"error: {path} is not a directory")
    st = os.lstat(real)
    with proj.locked():
        pdata = proj.load()
        not_shared(pdata, real)
        for w in pdata.setdefault("workspaces", []):
            if w["path"] == real and w["state"] != "removed":
                w["volume"] = volume_for(proj, real, w.get("volume"), True, marker, reference)
                set_class(w, storage_class, reference)
                proj.save(pdata)
                return w["id"]
        rec = volume_for(proj, real, None, False, marker, reference)
        w = {"id": f"{utc().strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(4)}", "path": real, "purpose": purpose,
             "retention": retention, "state": state, "created": now(), "task": led.task, "dev": st.st_dev, "ino": st.st_ino,
             "run_owned": False, "volume": rec}
        w.update({k: v for k, v in (("depends_on", list(depends)), ("identity", identity), ("expected_gib", expected), ("storage_class", storage_class)) if v})
        pdata["workspaces"].append(w)
        pdata["storage"].pop("observed", None)
        proj.save(pdata)
        return w["id"]


def workspace_state(proj: Project, ident: str, state: str) -> None:
    """Classification only. `removed` and `cleanup-failed` are outcomes, set by cleanup, never by hand."""
    if state not in ("active", "completed", "interrupted", "retained", "eligible"):
        raise SystemExit(f"error: {state} is not set by hand")
    with proj.locked():
        pdata = proj.load()
        w = next((x for x in pdata.get("workspaces", []) if x["id"] == ident), None)
        if w is None or w["state"] in ("removed", "cleanup-failed"):
            raise SystemExit(f"error: {ident} is not a workspace whose state can be set")
        w["state"] = state
        proj.save(pdata)


# --- command line -------------------------------------------------------------------------------------------------

def reference_from(args, scope: str) -> dict | None:
    if not (getattr(args, "owner_quote", None) or getattr(args, "standing", None)):
        return None
    if not args.by:
        raise SystemExit("error: --by IDENTITY is required with an authorization")
    if args.owner_quote:
        return {"level": "R2", "scope": scope, "source": "owner-session", "by": args.by,
                "ref": f"owner session of {now()[:10]}", "quote": args.owner_quote, "granted": now(), "expires": "task-end"}
    return {"level": "R2", "scope": scope, "source": "standing", "by": args.by, "ref": args.standing, "granted": now(),
            "expires": "task-end"}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        for n in NOTES:
            print("NOTE:", n)
        print(f"budget self-test ({sys.platform}): " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="budget.py", description=__doc__.split("\n\n")[0], allow_abbrev=False)
    ap.add_argument("--task")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def owner(p):
        p.add_argument("--owner-quote", help="the owner's words in this session")
        p.add_argument("--by", help="the owner identity, for example github:<login>")
        return p
    d = owner(sub.add_parser("declare"))
    d.add_argument("--limit", action="append", default=[])
    d.add_argument("--hard", action="append", default=[])
    d.add_argument("--standing", help="path@commit#id: recorded, never counted here")
    c = sub.add_parser("check")
    c.add_argument("--estimate", action="append", default=[], required=True)
    c.add_argument("--basis", required=True)
    r = owner(sub.add_parser("run"))
    r.add_argument("--op")
    r.add_argument("--what")
    r.add_argument("--estimate", action="append", default=[])
    r.add_argument("--basis")
    r.add_argument("--write", "--watch", dest="write", action="append", default=[], help="a path the command writes to")
    r.add_argument("--scratch", action="store_true", help="a marked run-owned scratch directory, and its own TMPDIR")
    r.add_argument("--remove-scratch", action="store_true", help="remove it afterwards, if the owner's policy allows")
    r.add_argument("--cleanup-quote", help="the owner's words for removing this operation's scratch")
    r.add_argument("--max-wall-hours", type=float)
    r.add_argument("--none", action="append", default=[], choices=DIMS, help="this operation does not consume DIM")
    rec = sub.add_parser("record")
    rec.add_argument("--op", required=True)
    rec.add_argument("--what", required=True)
    rec.add_argument("--set", action="append", default=[], required=True)
    rec.add_argument("--label", required=True, choices=["OBSERVED", "REPORTED", "INFERRED"])
    rec.add_argument("--basis", required=True)
    rec.add_argument("--correct", metavar="REASON")
    owner(sub.add_parser("settle")).add_argument("--op", required=True)
    sub.add_parser("ingest").add_argument("manifest")
    g = sub.add_parser("ci")
    g.add_argument("--run", required=True)
    g.add_argument("--repo")
    s = sub.add_parser("status")
    s.add_argument("--handoff", action="store_true")
    s.add_argument("--all", action="store_true")
    pj = sub.add_parser("project").add_subparsers(dest="sub", required=True)
    pj.add_parser("init").add_argument("--name", required=True)
    owner(pj.add_parser("limit")).add_argument("values", nargs="+", help=", ".join(STORAGE_KEYS))
    x = owner(pj.add_parser("root"))
    x.add_argument("paths", nargs="+")
    x.add_argument("--marker", action="store_true", help="where the system gives no volume identifier, and the owner approves a marker file")
    x.add_argument("--storage-class", choices=CLASSES)
    x = owner(pj.add_parser("shared"))
    x.add_argument("path", help="an existing folder that others use too; always with the owner's words")
    x.add_argument("--marker", action="store_true", help="as for project root")
    x.add_argument("--role", choices=ROLES)
    x.add_argument("--storage-class", choices=CLASSES)
    x.add_argument("--rebase", metavar="REASON", help="a new baseline; the charge is kept, and unknown intervals are settled, in the owner's words")
    x.add_argument("--charge", type=float, metavar="GIB", help="with --rebase: the budget charge from now on")
    pj.add_parser("measure")
    x = pj.add_parser("suspend")
    x.add_argument("--reason", required=True)
    x.add_argument("--by", required=True)
    owner(pj.add_parser("resume"))
    x = owner(pj.add_parser("registers"))
    x.add_argument("paths", nargs="*")
    x.add_argument("--none", action="store_true", help="no provenance register applies to this project")
    ws = sub.add_parser("workspace").add_subparsers(dest="sub", required=True)
    x = owner(ws.add_parser("add"))
    x.add_argument("path")
    x.add_argument("--marker", action="store_true", help="as for project root")
    x.add_argument("--purpose", required=True)
    x.add_argument("--retention", required=True, choices=["original", "qualification", "reference", "diagnostic", "disposable"])
    x.add_argument("--depends-on", action="append", default=[])
    x.add_argument("--identity", help="what a later session verifies before reusing it (a commit, a digest)")
    x.add_argument("--expected-gib", type=float)
    x.add_argument("--state", default="active", choices=["active", "retained"])
    x.add_argument("--storage-class", choices=CLASSES)
    ws.add_parser("list")
    ws.add_parser("candidates")
    x = ws.add_parser("state")
    x.add_argument("id")
    x.add_argument("state")
    owner(ws.add_parser("cleanup")).add_argument("id")
    a = ap.parse_args(argv)
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel") or Path.cwd())
    task = a.task or git(root, "symbolic-ref", "--short", "-q", "HEAD")
    if not task:
        ap.error("no current branch: give --task")
    if task == "project":
        ap.error("'project' is reserved")
    try:
        led = Ledger(root, task)
        if a.cmd == "declare":
            limits, hard = parse(a.limit, False), parse(a.hard, False)
            for n in declare(led, limits, hard, reference_from(a, f"Budget for task {task}")):
                print("note:", n)
            print(f"declared for task {task}")
        elif a.cmd == "check":
            planned = parse(a.estimate, True)
            verdict, _, reasons = evaluate(led.load(), led.budget(), planned)
            proj = project_of(led)
            if proj:
                with proj.locked():
                    pdata = proj.load()
                    try:
                        occ = occupancy(proj, pdata, module("artifact_ops").measure)
                        proj.save(pdata)
                    except module("artifact_ops").Unmeasurable as e:
                        occ, reasons = None, [*reasons, str(e)]
                pverdict, why = project_verdict(pdata, occ, int(planned.get("storage_gib", {}).get("high", 0) * GIB), True)
                verdict, reasons = max(verdict, pverdict, key=RANK.get), reasons + why
            for x in reasons:
                print("reason:", x)
            print("verdict:", verdict)
            return EXIT[verdict]
        elif a.cmd == "run":
            if not command:
                ap.error("give the command after --")
            return run(led, command, op_id=a.op, what=a.what, estimate=parse(a.estimate, True), basis=a.basis,
                       write=a.write, max_wall_hours=a.max_wall_hours, none=a.none, scratch=a.scratch,
                       remove_scratch=a.remove_scratch, approval=reference_from(a, f"threshold of one operation of task {task}"),
                       cleanup_approval=reference_from(argparse.Namespace(owner_quote=a.cleanup_quote, by=a.by), "removal of this "
                                                       "operation's scratch"))
        elif a.cmd == "record":
            for n in record(led, a.op, a.what, parse(a.set, False), a.label, a.basis, a.correct):
                print("note:", n)
            print(f"recorded: {a.op}")
        elif a.cmd == "settle":
            print(settle(led, a.op, reference_from(a, f"settle {a.op}")))
        elif a.cmd == "ingest":
            print("ingested:", ingest(led, Path(a.manifest)))
        elif a.cmd == "ci":
            value, basis = ci(led, a.run, a.repo)
            print(f"ci_usd: {'unknown' if value is None else value} ({basis})")
        elif a.cmd == "status":
            if a.all:
                worst = "within"
                for p in sorted(led.path.parent.glob("*.json")) if led.path.parent.exists() else []:
                    if p.name == "project.json":
                        continue
                    v, lines = status(Ledger(root, json.loads(p.read_text()).get("task", "?")))
                    print("\n".join(lines))
                    worst = max(worst, v, key=RANK.get)
                return EXIT[worst]
            verdict, lines = status(led, a.handoff)
            print("\n".join(lines))
            return EXIT[verdict]
        else:
            return project_main(a, Project(root), led)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 3 if e.code.startswith("needs-authorization") else 1 if e.code.startswith("refused") else 2
        raise
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


def project_main(a, proj: Project, led: Ledger) -> int:
    if a.cmd == "project" and a.sub == "init":
        project_init(proj, a.name)
        print(f"project {a.name}: no limits declared yet")
        return 0
    if not proj.exists():
        raise SystemExit("error: no project record in this checkout (budget.py project init --name NAME)")
    if a.cmd == "project":
        ref = reference_from(a, f"project {a.sub}")
        if a.sub == "limit":
            values = parse(a.values, False, STORAGE_KEYS)
            if None in values.values():
                raise SystemExit("error: a limit cannot be unknown")
            for n in project_limit(proj, values, ref):
                print("note:", n)
        elif a.sub == "root":
            project_root(proj, a.paths, a.marker, ref, a.storage_class)
        elif a.sub == "shared":
            if a.charge is not None and not 0 <= a.charge < math.inf:
                raise SystemExit("error: --charge is an amount in GiB")
            print(project_shared(proj, a.path, ref, a.marker, a.role, a.storage_class, a.rebase, a.charge))
        elif a.sub == "suspend":
            project_switch(proj, True, a.reason, a.by)
        elif a.sub == "resume":
            project_switch(proj, False, reference=ref)
        elif a.sub == "registers":
            if bool(a.paths) == a.none:
                raise SystemExit("error: name the registers that apply, or --none")
            project_registers(proj, a.paths, ref)
        elif a.sub == "measure":
            with proj.locked():
                pdata = proj.load()
                pdata["storage"].pop("observed", None)
                missed = project_observe(proj, pdata, module("artifact_ops").measure)
                proj.save(pdata)
            print("\n".join(missed), end="\n" * bool(missed))
    elif a.sub == "add":
        print("workspace:", workspace_add(proj, led, a.path, a.purpose, a.retention, a.depends_on, a.identity,
                                          a.expected_gib, a.state, a.marker, reference_from(a, "workspace add"), a.storage_class))
    elif a.sub == "state":
        workspace_state(proj, a.id, a.state)
    elif a.sub == "cleanup":
        removed, text = cleanup(proj, a.id, reference_from(a, f"remove scratch {a.id}"))
        print(text)
        return 0 if removed else 1
    verdict, lines = project_lines(proj)
    if a.cmd == "workspace" and a.sub == "candidates":
        lines = [x for x in lines if ": eligible for cleanup review (eligibility is not authorization)" in x] or ["no workspace is eligible for cleanup review"]
    print("\n".join(lines))
    return EXIT[verdict]


# --- self-test ----------------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    """Explicit checks, not assert, so it also runs under python -O. Offline; temporary directories only, under 32 MiB.
    Real processes and the real command line where injection would prove nothing; injected measurements for a filesystem
    that fills or cannot be read."""
    import inspect
    failures: list[str] = []
    ops, pi, quiet, py = module("artifact_ops"), module("process_identity"), [], sys.executable

    def expect(label: str, condition: bool, detail="") -> None:
        if not condition:
            failures.append(f"{label}{': ' + str(detail)[:400] if detail != '' else ''}")

    def refused(label: str, fn, fragment: str) -> None:
        try:
            fn()
            failures.append(f"{label}: not refused")
        except SystemExit as e:
            expect(label, fragment in str(e.code), e.code)

    def est(dim: str, low: float, high: float) -> dict:
        return {dim: {"low": low, "high": high}}

    def quote(**covers) -> dict:
        return {"level": "R2", "scope": "test", "source": "owner-session", "by": "github:example-owner", "ref": "session",
                "quote": "yes", "granted": now(), "expires": "task-end", "covers": covers}

    def go(led, *cmd, **kw) -> int:
        kw.setdefault("out", quiet.append)
        return run(led, [py, "-c", *cmd] if cmd else [py, "-c", "pass"], **kw)

    def cli(root, *args, **kw):
        return subprocess.run([py, "-B", str(Path(__file__).resolve()), *args], cwd=root, capture_output=True, text=True,
                              timeout=60, **kw)

    def repo(base: Path, name: str) -> Path:
        r = base / name
        r.mkdir()
        subprocess.run(["git", "-C", str(r), "init", "-q", "-b", "main"], check=True, capture_output=True)
        return r
    MIB = 1 << 20
    budget_json = {"kind": "budget", "version": 1, "scope": "test", "approved": {"by": "github:example-owner", "ref": "x"},
                   "per_operation": {"cpu_hours": 8, "wall_hours": 2, "ci_usd": 2, "api_usd": 5, "paid_gpu_usd": 0},
                   "material_overrun": 1.25, "prices": {"as_of": "2026-11-28", "source": "example",
                   "public_repositories_free": True, "ci_usd_per_minute": {"linux": 0.006, "macos": 0.062}}}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(os.path.realpath(tmp))

        # --- task budgets: restrictions are free, relaxations and thresholds need the owner ---
        root = tmp / "tasks"
        root.mkdir()
        led = Ledger(root, "feature/x")
        expect("empty ledger is within", evaluate(led.load(), None)[0] == "within")
        verdict, _, reasons = evaluate(led.load(), None, est("cpu_hours", 1, 2))
        expect("no budget file: threshold unknown", verdict == "unknown" and "unknown" in reasons[0], (verdict, reasons))
        expect("a first limit only restricts", declare(led, {"cpu_hours": 2, "api_usd": 1}, {"wall_hours": 1}, None) == [])
        expect("a limit permits nothing", evaluate(led.load(), None, est("cpu_hours", 1, 2))[0] == "unknown")
        (root / "ops").mkdir()
        (root / "ops" / "budget.json").write_text(json.dumps(budget_json))
        expect("ledger is private", (led.path.stat().st_mode & 0o077) == 0)
        expect("self-ignoring state", (root / ".agent-state" / ".gitignore").read_text() == "*\n")
        refused("raising needs the owner", lambda: declare(led, {"cpu_hours": 3}, {}, None), "needs-authorization")
        standing = dict(quote(), source="standing", ref=f"ops/authorizations.json@{'0' * 40}#x", expires="2027-01-01T00:00:00Z")
        standing.pop("quote")
        refused("a standing reference is not counted", lambda: declare(led, {"cpu_hours": 3}, {}, standing), "owner's words")
        refused("unknown limit", lambda: declare(led, {"cpu_hours": None}, {}, None), "cannot be unknown")
        refused("budget above its hard limit", lambda: declare(led, {"api_usd": 1}, {"api_usd": 0.1}, None), "cannot exceed")
        refused("malformed reference", lambda: declare(led, {"cpu_hours": 3}, {}, dict(quote(), level="R3")), "not one of")
        expect("the owner raises", "permits nothing" in declare(led, {"cpu_hours": 10}, {}, quote())[0])
        verdict, _, _ = evaluate(led.load(), led.budget(), est("cpu_hours", 8, 9))
        expect("a recorded quotation is not authority", verdict == "needs-authorization", verdict)
        expect("the owner's words with the command are", evaluate(led.load(), led.budget(), est("cpu_hours", 8, 9), True)[0] == "within")
        expect("but they pass no limit", evaluate(led.load(), led.budget(), est("cpu_hours", 9, 11), True)[0] == "needs-authorization")
        data = led.load()
        data["hard"]["cpu_hours"] = 10
        led.save(data)
        big = dict(estimate={**est("cpu_hours", 0, 8), **est("wall_hours", 0, 0.1)}, basis="p")
        expect("run at a threshold needs the words now", go(led, op_id="big", **big) == 3)
        expect("run with them starts", go(led, op_id="big", approval=quote(), **big) == 0 and
               find_op(led.load(), "big")["authorization"]["quote"] == "yes")
        expect("words for removing scratch start nothing", go(led, op_id="big3", cleanup_approval=quote(), **big) == 3)
        refused("a standing reference does not start it", lambda: go(led, op_id="big2", approval=standing, **big), "owner's words")
        data = led.load()
        del data["hard"]["cpu_hours"]
        data["operations"] = []
        led.save(data)
        expect("lowering is free", declare(led, {"cpu_hours": 3}, {}, None) == [])
        many = {**Ledger(root, "many").empty(), "operations": [
            {"id": f"o{i}", "what": "part", "status": "completed", "actual": {"cpu_hours": 4}} for i in range(2)]}
        expect("splitting does not avoid a threshold", evaluate(many, led.budget(), est("cpu_hours", 1, 1))[0] == "needs-authorization")
        zero = {**Ledger(root, "zero").empty(), "hard": {"paid_gpu_usd": 0}}
        expect("a zero hard limit is not a stop", evaluate(zero, led.budget(), est("paid_gpu_usd", 0, 0))[0] == "within")
        zero["operations"] = [{"id": "g", "what": "gpu", "status": "completed", "actual": {"paid_gpu_usd": 0.5}}]
        expect("any spend passes a zero hard limit", evaluate(zero, led.budget())[0] == "hard-stop")

        # --- accounting: unknown is a lower bound; measured values stay measured ---
        record(led, "inf", "inference", {"api_usd": None}, "REPORTED", "no report")
        verdict, rows, _ = evaluate(led.load(), led.budget())
        expect("unknown inference", verdict == "unknown" and rows["api_usd"]["unknown"] == 1, (verdict, rows))
        record(led, "inf", "inference", {"api_usd": 0.4}, "REPORTED", "usage page")
        expect("known after a report", evaluate(led.load(), led.budget())[0] == "within")
        refused("a known value is not silently changed", lambda: record(led, "inf", "i", {"api_usd": 0.0}, "REPORTED", "b"),
                "--correct")
        record(led, "inf", "inference", {"api_usd": 0.5}, "REPORTED", "page", "the page was updated")
        c = find_op(led.load(), "inf")["corrections"][-1]
        expect("a correction keeps value, label and basis", (c["before"], c["after"], c["before_label"], c["before_basis"], c["after_basis"],
               c["reason"]) == (0.4, 0.5, "REPORTED", "usage page", "page", "the page was updated"), c)
        held = find_op(led.load(), "inf")
        notes = record(led, "inf", "inference", {"api_usd": 0.5}, "INFERRED", "weaker")
        expect("the same value again weakens nothing", find_op(led.load(), "inf") == held and "kept" in notes[0], notes)
        refused("a known value does not become unknown", lambda: record(led, "inf", "i", {"api_usd": None}, "REPORTED", "b"), "--correct")
        record(led, "dl", "download", {"network_gib": None}, "REPORTED", "size not shown")
        verdict, rows, _ = evaluate(led.load(), led.budget())
        expect("an undeclared dimension does not poison", verdict == "within" and rows["network_gib"]["unknown"] == 1, verdict)
        verdict, _, reasons = evaluate(led.load(), led.budget(), est("api_usd", 0.5, 0.6))
        expect("cumulative over the task budget", verdict == "needs-authorization" and "task budget" in reasons[0], reasons)
        hard = {**Ledger(root, "h").empty(), "hard": {"api_usd": 1}}
        verdict, _, reasons = evaluate(hard, led.budget(), est("api_usd", 1, 2))
        expect("planned work cannot pass a hard limit", verdict == "needs-authorization" and "only the owner" in reasons[0])
        run_ = {"id": "r", "what": "long", "status": "running", "actual": {}, "estimate": {"basis": "p", **est("api_usd", 0.2, 0.4)}}
        hard["operations"] = [run_]
        expect("running estimates count as planned", evaluate(hard, led.budget(), est("api_usd", 0.1, 0.7))[0] == "needs-authorization")

        # --- the executor, without a project ---
        code = go(led, "sum(range(10**6))", op_id="m", estimate=est("wall_hours", 0, 0.1), basis="tiny")
        op = find_op(led.load(), "m")
        expect("run completes", code == 0 and op["status"] == "completed", op)
        expect("wall measured", op["actual"]["wall_hours"] > 0 and op["labels"]["wall_hours"] == "VERIFIED", op)
        expect("an unmeasured declared dimension stays unknown", op["actual"].get("api_usd", "missing") is None, op)
        expect("an undeclared dimension is not recorded", "network_gib" not in op["actual"], op)
        expect("both identities recorded", op["job"]["pid"] > 0 and op["executor"]["pid"] == os.getpid(), op)
        refused("a measured value is not overwritten", lambda: record(led, "m", "m", {"wall_hours": 0.0}, "REPORTED", "b", "why"),
                "not overwritten")
        same = find_op(led.load(), "m")
        record(led, "m", "m", {"wall_hours": same["actual"]["wall_hours"]}, "INFERRED", "weaker")
        expect("nor relabelled", find_op(led.load(), "m") == same)
        expect("the command's exit and the verdict are kept apart", (same["exit_code"], same["resource_verdict"]) == (0, "unconstrained"), same)
        data = led.load()
        find_op(data, "m")["actual"]["api_usd"] = 0.0
        led.save(data)
        expect("declared none", go(led, op_id="n", estimate=est("wall_hours", 0, 0.1), none=["api_usd"]) == 0 and
               find_op(led.load(), "n")["labels"]["api_usd"] == "INFERRED")
        expect("failed command", go(led, "raise SystemExit(3)", op_id="f", estimate=est("wall_hours", 0, 0.1)) == 3 and
               find_op(led.load(), "f")["status"] == "failed")
        refused("duplicate operation", lambda: go(led, op_id="f", estimate=est("wall_hours", 0, 0.1)), "already exists")
        expect("a hard limit needs an estimate", go(led, op_id="ne") == 1 and find_op(led.load(), "ne") is None)
        blind = Ledger(root, "blind")
        blind.save({**blind.empty(), "hard": {"wall_hours": 1}, "operations": [
            {"id": "u", "what": "x", "status": "completed", "actual": {"wall_hours": None}}]})
        expect("unknown use under a hard limit refuses", go(blind, op_id="z", estimate=est("wall_hours", 0, 0.1)) == 1)
        expect("missing command", run(Ledger(root, "other"), ["/no/such/binary"], out=quiet.append) == 127)
        real_start = pi.process_start
        pi.process_start = lambda pid: None
        try:
            code = go(Ledger(root, "unreadable"), op_id="u")
        finally:
            pi.process_start = real_start
        expect("unreadable start time: pid null", code == 0 and
               find_op(Ledger(root, "unreadable").load(), "u")["job"]["pid"] is None)
        pair, results = Ledger(root, "pair"), []
        pair.save({**pair.empty(), "hard": {"wall_hours": 1.5 / 3600}})
        gate = threading.Barrier(2)

        def race(i):
            gate.wait()
            results.append(go(Ledger(root, "pair"), "import time; time.sleep(0.3)", op_id=f"p{i}", estimate=est("wall_hours", 0, 1 / 3600)))
        threads = [threading.Thread(target=race, args=(i,)) for i in (1, 2)]
        [x.start() for x in threads], [x.join() for x in threads]
        expect("two runs cannot take the same hard remainder", sorted(results) == [0, 3], results)
        late = Ledger(root, "late")
        late.save({**late.empty(), "operations": [{"id": "o", "what": "s", "status": "completed", "actual": {"cpu_hours": 3},
                                                   "estimate": {"basis": "pilot", **est("cpu_hours", 1, 2)}}]})
        expect("reassess past the overrun", evaluate(late.load(), led.budget())[0] == "reassess")

        # --- process groups: a grandchild that ignores SIGTERM stops; an unrelated process does not ---
        other = subprocess.Popen([py, "-c", "import time; time.sleep(60)"], start_new_session=True)
        grand = tmp / "grand.log"
        code_text = ("import subprocess,sys,time\nsubprocess.Popen([sys.executable,'-c',\"import signal,time\\n"
                     "signal.signal(signal.SIGTERM,signal.SIG_IGN)\\nwhile 1:\\n open(r'%s','a').write('x'); time.sleep(0.02)\"])"
                     "\ntime.sleep(60)") % grand
        globals()["WALL_GRACE_S"], grace = 0.3, WALL_GRACE_S
        code = go(Ledger(root, "grand"), code_text, op_id="g", max_wall_hours=0.8 / 3600)
        globals()["WALL_GRACE_S"] = grace
        size = grand.stat().st_size if grand.exists() else 0
        time.sleep(0.2)
        expect("the whole group stops", code == 124 and size > 0 and grand.stat().st_size == size, (code, size))
        expect("an unrelated process survives", other.poll() is None)
        op = find_op(Ledger(root, "grand").load(), "g")
        expect("a stopped command's own exit is kept", op["exit_code"] < 0, op)
        expect("stop reason recorded", op["status"] == "stopped" and op["stop_reason"] == "wall time" and op["process_group"] == "empty", op)
        real_run = subprocess.run

        def no_ps(args, *a_, **kw):
            if args and args[0] == "ps" and "-axo" in args:
                raise OSError("no process listing")
            return real_run(args, *a_, **kw)
        grand.write_text("")
        subprocess.run = no_ps
        try:
            expect("a failed listing is unknown, not empty", group_members(os.getpid()) is None)
            globals()["WALL_GRACE_S"] = 0.3
            code = go(Ledger(root, "grand"), code_text, op_id="g2", max_wall_hours=0.8 / 3600)
            globals()["WALL_GRACE_S"] = grace
        finally:
            subprocess.run = real_run
        size = grand.stat().st_size
        time.sleep(0.2)
        op = find_op(Ledger(root, "grand").load(), "g2")
        expect("an unlistable group is still killed, and not called empty", grand.stat().st_size == size and op["process_group"] == "unknown",
               (size, op["process_group"]))

        # --- the monitor, with an injected filesystem and clock ---
        state = {"t": 0.0, "alloc": 0, "free": 100 * MIB, "fail": False}

        def fake_measure(paths):
            if state["fail"]:
                raise ops.Unmeasurable("simulated")
            return {"allocated": state["alloc"], "logical": state["alloc"], "entries": 1, "vanished": 0, "objects": 1, "seconds": 0.0}

        def monitor(limits, retained=0):
            state.update(t=0.0, alloc=0, free=100 * MIB, fail=False)
            return Monitor([tmp], {k: v * MIB for k, v in limits.items()}, 0, retained * MIB, None, fake_measure,
                           lambda p: state["free"], lambda: state["t"])

        def step(m, dt, **kw):
            state.update(kw, t=state["t"] + dt)
            return m.tick()
        m = monitor({"operation_growth_gib": 10})
        hits = [step(m, 0.5, alloc=int(i * 0.5 * MIB)) for i in range(1, 24)]
        first = next(h for h in hits if h)
        expect("gradual growth stops before the limit", first[0] == "operation_growth" and first[1] < first[2] and
               first[3] < first[2], first)
        m = monitor({"operation_growth_gib": 10})
        m.allowance = 6 * MIB
        expect("a burst inside its reservation is not stopped", step(m, 1.1, alloc=6 * MIB) is None, m.current)
        expect("beyond it, at that rate, it is", step(m, 1.1, alloc=9 * MIB) is not None)
        m = monitor({"min_free_gib": 20})
        hits = [step(m, 0.25, free=(100 - 4 * i) * MIB) for i in range(1, 25)]
        first = next(h for h in hits if h)
        expect("headroom stops above its minimum", first[0] == "headroom" and first[1] > 20 * MIB, first)
        expect("headroom is checked every tick", m.checks == 24 and m.scans < 24, (m.checks, m.scans))
        m = monitor({"retained_gib": 50}, retained=48)
        expect("aggregate occupancy stops", any(step(m, 1.0, alloc=i * MIB) for i in range(1, 4)))
        m = monitor({"operation_growth_gib": 10})
        step(m, 1.1, alloc=8 * MIB // 10)
        step(m, 1.1, alloc=0)
        expect("transient growth is remembered, and not called exact", m.peak == 8 * MIB // 10 and m.growth == 8 * MIB // 10)
        m = monitor({"operation_growth_gib": 10})
        expect("a fast fall in free space forces a scan", step(m, 0.3, free=90 * MIB, alloc=12 * MIB) is not None, m.scans)
        m = monitor({"operation_growth_gib": 10, "safety_margin_gib": 4})
        expect("the declared margin applies", step(m, 60, alloc=7 * MIB) is not None)
        m = monitor({"operation_growth_gib": 10})
        try:
            step(m, 2, fail=True)
            failures.append("a failed scan was not reported")
        except ops.Unmeasurable:
            pass

        # --- a project: shared limits, reservations, remediation, moratorium ---
        root = repo(tmp, "proj")
        data_dir = root / "research"
        data_dir.mkdir()
        external = tmp / "external-scratch"
        external.mkdir()
        proj = Project(root)
        project_init(proj, "demo")
        refused("a project record is not reset", lambda: project_init(proj, "demo"), "not reset")
        project_root(proj, [data_dir])
        a, b = Ledger(root, "branch-a"), Ledger(root, "branch-b")
        expect("a project without limits still runs", go(a, op_id="free") == 0)
        expect("a first limit is free", project_limit(proj, {"retained_gib": 10, "min_free_gib": 0.001}, None) == [])
        for key, value in (("retained_gib", 11), ("min_free_gib", 0.0)):
            refused(f"relaxing {key} needs the owner", lambda: project_limit(proj, {key: value}, None), "relaxes")
        expect("tightening is free", project_limit(proj, {"retained_gib": 9 * MIB / GIB, "min_free_gib": 0.002}, None) == [])
        three = est("storage_gib", 1 * MIB / GIB, 3 * MIB / GIB)
        for label, kw, text in [("a writable path", dict(estimate=three, basis="p"), "no writable"),
                                ("a storage estimate", dict(write=[data_dir]), "no storage estimate"),
                                ("the estimate's basis", dict(estimate=three, write=[data_dir]), "no basis"),
                                ("a registered path", dict(estimate=three, basis="p", write=[external]), "not under a registered")]:
            quiet.clear()
            expect(f"a limited project needs {label}", go(a, op_id="x", **kw) == 1 and any(text in q for q in quiet), quiet)
        wid = workspace_add(proj, a, external, "external cache", "reference", identity="git:abc", state="retained")
        expect("registering twice is one workspace", workspace_add(proj, a, external, "again", "reference") == wid)
        expect("an external path is registered", go(a, op_id="ext", estimate=three, basis="p", write=[external]) == 0)
        (external / "cache.bin").write_bytes(os.urandom(4 * MIB))
        quiet.clear()
        with proj.locked():
            pdata = proj.load()
            pdata["storage"].pop("observed", None)
            expect("external occupancy counts", occupancy(proj, pdata, ops.measure)["retained"] >= 4 * MIB)
            proj.save(pdata)
        results, gate = [], threading.Barrier(2)

        def reserve(i, led_):
            gate.wait()
            results.append(go(led_, "import time; time.sleep(0.4)", op_id=f"res{i}", estimate=three, basis="p", write=[data_dir]))
        threads = [threading.Thread(target=reserve, args=x) for x in ((1, a), (2, b))]
        [x.start() for x in threads], [x.join() for x in threads]
        expect("two branches cannot reserve the same remainder", sorted(results) == [0, 3], results)
        expect("reservations are released when the group is empty", reserved_bytes(proj.load()) == 0 and
               all(find_op(x.load(), f"res{i}")["process_group"] == "empty" for i, x in ((1, a), (2, b)) if find_op(x.load(), f"res{i}")))
        # an executor that ended does not establish that its processes did
        three_b = int(3 * MIB)
        subprocess.run = no_ps
        try:
            code = go(a, op_id="unk", estimate=three, basis="p", write=[data_dir])
            refused("an unlistable group is not settled", lambda: settle(a, "unk"), "not established to be empty")
        finally:
            subprocess.run = real_run
        before = find_op(a.load(), "unk")
        expect("unknown group: judged, and it keeps its reservation", code == 125 and before["process_group"] == "unknown" and
               before["resource_verdict"] == "unknown" and before["exit_code"] == 0 and reserved_bytes(proj.load()) == three_b, before)
        expect("so another branch cannot take it", go(b, op_id="taken", estimate=three, basis="p", write=[data_dir]) == 3)
        expect("and it stays in view", any("unresolved unk" in x for x in status(a)[1]) and any("unresolved unk" in x for x in status(a, handoff=True)[1]))
        expect("settled once the group is established empty", "recorded result is kept" in settle(a, "unk"))
        after = find_op(a.load(), "unk")
        expect("its result, verdict and evidence are kept", {k: v for k, v in after.items() if k != "settled"} == before and
               "dead" in after["settled"]["basis"] and reserved_bytes(proj.load()) == 0, after)
        refused("settled once", lambda: settle(a, "unk"), "holds a reservation")
        limits_ = proj.load()["storage"]["limits"]
        with proj.locked():                                        # without limits a surviving group is reported, not stopped
            pdata = proj.load()
            pdata["storage"]["limits"] = {}
            proj.save(pdata)
        lives = "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])"
        code = go(a, lives, op_id="live", estimate=three, basis="p", write=[data_dir], scratch=True, remove_scratch=True, cleanup_approval=quote())
        live_op = find_op(a.load(), "live")
        w = next(x for x in proj.load()["workspaces"] if x.get("operation") == "live")
        expect("alive group: it keeps its reservation and its scratch", code == 0 and live_op["process_group"] == "alive" and
               live_op["status"] == "completed" and reserved_bytes(proj.load()) == three_b and w["state"] == "interrupted" and
               Path(w["path"]).exists(), (live_op, w))
        workspace_state(proj, w["id"], "eligible")
        expect("such scratch is not eligible", any("not established to have ended" in x for x in cleanup_blockers(proj, proj.load(), w)))
        refused("a live group is not settled", lambda: settle(a, "live"), "is live")
        refused("not even with the owner's words", lambda: settle(a, "live", quote()), "is live")
        expect("settling signals nothing", bool(group_members(live_op["job"]["pid"])) and other.poll() is None)
        planned_ = evaluate({**a.load(), "hard": {"storage_gib": 4 * MIB / GIB}}, None)[1]["storage_gib"]
        expect("the task counts what it may still add", planned_["planned"] > 2.9 * MIB / GIB, planned_)
        os.killpg(live_op["job"]["pid"], signal.SIGKILL)           # this test's own process
        for _ in range(100):
            if group_members(live_op["job"]["pid"]) == []:
                break
            time.sleep(0.02)
        expect("settled after it ended", "recorded result is kept" in settle(a, "live") and reserved_bytes(proj.load()) == 0)
        with proj.locked():
            pdata = proj.load()
            pdata["storage"]["limits"] = limits_
            for o in pdata["operations"]:
                o.pop("storage", None)
            proj.save(pdata)
        data = a.load()
        data["operations"].append({"id": "reused", "what": "x", "status": "failed", "actual": {}, "process_group": "unknown",
                                   "job": {"agent": "a", "host": "h", "pid": 4242, "process_start": "s"}})
        a.save(data)
        real_live, real_group = pi.liveness, globals()["group_members"]
        pi.liveness = lambda *x, **k: ("dead", "PID 4242 now belongs to another process (reused)")
        globals()["group_members"] = lambda pgid: [4242]
        try:
            expect("a reused number is not mistaken for its group", "settled" in settle(a, "reused"))
        finally:
            pi.liveness, globals()["group_members"] = real_live, real_group
        with proj.locked():
            pdata = proj.load()
            pdata["operations"].append({"id": "gone/op", "what": "x", "status": "running", "actual": {}, "reserved_bytes": 4 * MIB,
                                        "executor": {"agent": "a", "host": "elsewhere", "pid": 1, "process_start": "s"}})
            proj.save(pdata)
        expect("an unknown holder's reservation still counts", go(b, op_id="y", estimate=three, basis="p", write=[data_dir]) == 3)
        with proj.locked():
            pdata = proj.load()
            pdata["operations"].pop()
            proj.save(pdata)
        bad_measure, ok = [], []
        code = go(a, op_id="blind", estimate=three, basis="p", write=[data_dir],
                  measure=lambda p: (_ for _ in ()).throw(ops.Unmeasurable("simulated")), out=bad_measure.append)
        expect("an unavailable preflight measurement refuses", code == 1 and find_op(a.load(), "blind") is None, bad_measure)
        calls = []

        def failing_later(paths):
            calls.append(1)
            if len(calls) > 1:
                raise ops.Unmeasurable("simulated")
            return ops.measure(paths)
        code = go(a, "import time; time.sleep(30)", op_id="lost", estimate=three, basis="p", write=[data_dir], measure=failing_later)
        op = find_op(a.load(), "lost")
        expect("monitoring lost: stopped", code == 125 and "monitoring unavailable" in op["stop_reason"], (code, op))
        expect("and its end is unknown, not zero", op["storage"]["end"] is None and op["actual"]["storage_gib"] is None, op["storage"])
        with proj.locked():
            pdata = proj.load()
            pdata["storage"].pop("observed", None)
            occupancy(proj, pdata, ops.measure)
            for o in pdata["operations"]:
                o.pop("storage", None)
            proj.save(pdata)
        falls = iter(range(10 ** 6))
        code = go(a, "import time; time.sleep(30)", op_id="fall", estimate=three, basis="p", write=[data_dir],
                  free=lambda p: 200 * MIB - 40 * MIB * next(falls))
        op = find_op(a.load(), "fall")
        expect("falling headroom stops a run", code == 125 and op["stop_reason"] == "headroom", (code, op.get("stop_reason")))
        expect("headroom already below its minimum refuses", go(a, op_id="low", estimate=three, basis="p", write=[data_dir],
               free=lambda p: MIB) == 4)
        expect("planned growth into the minimum refuses", go(a, op_id="low2", estimate=three, basis="p", write=[data_dir],
               free=lambda p: 4 * MIB) == 3)
        calls.clear()
        code = go(a, "pass", op_id="nofinal", estimate=three, basis="p", write=[data_dir], measure=failing_later)
        op = find_op(a.load(), "nofinal")
        expect("no final measurement, no compliance", (code, op["exit_code"], op["resource_verdict"], op["status"]) ==
               (125, 0, "unknown", "failed"), op)
        with proj.locked():
            pdata = proj.load()
            for o in pdata["operations"]:
                o.pop("storage", None)
            proj.save(pdata)
        tight = lambda p: MIB if ".agent-state" in str(p) else 10 ** 12  # noqa: E731
        expect("the scratch directory's volume is checked too", go(a, op_id="vol", estimate=three, basis="p", write=[data_dir],
               scratch=True, free=tight) == 4)
        burst = data_dir / "burst.bin"
        project_limit(proj, {"operation_growth_gib": 3 * MIB / GIB}, None)
        code = go(a, f"import time,os\nopen({str(burst)!r},'wb').write(os.urandom(8*2**20))\ntime.sleep(30)", op_id="burst",
                  estimate=three, basis="p", write=[data_dir])
        op = find_op(a.load(), "burst")
        expect("a burst is stopped late, and the overshoot is recorded", code == 125 and op["storage"]["overshoot"] >= 4 * MIB
               and op["storage"]["limit"] == 3 * MIB and op["storage"]["reaction_s"] >= 0, (code, op["storage"]))
        expect("partial output survives the stop", burst.stat().st_size == 8 * MIB)
        mon = op["storage"]["monitor"]
        expect("the monitor measures itself", mon["cpu_s"] is not None and mon["free_checks"] > 0 and mon["scans"] > 0 and
               "block_in" in mon, mon)
        expect("limitations travel with the observation", any("polled" in x for x in op["storage"]["limitations"]))
        with proj.locked():
            pdata = proj.load()
            pdata["storage"].pop("observed", None)
            proj.save(pdata)
        quiet.clear()
        expect("already over a limit: remediation-required", go(b, op_id="r", estimate=three, basis="p", write=[data_dir]) == 4 and
               any("remediation-required" in q for q in quiet), quiet)
        expect("remediation deletes nothing", burst.exists() and (external / "cache.bin").exists())
        before = proj.load()
        burst.unlink()
        with proj.locked():
            pdata = proj.load()
            pdata["storage"].pop("observed", None)
            low = occupancy(proj, pdata, ops.measure)["retained"]
            proj.save(pdata)
        expect("cleanup lowers occupancy, not history", low < 6 * MIB and find_op(proj.load(), "branch-a/burst")["storage"] ==
               find_op(before, "branch-a/burst")["storage"])
        project_switch(proj, True, "owner stop", "github:example-owner")
        quiet.clear()
        expect("a moratorium stops every task", go(Ledger(root, "new-session"), op_id="s") == 4 and any("suspended" in q for q in quiet))
        expect("and shows in a handoff", any("owner stop" in x for x in status(Ledger(root, "new-session"), handoff=True)[1]))
        refused("only the owner resumes", lambda: project_switch(proj, False), "relaxes")
        project_switch(proj, False, reference=quote())
        expect("resumed by the owner", go(Ledger(root, "new-session"), op_id="s2", estimate=three, basis="p", write=[data_dir]) == 0)
        pdata = proj.load()
        expect("a reused measurement says it is an estimate", "estimated" in occupancy_basis(dict(occupancy(proj, pdata, ops.measure), estimated=True))
               and "measured" in occupancy_basis(occupancy(proj, pdata, ops.measure, fresh=True)))
        later = threading.Timer(0.6, lambda: project_switch(proj, True, "stop now", "t"))
        later.start()
        code = go(a, "import time; time.sleep(30)", op_id="suspended-mid", estimate=three, basis="p", write=[data_dir])
        later.join()
        expect("a suspension reaches a running operation", code == 125 and find_op(a.load(), "suspended-mid")["stop_reason"] == "suspended", code)
        project_switch(proj, False, reference=quote())
        saved = proj.path.read_bytes()
        proj.path.unlink()
        refused("a missing project record is not unlimited", lambda: go(a, op_id="gone"), "missing")
        proj.path.write_text("{}")
        refused("an invalid project record refuses", lambda: go(a, op_id="gone"), "invalid")
        proj.path.write_bytes(saved)

        plain = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        subprocess.run([*plain, "commit", "-q", "--allow-empty", "-m", "x"], check=True, capture_output=True)
        subprocess.run([*plain, "worktree", "add", "-q", str(tmp / "wt"), "-b", "other"], check=True, capture_output=True)
        expect("an authorized worktree shares the project record", Project(tmp / "wt").path.resolve() == proj.path.resolve(),
               Project(tmp / "wt").path)
        with proj.locked():
            pdata = proj.load()
            pdata["moratorium"] = {"reason": "stop", "declared": now(), "by": "t"}
            proj.save(pdata)
        expect("and its suspension", go(Ledger(tmp / "wt", "other"), op_id="w") == 4)
        with proj.locked():
            pdata = proj.load()
            del pdata["moratorium"]
            proj.save(pdata)

        # --- scratch workspaces ---
        use_tmp = "import tempfile,os; open(os.path.join(tempfile.mkdtemp(),'f'),'w').write('x')"
        free_use = lambda p: (True, "CLEAR")  # noqa: E731
        expect("words for a threshold do not remove scratch", go(a, use_tmp, op_id="sc", estimate=three, basis="p", scratch=True,
               remove_scratch=True, approval=quote()) == 3)
        expect("removing scratch needs the owner's words now", go(a, use_tmp, op_id="sc", estimate=three, basis="p", scratch=True,
               remove_scratch=True) == 3)
        code = go(a, use_tmp, op_id="sc", estimate=three, basis="p", scratch=True)
        w = next(x for x in proj.load()["workspaces"] if x.get("operation") == "sc")
        expect("isolation demonstrated by use", code == 0 and w["isolation"] == "demonstrated" and w["temp_entries_seen"] == 1, w)
        expect("eligible or not, unauthorized is refused", "eligibility is not" in cleanup(proj, w["id"], None, use=free_use)[1])
        expect("undeclared dependency scope refuses", "not declared" in cleanup(proj, w["id"], quote(), use=free_use)[1] and Path(w["path"]).exists())
        refused("naming nothing is not declaring none", lambda: project_main(type("A", (), {"cmd": "project", "sub": "registers", "paths": [],
                "none": False, "owner_quote": None})(), proj, a), "--none")
        project_registers(proj, [])
        expect("an empty search without a known positive establishes nothing", "known positive" in cleanup(proj, w["id"], quote(), use=free_use)[1])
        (root / "readme.txt").write_text("something to find")
        expect("a historical or standing reference is refused", "recorded quotation" in cleanup(proj, w["id"], dict(quote(), source="standing"),
               use=free_use)[1])
        expect("cleanup with the owner's words", cleanup(proj, w["id"], quote(), use=free_use)[0] and not Path(w["path"]).exists())
        x = next(x for x in proj.load()["workspaces"] if x["id"] == w["id"])
        expect("the disposition is recorded", x["state"] == "removed" and x["authorization"]["quote"] == "yes", x)
        for name, text, want in (("ok", use_tmp, 0), ("bad", use_tmp + "; raise SystemExit(5)", 5)):
            code = go(a, text, op_id=f"rm-{name}", estimate=three, basis="p", scratch=True, remove_scratch=True, cleanup_approval=quote())
            x = next(x for x in proj.load()["workspaces"] if x.get("operation") == f"rm-{name}")
            gone = code == want and x["state"] == "removed" and not Path(x["path"]).exists() and "free space" in x["outcome"]
            kept_ = code == (want or 1) and x["state"] == "completed" and Path(x["path"]).exists() and \
                "not established as unused" in x["outcome"]        # this host cannot inspect every process: refusing is right
            expect(f"run-owned scratch after a command that ended ({name}): removed, or refused as unestablished", gone or kept_,
                   (x.get("outcome"), code, x["state"]))
            NOTES.append(f"run-owned scratch ({name}), real in-use check on {sys.platform}: " + ("removed" if gone else x["outcome"]))
        code = go(a, "import time; time.sleep(30)", op_id="rm-cut", estimate=three, basis="p", scratch=True, remove_scratch=True,
                  cleanup_approval=quote(), max_wall_hours=0.3 / 3600)
        x = next(x for x in proj.load()["workspaces"] if x.get("operation") == "rm-cut")
        expect("a stopped command keeps its scratch", code == 124 and x["state"] == "interrupted" and Path(x["path"]).exists(), x)
        code = go(a, "import os,shutil; shutil.rmtree(os.environ['TMPDIR'])", op_id="gone-tmp", estimate=three, basis="p", scratch=True)
        x = next(x for x in proj.load()["workspaces"] if x.get("operation") == "gone-tmp")
        expect("a command that deletes its temporary directory is settled", code == 0 and x["isolation"].startswith("unknown") and
               find_op(proj.load(), "branch-a/gone-tmp")["status"] == "completed", x)
        dis = tmp / "disposable-area"
        dis.mkdir()
        dis_id = workspace_add(proj, a, dis, "traces", "disposable")
        project_limit(proj, {"scratch_gib": 1 * MIB / GIB}, None)
        expect("writing into a disposable workspace counts as scratch", go(a, op_id="intoscratch", estimate=three, basis="p",
               write=[dis]) == 3)
        expect("writing elsewhere does not", go(a, op_id="elsewhere", estimate=three, basis="p", write=[data_dir]) == 0)
        with proj.locked():
            pdata = proj.load()
            del pdata["storage"]["limits"]["scratch_gib"]
            proj.save(pdata)
        workspace_state(proj, dis_id, "retained")
        code = go(a, "pass", op_id="idle", estimate=three, basis="p", scratch=True)
        w = next(x for x in proj.load()["workspaces"] if x.get("operation") == "idle")
        expect("an unused scratch demonstrates nothing", code == 0 and w["isolation"].startswith("not demonstrated"), w)
        blocked = lambda: "; ".join(cleanup_blockers(proj, proj.load(), next(x for x in proj.load()["workspaces"]  # noqa: E731
                                                                              if x["id"] == w["id"]), contents=True))
        expect("nothing blocks it", blocked() == "", blocked())
        workspace_state(proj, w["id"], "active")
        expect("an active workspace is refused", not cleanup(proj, w["id"], quote(), use=free_use)[0] and Path(w["path"]).exists())
        workspace_state(proj, w["id"], "completed")
        expect("use not established is refused", not cleanup(proj, w["id"], quote(), use=lambda p: (False, "UNKNOWN"))[0])
        refused("an outcome is not set by hand", lambda: workspace_state(proj, w["id"], "removed"), "not set by hand")
        with proj.locked():
            pdata = proj.load()
            next(x for x in pdata["workspaces"] if x["id"] == w["id"]).update(created="2020-01-01T00:00:00Z", depends_on=["pending run"])
            proj.save(pdata)
        expect("age does not override a dependency", "depends on" in cleanup(proj, w["id"], quote(), use=free_use)[1])
        with proj.locked():
            pdata = proj.load()
            next(x for x in pdata["workspaces"] if x["id"] == w["id"]).pop("depends_on")
            proj.save(pdata)
        kept = Path(w["path"]) / "work" / "cited.raw"
        kept.write_text("evidence")
        inside = os.path.relpath(kept, root)
        run_rec = {"kind": "run", "version": 1, "id": "20261128T120000Z-r", "purpose": "exploratory", "question": "q",
                   "created": "2026-11-28T12:00:00Z", "source": {"repository": "r", "commit": None, "dirty": None, "verified": False},
                   "command": ["x"], "inputs": [], "outputs_class": "evidence", "toolchain": [], "status": "planned", "outputs": [], "cost": {}}
        reg = root / "elsewhere" / "evidence.json"
        (reg.parent / "runs").mkdir(parents=True)

        def records(**extra) -> None:
            (reg.parent / "runs" / "r.json").write_text(json.dumps({**run_rec, **extra}))
            reg.write_text(json.dumps({"kind": "research", "version": 1, "project": "p", "sources": [], "findings": [],
                                       "runs": [{"id": run_rec["id"], "path": "elsewhere/runs/r.json"}]}))
        records()
        expect("an undeclared register elsewhere is noticed", "undeclared provenance register" in blocked(), blocked())
        project_registers(proj, [reg])
        expect("a declared one with no reference does not block", blocked() == "", blocked())
        digest_ = {"path": inside, "sha256": "0" * 64}
        for label, extra in (("an input", {"inputs": [dict(digest_, role="input")]}), ("a configuration", {"config": [digest_]}),
                             ("an output", {"outputs": [digest_]}),
                             ("an encompassing directory", {"inputs": [{"path": ".agent-state", "sha256": "0" * 64, "role": "input", "tree": True}]}),
                             ("the directory itself", {"inputs": [{"path": os.path.relpath(w["path"], root), "sha256": "0" * 64, "role": "input"}]})):
            records(**extra)
            expect(f"a reference as {label} protects it", "references" in blocked() and not cleanup(proj, w["id"], quote(), use=free_use)[0]
                   and kept.exists(), blocked())
        records(question=f"uses {w['id']}")
        expect("a record naming it protects it", "names it" in blocked(), blocked())
        records(status="nonsense")
        expect("an invalid manifest establishes nothing", "not established" in blocked(), blocked())
        (reg.parent / "runs" / "r.json").unlink()
        expect("nor a missing one", "not established" in blocked(), blocked())
        records()
        data_ = json.loads(reg.read_text())
        data_["sources"] = [{"id": "S1", "title": "t", "type": "other", "origin": "o", "revision": None, "retrieved": "2026-11-28T12:00:00Z",
                             "sha256": hashlib.sha256(b"evidence").hexdigest(), "preserved": None}]
        reg.write_text(json.dumps(data_))
        expect("the only bytes of a digest-only source protect it", "digest only" in blocked(), blocked())
        records()
        hand = root / ".agent-state" / "handoffs"
        hand.mkdir()
        (hand / "x.md").write_text(f"artifact {w['path']}")
        expect("a handoff record naming it protects it", "x.md names it" in blocked(), blocked())
        (hand / "x.md").unlink()
        reg.write_text("{")
        expect("an unreadable register protects everything", "not established" in blocked(), blocked())
        records()
        refused("leaving out a declared register needs the owner", lambda: project_registers(proj, []), "relaxes")
        expect("another class is not removed here", "workspace-housekeeping" in cleanup(proj, wid, quote(), use=free_use)[1] and external.exists())
        if not (hasattr(os, "geteuid") and os.geteuid() == 0):
            os.chmod(kept.parent, 0o500)
            done, text = cleanup(proj, w["id"], quote(), use=free_use)
            state_ = next(x for x in proj.load()["workspaces"] if x["id"] == w["id"])
            expect("a cleanup failure is recorded, not hidden", not done and state_["state"] == "cleanup-failed" and
                   "partial" in state_["outcome"], (text, state_))
            os.chmod(kept.parent, 0o700)
        real_rmdir = os.rmdir

        def stuck(target, *args, **kw):
            if os.fspath(target) == w["path"]:
                raise OSError("simulated interruption")
            return real_rmdir(target, *args, **kw)
        os.rmdir = stuck
        try:
            done, text = cleanup(proj, w["id"], quote(), use=free_use)
        finally:
            os.rmdir = real_rmdir
        expect("interrupted at its last step, it stays discoverable", not done and Path(w["path"]).exists() and
               next(x for x in proj.load()["workspaces"] if x["id"] == w["id"])["state"] == "cleanup-failed", text)
        expect("and can be finished", cleanup(proj, w["id"], quote(), use=free_use)[0] and not Path(w["path"]).exists())
        with proj.locked():
            pdata = proj.load()
            next(x for x in pdata["workspaces"] if x["id"] == w["id"]).update(state="cleanup-failed", outcome="removal started, not finished")
            proj.save(pdata)
        expect("a removal that finished unrecorded is not guessed", "already gone" in cleanup(proj, w["id"], quote(), use=free_use)[1])
        code = go(a, "import time; time.sleep(30)", op_id="cut", estimate=three, basis="p", scratch=True, max_wall_hours=0.3 / 3600)
        w = next(x for x in proj.load()["workspaces"] if x.get("operation") == "cut")
        expect("an interrupted workspace is kept", code == 124 and w["state"] == "interrupted" and
               not cleanup(proj, w["id"], quote(), use=free_use)[0] and Path(w["path"]).exists(), (code, w["state"]))
        calls_, real_scope = [], globals()["dependency_records"]
        globals()["dependency_records"] = lambda *x: calls_.append(1) or real_scope(*x)
        _, lines = status(Ledger(root, "resumed"), handoff=True)
        globals()["dependency_records"] = real_scope
        expect("the dependency scope is read once per status", len(calls_) == 1, len(calls_))
        expect("a resumed session sees workspaces and obligations", any("external cache" in x for x in lines) and
               any("[interrupted" in x for x in lines) and any("no deletion" in x for x in lines) and
               any("history, not authority" in x for x in lines), lines)

        # --- the production command line: a real writer, real limits, no way around them ---
        root = repo(tmp, "cli")
        out_dir = root / "out"
        out_dir.mkdir()
        keep = root / "unrelated.txt"
        keep.write_text("unrelated")
        for args in (["project", "init", "--name", "cli"], ["project", "root", "out"],
                     ["project", "limit", f"operation_growth_gib={6 * MIB / GIB}", "min_free_gib=0.001"]):
            r = cli(root, *args)
            expect("project setup", r.returncode == 0, r.stderr)
        writer = ("import os,time\nf=open('out/grow.bin','wb')\nfor _ in range(60):\n f.write(os.urandom(2**18)); f.flush(); "
                  "os.fsync(f.fileno()); time.sleep(0.05)")
        r = cli(root, "run", "--op", "compliant", "--write", "out", "--estimate", f"storage_gib=0:{5.1 * MIB / GIB}", "--basis", "array size",
                "--", py, "-c", "import os,time; f=open('out/all.bin','wb'); f.write(os.urandom(5*2**20)); f.flush(); time.sleep(1.6)")
        op = find_op(Ledger(root, "main").load(), "compliant")
        expect("a compliant writer runs to completion", r.returncode == 0 and op["status"] == "completed" and
               op["storage"]["monitor"]["scans"] > 0 and op["storage"]["observed_peak"] >= 5 * MIB, (r.stdout, r.stderr))
        grow = ["run", "--op", "grow", "--write", "out", "--estimate", f"storage_gib=0.001:{5 * MIB / GIB}", "--basis", "pilot"]
        env = {**os.environ, "BUDGET_DISABLE": "1", "BUDGET_MEASURE": "0", "BUDGET_FREE": "999999999999", "SCAN_MIN_S": "9999",
               "BUDGET_TEST": "1"}
        r = cli(root, *grow, "--", py, "-c", writer, env=env)
        led = Ledger(root, "main")
        op = find_op(led.load(), "grow")
        size = (out_dir / "grow.bin").stat().st_size if (out_dir / "grow.bin").exists() else 0
        fast = cli(root, "run", "--op", "fast", "--write", "out", "--estimate", f"storage_gib=0:{2 * MIB / GIB}", "--basis", "p", "--", py, "-c",
                   "import os; open('out/fast.bin','wb').write(os.urandom(8*2**20))")
        op_ = find_op(Ledger(root, "main").load(), "fast")
        expect("a limit passed before the first look is not a success", fast.returncode == 125 and (op_["exit_code"], op_["status"],
               op_["resource_verdict"]) == (0, "failed", "violated") and op_["storage"]["overshoot"] >= 2 * MIB and
               (out_dir / "fast.bin").stat().st_size == 8 * MIB and op_["storage"]["observed_peak"] >= 8 * MIB, (fast.stdout, fast.stderr))
        (out_dir / "fast.bin").unlink()
        expect("a real growing writer is stopped", r.returncode == 125 and op["stop_reason"] == "operation_growth" and
               0 < size < 15 * MIB, (r.returncode, r.stdout, r.stderr, size))
        expect("its storage is recorded", op["storage"]["end"] >= size and op["storage"]["observed_peak"] >= size, op["storage"])
        expect("it does not restart", [o["id"] for o in led.load()["operations"]] == ["compliant", "grow", "fast"])
        expect("unrelated process and file unaffected", other.poll() is None and keep.read_text() == "unrelated")
        for extra in (["--budget", "x"], ["--ledger-dir", "x"]):
            expect(f"no {extra[0]} override", cli(root, *extra, "status").returncode == 2)
        for flag in ("--no-monitor", "--measure", "--free", "--force"):
            expect(f"no {flag} override", cli(root, *grow[:1], flag, "--", "true").returncode == 2)
        source = inspect.getsource(main) + inspect.getsource(project_main)
        expect("main passes no measurement", not re.search(r"\b(measure|free|clock)=", source))
        expect("no environment variable is read", re.findall(r"environ[.\[(]+[^\s})]*", inspect.getsource(run)) in ([], ["environ,"]) or
               "environ.get" not in Path(__file__).read_text().split("# --- self-test")[0])
        live = subprocess.Popen([py, "-B", str(Path(__file__).resolve()), "run", "--op", "sig", "--write", "out", "--estimate",
                                 "storage_gib=0:0.001", "--basis", "p", "--", py, "-c", "import time; time.sleep(60)"], cwd=root,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def wait_job(op_id):
            for _ in range(200):
                o = find_op(led.load(), op_id)
                if o and o.get("job"):
                    return o
                time.sleep(0.05)
            return {}
        job = wait_job("sig")
        live.terminate()
        expect("an interrupted executor stops and settles", live.wait(timeout=20) == 130 and
               find_op(led.load(), "sig")["stop_reason"] == "interrupted" and not group_members(job["job"]["pid"]), job)
        live = subprocess.Popen([py, "-B", str(Path(__file__).resolve()), "run", "--op", "dead", "--write", "out", "--estimate",
                                 "storage_gib=0:0.001", "--basis", "p", "--", py, "-c", "import time; time.sleep(60)"], cwd=root,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        job = wait_job("dead")
        live.kill()
        live.wait(timeout=10)
        expect("a killed executor leaves an unmonitored job in view", any("UNMONITORED" in x for x in status(led)[1]), status(led)[1])
        refused("a live job is not settled", lambda: settle(led, "dead"), "is live")
        refused("not even with the owner's words", lambda: settle(led, "dead", quote()), "is live")
        expect("its reservation still counts", reserved_bytes(Project(root).load()) > 0)
        real_group = globals()["group_members"]
        globals()["group_members"] = lambda pgid: None
        real_live = pi.liveness
        pi.liveness = lambda *a_, **k: ("dead", "gone")
        refused("an unestablished process group is not settled", lambda: settle(led, "dead"), "not established to be empty")
        globals()["group_members"], pi.liveness = real_group, real_live
        os.killpg(job["job"]["pid"], signal.SIGKILL)
        for _ in range(100):
            if pi.liveness(job["job"]["pid"], job["job"]["process_start"], job["job"]["host"])[0] == "dead":
                break
            time.sleep(0.05)
        data = led.load()
        data["operations"].append({"id": "lost", "what": "x", "status": "running", "actual": {}})
        led.save(data)
        refused("an unknown holder is not settled", lambda: settle(led, "lost"), "the owner may settle it")
        expect("the owner settles an unknown one", "unknown" in settle(led, "lost", quote()))
        expect("settled once both are gone", "unknown" in settle(led, "dead") and reserved_bytes(Project(root).load()) == 0 and
               find_op(led.load(), "dead")["actual"]["wall_hours"] is None)
        expect("a settled gap is unknown, not zero", evaluate({**led.load(), "hard": {"wall_hours": 1}}, None)[1]["wall_hours"]["unknown"] >= 1)
        other.kill()
        other.wait()

        # --- manifests, CI, status, damaged files ---
        root = tmp / "tasks"
        led2 = Ledger(root, "feature/y")
        manifest = root / "run.json"
        m = {"kind": "run", "version": 1, "id": "20261128T120000Z-sweep", "purpose": "exploratory", "question": "q",
             "created": "2026-11-28T12:00:00Z", "source": {"repository": "r", "commit": None, "dirty": None, "verified": False},
             "command": ["x"], "inputs": [], "outputs_class": "disposable-cache", "toolchain": [], "status": "completed",
             "outputs": [], "cost": {"wall_hours": 0.5, "cpu_hours": None}}
        manifest.write_text(json.dumps(m))
        ingest(led2, manifest)
        ingest(led2, manifest)
        found = [o for o in led2.load()["operations"] if o["id"] == m["id"]]
        expect("ingested once", len(found) == 1 and found[0]["actual"] == {"wall_hours": 0.5, "cpu_hours": None} and
               found[0]["labels"] == {"wall_hours": "REPORTED"}, found)
        data = led2.load()
        data["operations"].append({"id": "20261128T130000Z-measured", "what": "run", "status": "completed",
                                   "actual": {"wall_hours": 0.1}, "labels": {"wall_hours": "VERIFIED"}})
        led2.save(data)
        manifest.write_text(json.dumps(dict(m, id="20261128T130000Z-measured", cost={"wall_hours": 0.9, "cpu_hours": 0.2})))
        ingest(led2, manifest)
        op = find_op(led2.load(), "20261128T130000Z-measured")
        expect("ingest keeps measured values", op["actual"] == {"wall_hours": 0.1, "cpu_hours": 0.2}, op)
        ingest(led2, manifest)
        op = find_op(led2.load(), "20261128T130000Z-measured")
        expect("and keeps the conflicting one as history, once", [(c["before"], c["before_label"]) for c in op["corrections"]] ==
               [(0.1, "VERIFIED")] and "0.9" in op["corrections"][0]["after_basis"], op.get("corrections"))
        manifest.write_text(json.dumps(dict(m, kind="claim")))
        refused("not a manifest", lambda: ingest(led2, manifest), "not a valid run manifest")
        asked = []

        def fake(visibility, jobs, attempts=1):
            return lambda path: asked.append(path) or ({"visibility": visibility} if path.count("/") == 2 else {"run_attempt": attempts}
                                                       if "/jobs" not in path else {"total_count": len(jobs), "jobs": jobs})
        job = lambda labels, secs, status="completed", attempt=1: {"name": "j", "labels": labels, "status": status, "run_attempt": attempt,  # noqa: E731
                                                        "started_at": "2026-11-28T12:00:00Z",
                                                        "completed_at": f"2026-11-28T12:{secs // 60:02d}:{secs % 60:02d}Z"}
        value, basis = ci(led2, "1", "o/r", gh=fake("private", [job(["ubuntu-latest"], 61), job(["macos-15"], 30)]))
        expect("private priced", value == round(2 * 0.006 + 1 * 0.062, 4), (value, basis))
        expect("every attempt is read", any("filter=all" in x for x in asked), asked)
        two = [job(["macos-15"], 300), job(["macos-15"], 300, attempt=2)]
        value, basis = ci(led2, "20", "o/r", gh=fake("private", two, 2))
        expect("every attempt is billed", value == round(10 * 0.062, 4), (value, basis))
        value, basis = ci(led2, "21", "o/r", gh=fake("private", two[1:], 2))
        expect("a missing attempt is unknown, not free", value is None and "unknown, not free" in basis, basis)
        value, _ = ci(led2, "20", "o/r", gh=lambda path: None)
        op = find_op(led2.load(), "ci-20")
        expect("a failed reading discards nothing", value == op["actual"]["ci_usd"] == 0.62 and op["labels"]["ci_usd"] == "INFERRED" and
               op["corrections"][-1]["before"] == 0.62, op)
        ci(led2, "20", "o/r", gh=fake("private", two[:1]))
        expect("nor a lower one", find_op(led2.load(), "ci-20")["actual"]["ci_usd"] == 0.62)
        expect("public free", ci(led2, "2", "o/r", gh=fake("public", [job(["macos-15"], 600)]))[0] == 0.0)
        value, basis = ci(led2, "3", "o/r", gh=fake("private", [job(["ubuntu-24.04-16core"], 60)]))
        expect("larger runner unknown", value is None and "not a standard runner" in basis, basis)
        value, basis = ci(led2, "4", "o/r", gh=fake("private", [job(["windows-2025"], 60)]))
        expect("unpriced runner unknown", value is None and "no price" in basis, basis)
        expect("unreachable unknown", ci(led2, "5", "o/r", gh=lambda path: None)[0] is None)
        expect("unfinished unknown", ci(led2, "6", "o/r", gh=fake("private", [job(["ubuntu-latest"], 60, "in_progress")]))[0] is None)
        ci(led2, "1", "o/r", gh=fake("private", [job(["ubuntu-latest"], 61)]))
        expect("ci idempotent", sum(o["id"] == "ci-1" for o in led2.load()["operations"]) == 1)
        led = Ledger(root, "feature/x")
        expect("status compares estimate and actual", any(x.startswith("  estimate vs actual m wall_hours") for x in status(led)[1]))
        expect("handoff lines", any(x.startswith("- wall_hours: spent") for x in status(led, handoff=True)[1]))
        led.path.write_text(led.path.read_text().replace('"task": "feature/x"', '"task": "feature/z"'))
        refused("ledger of another task", led.load, "belongs to task")
        led.path.write_text('{"kind": "ledger", "version": 1, "task": "feature/x", "limits": {"cpu_hour": 1}, "hard": {},'
                            ' "authorizations": [], "operations": []}')
        refused("unknown dimension in ledger", led.load, "unknown dimension 'cpu_hour'")
        before = led.path.read_bytes()
        refused("no write over a damaged ledger", lambda: record(led, "x", "x", {"api_usd": 1.0}, "REPORTED", "b"), "never trusted")
        expect("damaged ledger untouched", led.path.read_bytes() == before)
        old = {"kind": "ledger", "version": 1, "task": "old", "limits": {"storage_gib": 2}, "hard": {}, "authorizations": [],
               "operations": [{"id": "o", "what": "w", "status": "completed", "actual": {"storage_gib": 1.5}}]}
        Ledger(root, "old").path.write_text(json.dumps(old))
        expect("an earlier ledger keeps its meaning", evaluate(Ledger(root, "old").load(), None)[1]["storage_gib"]["known"] == 1.5)
        (root / "ops" / "budget.json").write_text('{"kind": "budget", "version": 2}')
        refused("invalid budget file", led2.budget, "budget file is invalid")
        for part, args in ((_volume_state_tests, ()), (_volume_tests, (refused, est, quote, go, cli, repo)),
                           (_shared_tests, (refused, est, quote, go, cli, repo)), (_release_tests, (quote, go, repo)), (_protected_tests, (quote, go, repo))):
            try:
                part(tmp, expect, *args)
            except (Exception, SystemExit) as e:  # noqa: BLE001         what was found before it is still reported
                failures.append(f"EXCEPTION in {part.__name__}: {e!r}"[:300])
        refused("unknown dimension", lambda: parse(["gpu_hours=1"], False), "unknown dimension")
        refused("inverted range", lambda: parse(["cpu_hours=2:1"], True), "bad value")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            here = os.getcwd()
            os.chdir(root)
            try:
                expect("cli exit for invalid budget", main(["--task", "feature/y", "status"]) == 2)
            finally:
                os.chdir(here)
    return failures


def _volume_state_tests(tmp: Path, expect) -> None:
    ops = module("artifact_ops")

    def unknown(label: str, fn) -> None:
        try:
            expect(label, False, fn())
        except ops.Unmeasurable:
            pass
    # Simulated: a stand-in gives devices and identifiers to ordinary folders, in this process only.
    class Fake(ops.Volumes):
        def __init__(self):
            self.mounts, self.ids, self.parents = {disk: 7}, {1: "volume:sys", 7: "volume:disk"}, (r + "/mnt",)
            self.roots = {}                                         # the part of its filesystem a mount shows

        def device(self, path):
            os.lstat(path)
            return max(((m, d) for m, d in self.mounts.items() if f"{os.fspath(path)}/".startswith(m + "/")), default=("", 1))[1]

        def mount(self, path):
            self.device(path)
            at = max((m for m in self.mounts if f"{os.fspath(path)}/".startswith(m + "/")), default="/")
            return at, at, self.roots.get(at, "/")

        def identify(self, path):
            if not self.ids.get(self.device(path)):
                raise ops.Unmeasurable("no identifier")
            return self.ids[self.device(path)]
    r = os.path.realpath(tmp / "volume-states")
    home, disk, cache, beside = f"{r}/home", f"{r}/mnt/Disk", f"{r}/mnt/Disk/cache", f"{r}/beside"
    for x in (home, cache, beside):
        os.makedirs(x)
    v, local = Fake(), {"place": "local"}
    rec = ops.volume_record(cache, home, v)
    expect("external: mount and identity", rec == {"place": "external", "mount": disk, "method": "system", "id": "volume:disk"}, rec)
    expect("the checkout's volume is local", ops.volume_record(home, home, v) == local)
    # (label, state, part of the reason, path, record, mounts, ids, inode)
    ok, sys_, ino = {disk: 7}, {1: "volume:sys", 7: "volume:disk"}, os.lstat(beside).st_ino
    for label, state, why, path, record, mounts, ids, node in (
            ("verified", "verified", "system", cache, rec, ok, sys_, None),
            ("a child not there yet", "verified", "system", cache + "/a/b", rec, ok, sys_, None),
            ("another device number, the same volume", "verified", "system", cache, rec, {disk: 8}, {8: "volume:disk"}, None),
            ("the same device number, another volume", "wrong", "another volume", cache, rec, ok, {7: "volume:x"}, None),
            ("not mounted: an ordinary folder", "wrong", "ordinary folder", cache, rec, {}, sys_, None),
            ("no identifier, or several", "unverifiable", "no identifier", cache, rec, ok, {}, None),
            ("another filesystem inside", "wrong", "inside it", cache, rec, {disk: 7, cache: 9}, sys_, None),
            ("the same device mounted inside", "wrong", "inside it", cache, rec, {disk: 7, cache: 7}, sys_, None),
            ("with the device of its parent, nothing inside", "verified", "system", cache, rec, {disk: 1}, {1: "volume:disk"}, None),
            ("local, the same device mounted over it", "wrong", "another volume", beside, local, {disk: 7, beside: 1}, sys_, None),
            ("earlier, the same device mounted over it", "unverifiable", "another volume", beside, None, {disk: 7, beside: 1}, sys_, ino),
            ("outside its mount", "wrong", "not under", home, rec, ok, sys_, None),
            ("its mount point is gone", "absent", "not there", f"{r}/mnt/Gone/x", {**rec, "mount": f"{r}/mnt/Gone"}, ok, sys_, None),
            ("local", "verified", "local", home, local, ok, sys_, None),
            ("local, not there", "verified", "local", home + "/x", local, ok, sys_, None),
            ("local, with something mounted over it", "wrong", "another volume", home, {**local}, {disk: 7, beside: 1}, sys_, "over"),
            ("local, leading to another volume", "wrong", "another volume", cache, local, ok, sys_, None),
            ("earlier, in the checkout", "verified", "local", home + "/x", None, ok, sys_, None),
            ("earlier, beside it", "verified", "local", beside, None, ok, sys_, ino),
            ("earlier, another directory there now", "unverifiable", "another directory", beside, None, ok, sys_, ino + 1),
            ("earlier, beside it and not there", "unverifiable", "register it again", r + "/none", None, ok, sys_, None),
            ("earlier, on another volume", "unverifiable", "no identity", cache, None, ok, sys_, None),
            ("earlier, nothing mounted", "unverifiable", "nothing is mounted", cache, None, {}, sys_, None)):
        v.mounts, v.ids = mounts, ids
        if node == "over":
            v.mounts, path, node = {home + "/out": 7}, home + "/out", None
            os.mkdir(path)
        got = ops.volume_state(path, home, record, v, node)
        expect(f"volume {label}", got[0] == state and why in got[1], got)
    v.mounts, v.ids = {}, sys_
    unknown("registering a folder of an unmounted volume", lambda: ops.volume_record(cache, home, v))
    expect("a checkout that lives there is not unmounted", not ops.unmounted_folder(disk + "/x", disk + "/repo", v))
    os.symlink(cache, home + "/link")
    expect("a path that became a symlink", ops.volume_state(home + "/link", home, local, v)[0] == "wrong")
    os.symlink(beside, home + "/alias")                             # on the same volume: where it leads is no evidence for it
    for record, state in ((local, "wrong"), (None, "unverifiable")):
        got = ops.volume_state(home + "/alias", home, record, v), ops.volume_state(home + "/alias/x", home, record, v)
        expect("redirected on its own volume", got[0][0] == got[1][0] == state and ops.volume_state(beside, home, record, v)[0] == "verified", got)
    v.mounts, v.roots = ok, {disk: "/part"}                         # a part of a filesystem, where its whole was, or another part
    part = ops.volume_record(cache, home, v)
    expect("the part that is mounted is recorded", part == {**rec, "root": "/part"}, part)
    for label, roots, record, state in (("that part", {disk: "/part"}, part, "verified"), ("all of it", {}, part, "wrong"), ("a part", {disk: "/part"}, rec, "wrong"),
                                        ("another part", {disk: "/x"}, part, "wrong"), ("all again", {}, rec, "verified")):
        v.roots = roots
        expect(f"mounted there: {label}", ops.volume_state(cache, home, record, v)[0] == state, ops.volume_state(cache, home, record, v))
    v.mount = lambda path: (_ for _ in ()).throw(ops.Unmeasurable("no topology"))
    for where, record in ((cache, rec), (home, local), (home, None)):
        got = ops.volume_state(where, home, record, v)
        expect("no mount topology", got == ("unverifiable", "no topology"), got)
    try:
        got = ops.volume_record(cache, home, v)
    except ops.Unmeasurable as e:
        got = e
    expect("nothing is registered without it", isinstance(got, ops.VolumeUnavailable) and got.state == "unverifiable", repr(got))
    del v.mount
    expect("with it again", ops.volume_state(cache, home, rec, v)[0] == ops.volume_state(home, home, None, v)[0] == "verified")
    one = Fake()                                                # volumes of one group share a device number
    one.device, one.identify = lambda path: 1, lambda path: "volume:disk" if os.fspath(path).startswith(disk) else "volume:sys"
    expect("one device number is not one volume", not ops.same_volume(cache, home, one) and ops.same_volume(home, r, one))
    v.mounts, v.ids = ok, {1: "volume:sys"}
    unknown("no identifier and no approval", lambda: ops.volume_record(cache, home, v))
    expect("a refused registration writes nothing", os.listdir(cache) == [])
    mark = ops.volume_record(cache, home, v, marker=True)
    unknown("a second marker", lambda: ops.volume_record(cache, home, v, marker=True))
    moved = r + "/elsewhere"
    for label, state, change in (("with it", "verified", lambda: None), ("without its mount", "wrong", lambda: setattr(v, "mounts", {})),
                                 ("gone", "unverifiable", lambda: (setattr(v, "mounts", ok), os.rename(mark["marker"], moved))),
                                 ("a symlink", "unverifiable", lambda: os.symlink(moved, mark["marker"])),
                                 ("another", "wrong", lambda: (os.remove(mark["marker"]), Path(mark["marker"]).write_text("marker:x"))),
                                 ("again", "verified", lambda: os.replace(moved, mark["marker"])),
                                 ("that something is mounted over", "unverifiable", lambda: setattr(v, "mounts", {**ok, mark["marker"]: 7})),
                                 ("with nothing over it", "verified", lambda: setattr(v, "mounts", ok))):
        change()
        expect(f"marker {label}", ops.volume_state(cache, home, mark, v)[0] == state, ops.volume_state(cache, home, mark, v))
    v.ids = sys_
    expect("with an identifier no marker is needed", ops.volume_record(cache, home, v, marker=True)["method"] == "system")


def _volume_tests(tmp: Path, expect, refused, est, quote, go, cli, repo) -> None:
    """External volumes. Simulated: a stand-in gives devices and identifiers to ordinary folders, in this process only. No disk is
    mounted, unmounted or unplugged; the platform's real query is exercised by artifact_ops.py's self-test."""
    ops, MIB = module("artifact_ops"), 1 << 20

    class Fake(ops.Volumes):
        def __init__(self, parent):
            self.parents, self.mounts, self.ids, self.hook = (str(parent),), {}, {1: "volume:sys"}, None

        def device(self, path):
            os.lstat(path)
            if self.hook:
                self.hook()
            held = [m for m in self.mounts if str(path) == m or str(path).startswith(m + "/")]
            return self.mounts[max(held, key=len)] if held else 1

        def mount(self, path):
            self.device(path)
            at = max((m for m in self.mounts if f"{path}/".startswith(m + "/")), default="/")
            return at, at, "/"

        def identify(self, path):
            found = self.ids.get(self.device(path))
            if not found:
                raise ops.Unmeasurable("simulated: no identifier")
            return found

    def world(name: str, limits=None, register: bool = True):
        top = tmp / f"vol-{name}"
        (top / "mnt" / "Disk" / "cache").mkdir(parents=True)
        root, disk = repo(top, "repo"), top / "mnt" / "Disk"
        (root / "README").write_text("x")
        fake = Fake(top / "mnt")
        fake.mounts[str(disk)], fake.ids[7] = 7, "volume:disk"
        led = Ledger(root, "t")
        led.volumes = fake
        proj = Project(root)
        proj.volumes = fake
        project_init(proj, name)
        project_registers(proj, [])
        if register:
            project_root(proj, [disk / "cache", root])
        values = {"operation_growth_gib": 64 * MIB / GIB, "retained_gib": 1, "min_free_gib": 0.0001} if limits is None else limits
        if values:
            project_limit(proj, values, None)
        return root, disk, fake, led, proj
    small = {**est("storage_gib", 0, 8 * MIB / GIB)}

    def start(led, disk, code="pass", op="o", out=None, **kw):
        kw = {"estimate": small, "basis": "pilot", "write": [disk / "cache"], **kw}
        return go(led, code, op_id=op, out=(out if out is not None else []).append, **kw)

    early: list = []

    def never(*_):
        early.append(1)
        raise ops.Unmeasurable("asked before the volume was established")

    def settles(led, op, *words) -> str:
        try:
            return settle(led, op, *words)
        except SystemExit as e:
            return str(e.code)

    # Verified, and each way of not being so: refused before anything is measured, reserved, created or started
    root, disk, fake, led, proj = world("states")
    place = {x["path"]: x["volume"] for x in proj.load()["storage"]["locations"]}
    expect("volume: external and local are told apart", place[str(disk / "cache")]["id"] == "volume:disk" and place[str(root)] == {"place": "local"}, place)
    expect("volume: verified runs", start(led, disk, f"open({str(disk / 'cache' / 'a')!r}, 'wb').write(b'x' * 4096)") == 0 and
           find_op(led.load(), "o")["resource_verdict"] == "within", led.load()["operations"])
    expect("volume: a child that is not there yet", start(led, disk, f"import os; os.mkdir({str(disk / 'cache' / 'new')!r})", "child",
                                                         write=[disk / "cache" / "new"]) == 0)
    touched = str(disk.parent.parent / "started")

    def refuses(label: str, why: str, **kw) -> None:
        before, out = (led.path.read_bytes(), proj.path.read_bytes()), []
        scratch = os.listdir(root / ".agent-state" / "scratch") if (root / ".agent-state" / "scratch").exists() else None
        code = start(led, disk, f"open({touched!r}, 'w')", "no", out, measure=never, free=never, **kw)
        expect(f"volume: {label}: refused, nothing measured", code == 1 and any(why in x for x in out) and not early, (code, out, early))
        after = os.listdir(root / ".agent-state" / "scratch") if (root / ".agent-state" / "scratch").exists() else None
        expect(f"volume: {label}: nothing recorded, reserved, created or started", before == (led.path.read_bytes(), proj.path.read_bytes())
               and not os.path.exists(touched) and scratch == after)
        pdata = proj.load()
        try:
            expect(f"volume: {label}: occupancy", False, occupancy(proj, pdata, never))
        except ops.Unmeasurable as e:
            expect(f"volume: {label}: occupancy is unknown, not empty", why in str(e), e)
        early.clear()
        verdict, lines = project_lines(proj, measure=never)
        expect(f"volume: {label}: status says unknown", verdict == "unknown" and "UNKNOWN" in lines[0] and why in lines[0], lines)
    fake.mounts = {}
    refuses("an ordinary folder at the mount point", "ordinary folder")
    refuses("with scratch", "ordinary folder", scratch=True)
    fake.mounts = {str(disk): 7, str(disk / "cache"): 7}
    refuses("the same device mounted inside", "inside it")
    fake.mounts = {str(disk): 7}
    fake.mount = lambda path: (_ for _ in ()).throw(ops.Unmeasurable("simulated: no topology"))
    refuses("no mount topology", "no topology")
    refused("volume: nothing is registered without it", lambda: project_root(proj, [disk / "cache"], reference=quote()), "no topology")
    del fake.mount
    fake.ids[7] = "volume:another"
    refuses("another volume there", "another volume")
    del fake.ids[7]
    refuses("no identifier", "no identifier")
    fake.ids[7] = "volume:disk"
    os.rename(disk, str(disk) + "-gone")
    refuses("the mount point is gone", "not there")
    os.rename(str(disk) + "-gone", disk)
    os.rename(disk / "cache", disk / "real")
    os.symlink(tmp, disk / "cache")
    out: list = []
    expect("volume: a path that became a symlink", start(led, disk, "pass", "no", out) == 1 and "not under its recorded mount" in str(out), out)
    os.remove(disk / "cache")
    os.symlink(root, disk / "cache")                                # into another registered location, on the checkout's volume
    out = []
    expect("volume: or leads to another registered location", start(led, disk, "pass", "no", out) == 1 and
           "not under its recorded mount" in str(out), out)
    os.remove(disk / "cache")
    os.rename(disk / "real", disk / "cache")
    expect("volume: verified again runs", start(led, disk, "pass", "again") == 0)
    (root / "out").mkdir()
    os.symlink(root / "out", root / "alias")
    expect("volume: a local alias on the same volume still works", start(led, disk, "pass", "alias", write=[root / "alias"]) == 0)
    asked: list = []
    start(led, disk, "pass", "free", free=lambda p: asked.append(str(p)) or ops.free_bytes(p))
    expect("volume: free space is read on the location itself", asked and all(x.startswith(str(disk / "cache")) for x in asked), asked)
    fake.mounts = {}
    expect("volume: reused measurements do not hide it", start(led, disk, "pass", "reuse") == 1)
    fake.mounts = {str(disk): 7}

    # Lost, replaced or unverifiable while it runs, and only then
    def flips(label: str, change, why: str, limits=None) -> None:
        root, disk, fake, led, proj = world(label, limits)
        kept, out = disk / "cache" / "partial", []

        def hook():
            if kept.exists():
                change(fake, disk)
        code = f"import time; open({str(kept)!r}, 'w').write('x'); time.sleep(6)"
        expect(f"volume: {label}: the twin", start(led, disk, "import time; time.sleep(0.4)", "twin") == 0)
        fake.hook = hook
        t0 = time.monotonic()
        code = start(led, disk, code, "lost", out)
        op, mirror = find_op(led.load(), "lost"), find_op(proj.load(), "t/lost")
        expect(f"volume: {label}: stopped for it", code == 125 and op["stop_reason"].startswith("volume lost") and why in op["stop_reason"]
               and time.monotonic() - t0 < 4, (code, op.get("stop_reason")))
        expect(f"volume: {label}: never within, nothing invented", op["resource_verdict"] == "unknown" and op["status"] == "stopped" and
               op["storage"]["end"] is None and op["actual"]["storage_gib"] is None and
               all(v["free_end"] is None for v in op["storage"].get("volumes", [])), op)
        expect(f"volume: {label}: one start, output where it was", kept.read_text() == "x" and len([o for o in led.load()["operations"] if o["id"] == "lost"]) == 1
               and any("neither measured nor known to be preserved" in x for x in out), out)
        expect(f"volume: {label}: status names it", any("volume is" in x and "settle" in x for x in status(led)[1]))
        expect(f"volume: {label}: the reservation stays", holding(mirror) and (reserved_bytes(proj.load()) == 8 * MIB), mirror)
        refused(f"volume: {label}: not settled while it is lost", lambda: settle(led, "lost"), why)
        fake.hook, fake.mounts, fake.ids = None, {str(disk): 7}, {1: "volume:sys", 7: "volume:disk"}
        if label == "unmounted":
            fake.mounts = {}
            expect(f"volume: {label}: the owner may settle it", "recorded result is kept" in settles(led, "lost", quote()))
            fake.mounts = {str(disk): 7}
        else:
            expect(f"volume: {label}: settled once verified again", "recorded result is kept" in settles(led, "lost"))
        expect(f"volume: {label}: released, still unknown", reserved_bytes(proj.load()) == 0 and find_op(led.load(), "lost")["actual"]["storage_gib"] is None)
    flips("unmounted", lambda f, d: f.mounts.clear(), "ordinary folder")
    flips("replaced", lambda f, d: f.ids.update({7: "volume:another"}), "another volume")
    flips("unreadable", lambda f, d: f.ids.pop(7, None), "no identifier")
    flips("unlimited", lambda f, d: f.mounts.clear(), "ordinary folder", {})

    # Lost only before the final look: the command's own success is not enough
    root, disk, fake, led, proj = world("final")
    flag, out = disk / "cache" / "flag", []
    fake.hook = lambda: fake.mounts.clear() if flag.exists() else None
    late, real = [], ops.measure
    code = start(led, disk, f"open({str(flag)!r}, 'w')", "end", out, measure=lambda x: (late.append(1) if flag.exists() else None) or real(x))
    op = find_op(led.load(), "end")
    expect("volume: final: a successful command is not qualified", code == 125 and op["status"] == "failed" and op["exit_code"] == 0 and
           op["resource_verdict"] == "unknown" and "volume_lost" in op and op["storage"]["end"] is None and not late, (op, late))
    expect("volume: final: it keeps its reservation", reserved_bytes(proj.load()) == 8 * MIB)
    fake.hook, fake.mounts = None, {str(disk): 7}
    settles(led, "end")
    expect("volume: final: the twin", start(led, disk, "pass", "ok") == 0)
    flag.unlink()

    def vanishing(paths):                                           # it goes while it is being measured for the last time
        m = real(paths)
        if flag.exists():
            fake.mounts.clear()
        return m
    code = start(led, disk, f"open({str(flag)!r}, 'w')", "during", measure=vanishing)
    op = find_op(led.load(), "during")
    expect("volume: final: gone while measured is unknown", code == 125 and op["storage"]["end"] is None and "volume_lost" in op, (code, op))
    fake.mounts = {str(disk): 7}
    settles(led, "during")

    # Replaced while free space is read, the last reading of each sequence: final, preflight, and while it runs
    def reads(value=None, when=lambda: flag.exists()):
        def free(path):
            found = ops.free_bytes(path) if value is None else value
            if when():
                fake.ids[7] = "volume:another"
            return found
        return free
    flag.unlink()
    out = []
    code = start(led, disk, f"open({str(flag)!r}, 'w')", "space", out, free=reads())
    op = find_op(led.load(), "space")
    expect("volume: final: replaced while free space is read", code == 125 and op["status"] == "failed" and op["resource_verdict"] == "unknown" and
           "another volume" in op["volume_lost"] and any("volume is wrong" in x for x in out), op)
    expect("volume: final: the command's own success is kept apart", op["exit_code"] == 0 and "another volume" in op["stop_reason"], op)
    expect("volume: final: no reading of that sequence is kept", op["storage"]["end"] is None and op["storage"]["logical_end"] is None and
           op["actual"]["storage_gib"] is None and [v["free_end"] for v in op["storage"]["volumes"]] == [None], op["storage"])
    expect("volume: final: and it keeps its reservation", reserved_bytes(proj.load()) == 8 * MIB)
    fake.ids[7] = "volume:disk"
    settles(led, "space")
    flag.unlink()
    expect("volume: final: the same reads, the same volume", start(led, disk, f"open({str(flag)!r}, 'w')", "same", free=reads(when=lambda: False)) == 0
           and find_op(led.load(), "same")["resource_verdict"] == "within" and find_op(led.load(), "same")["storage"]["volumes"][0]["free_end"] > 0)
    for label, replaced, want in (("replaced", True, 1), ("the twin", False, 4)):        # no headroom, on which volume?
        expect(f"volume: preflight: free space of another is not judged, {label}", start(led, disk, "pass", "none", free=reads(0, lambda: replaced)) == want)
        fake.ids[7] = "volume:disk"
    measured: list = []

    def counted(paths):
        measured.append(1)
        return real(paths)
    fresh = proj.load()
    fresh["storage"].pop("observed", None)
    proj.save(fresh)
    before = led.path.read_bytes()
    code = start(led, disk, "pass", "first", measure=counted, free=reads(when=lambda: len(measured) == 3))     # the monitor's first reading
    expect("volume: preflight: replaced at the last reading before the start", code == 1 and before == led.path.read_bytes(), code)
    fake.ids[7] = "volume:disk"
    expect("volume: preflight: the twin", start(led, disk, "pass", "first", measure=counted, free=reads(when=lambda: False)) == 0)

    def swollen(replaced):
        def measure(paths):
            m = real(paths)
            if flag.exists():
                m["allocated"] += 512 * MIB
                fake.ids[7] = "volume:another" if replaced else "volume:disk"
            return m
        return measure
    for n, (label, kw, replaced, why, judged) in enumerate((
            ("free space of another", {"free": reads(0)}, True, "volume lost", "unknown"),
            ("no free space", {"free": lambda p: 0 if flag.exists() else 1 << 40}, False, "headroom", "violated"),
            ("the size of another", {"measure": swollen(True)}, True, "volume lost", "unknown"),
            ("growth", {"measure": swollen(False)}, False, "operation_growth", "violated"))):
        flag.unlink(missing_ok=True)
        if "free" in kw and replaced:
            kw = {"free": lambda p, f=kw["free"]: f(p) if flag.exists() else 1 << 40}
        code = start(led, disk, f"import time; open({str(flag)!r}, 'w'); time.sleep(5)", f"look-{n}", **kw)
        op = find_op(led.load(), f"look-{n}")
        expect(f"volume: a look: {label}", code == 125 and op["stop_reason"].startswith(why) and op["resource_verdict"] == judged, (code, op))
        expect(f"volume: a look: {label}: what it read is kept only if it was this volume's",
               ("limit" not in op["storage"]) == replaced and (op["storage"]["end"] is None) == replaced and
               (op["storage"]["volumes"][0]["free_min"] == 0) == (why == "headroom"), op["storage"])
        fake.ids[7] = "volume:disk"
        if replaced:
            settles(led, f"look-{n}")
    expect("volume: a look: nothing is held any more", reserved_bytes(proj.load()) == 0)
    flag.unlink()

    # A reservation is bound to the volumes its operation began on, not to what is registered there later
    def loses(name: str):
        root, disk, fake, led, proj = world(name)
        kept = disk / "cache" / "partial"
        fake.hook = lambda: fake.mounts.clear() if kept.exists() else None
        start(led, disk, f"import time; open({str(kept)!r}, 'w'); time.sleep(6)", "lost")
        fake.hook, fake.mounts = None, {str(disk): 7}
        fake.ids[7] = "volume:B"
        project_root(proj, [disk / "cache"], reference=quote())     # B, at the same path, with the owner's words for that
        return root, disk, fake, led, proj
    root, disk, fake, led, proj = loses("original")
    before = dict(find_op(led.load(), "lost"))
    expect("volume: an operation keeps what it began on", {x["path"]: x["volume"].get("id") for x in before["guarded"]} == {str(disk / "cache"): "volume:disk"} and
           find_op(proj.load(), "t/lost")["guarded"] == before["guarded"], before.get("guarded"))
    expect("volume: what replaced it runs", start(led, disk, "pass", "b", out=(out := []), estimate=est("storage_gib", 0, 0)) == 0, out)
    refused("volume: what replaced it settles nothing", lambda: settle(led, "lost"), "another volume")
    expect("volume: the failure stays as it was, and held", find_op(led.load(), "lost") == before and reserved_bytes(proj.load()) == 8 * MIB)
    fake.ids[7] = "volume:disk"
    expect("volume: the original one settles it", "recorded result is kept" in settles(led, "lost") and reserved_bytes(proj.load()) == 0)
    after = find_op(led.load(), "lost")
    expect("volume: nothing of the failure is rewritten", {k: v for k, v in after.items() if k != "settled"} == before and
           after["settled"]["basis"] == "volume: verified again", after)
    root, disk, fake, led, proj = loses("words")
    data = led.load()
    live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    pi = module("process_identity")
    find_op(data, "lost").update(process_group="alive", job={**find_op(data, "lost")["job"], "pid": live.pid, "process_start": pi.process_start(live.pid)})
    led.save(data)
    refused("volume: a live process is not settled", lambda: settle(led, "lost", quote()), "is live")
    live.kill()
    live.wait()
    refused("volume: nor is another volume", lambda: settle(led, "lost"), "another volume")
    expect("volume: the owner's words settle it", "recorded result is kept" in settles(led, "lost", quote()) and
           "settled by the owner" in find_op(led.load(), "lost")["settled"]["basis"] and reserved_bytes(proj.load()) == 0)
    root, disk, fake, led, proj = loses("before")                   # recorded before operations kept what they began on
    for x, ident in ((led, "lost"), (proj, "t/lost")):
        data = x.load()
        del find_op(data, ident)["guarded"]
        x.save(data)
    fake.ids[7] = "volume:disk"
    project_root(proj, [disk / "cache"], reference=quote())
    refused("volume: an earlier record is not completed by guessing", lambda: settle(led, "lost"), "were not recorded")
    expect("volume: it is readable, unchanged, and the owner settles it", any("lost" in x for x in status(led)[1]) and "guarded" not in find_op(led.load(), "lost")
           and "recorded result is kept" in settles(led, "lost", quote()))
    root, disk, fake, led, proj = world("interrupted")              # its executor died: nobody saw what became of the volume
    start(led, disk, "pass", "dead")
    for x, ident in ((led, "dead"), (proj, "t/dead")):
        data = x.load()
        op = find_op(data, ident)
        for k in set(op) - {"id", "what", "started", "estimate", "executor", "job", "storage", "guarded", "reserved_bytes"}:
            del op[k]
        op.update(status="running", actual={}, executor=find_op(led.load(), "dead")["job"])
        x.save(data)
    fake.ids[7] = "volume:B"
    refused("volume: an interrupted one is bound to it too", lambda: settle(led, "dead"), "another volume")
    fake.ids[7] = "volume:disk"
    expect("volume: the twin", "consumed is unknown" in settles(led, "dead") and reserved_bytes(proj.load()) == 0)

    # Lost between the reservation and the start: nothing is started, and the reservation stays
    root, disk, fake, led, proj = world("late")
    fake.hook = lambda: fake.mounts.clear() if proj.path.exists() and '"t/late"' in proj.path.read_text() else None
    code = start(led, disk, f"open({str(disk / 'cache' / 'x')!r}, 'w')", "late")
    op = find_op(led.load(), "late")
    expect("volume: late: not started", code == 125 and not (disk / "cache" / "x").exists() and op["status"] == "stopped" and "job" not in op
           and op["process_group"] == "empty" and reserved_bytes(proj.load()) == 8 * MIB, op)
    fake.hook, fake.mounts = None, {str(disk): 7}
    expect("volume: late: settled once verified", "recorded result is kept" in settles(led, "late") and
           find_op(led.load(), "late")["settled"]["basis"] == "volume: verified again")

    # Without limits a registered location is guarded too, and an unregistered one is not measured where nothing is mounted
    root, disk, fake, led, proj = world("nolimits", {})
    expect("volume: no limits, verified", start(led, disk, "pass", "a") == 0)
    fake.mounts = {}
    expect("volume: no limits, not mounted", start(led, disk, "pass", "b") == 1)
    plain = Ledger(repo(disk.parent.parent, "plain"), "p")
    plain.volumes = fake
    ran, alias, elsewhere = disk.parent.parent / "ran", disk.parent.parent / "alias", disk.parent.parent / "elsewhere"
    os.symlink(disk / "cache", alias)
    elsewhere.mkdir()
    for n, (where, word) in enumerate(((disk / "cache", "registered nowhere"), (disk / "new" / "child", "not there yet"), (alias, "through a link"))):
        out = []
        code = start(plain, disk, f"open({str(ran)!r}, 'w')", f"c{n}", out, write=[elsewhere, where], measure=never)
        expect(f"volume: declared, nothing mounted, {word}: refused", code == 1 and "nothing is mounted there" in str(out) and not ran.exists() and
               not early and plain.load()["operations"] == [], (code, out))
    expect("volume: declared, nothing mounted, under a project without limits: refused", start(led, disk, f"open({str(ran)!r}, 'w')", "c", write=[disk / "other"]) == 1
           and not ran.exists())
    expect("volume: an ordinary undeclared run is not asked", start(plain, disk, "pass", "e", write=[], estimate=None) == 0)
    expect("volume: an ordinary declared one is measured", start(plain, disk, f"open({str(elsewhere / 'x')!r}, 'w').write('x')", "f", write=[elsewhere]) == 0 and
           find_op(plain.load(), "f")["actual"]["storage_gib"] is not None)
    fake.mount = lambda path: (_ for _ in ()).throw(ops.Unmeasurable("simulated: no topology"))
    expect("volume: not known to be missing: unconstrained, not measured", start(plain, disk, "pass", "g") == 0 and find_op(plain.load(), "g")["actual"]["storage_gib"] is None
           and find_op(plain.load(), "g")["storage"]["baseline"] is None, plain.load()["operations"])
    del fake.mount
    fake.mounts = {str(disk): 7}
    expect("volume: unregistered, mounted: measured", start(plain, disk, "pass", "d") == 0 and find_op(plain.load(), "d")["actual"]["storage_gib"] == 0)

    # A registered location is checked as it was registered: where it leads now is no evidence, on the same volume either
    root, disk, fake, led, proj = world("redirected", {})
    (root / "out").mkdir()
    (root / "other").mkdir()
    for record in (True, False):                                    # with its identity, and as it was recorded before identities
        project_root(proj, [root / "out"])
        if not record:
            data = proj.load()
            data["storage"]["locations"] = [x for x in data["storage"]["locations"] if x["path"] != str(root / "out")]
            proj.save(data)
        os.rename(root / "out", root / "kept")
        os.symlink(root / "other", root / "out")
        out = []
        for where in (root / "out", root / "out" / "child"):
            expect(f"volume: redirected ({record}): refused", start(led, disk, f"open({touched!r}, 'w')", "no", out, write=[where]) == 1 and
                   "through a symlink" in str(out) and not os.path.exists(touched), out)
        os.remove(root / "out")
        os.rename(root / "kept", root / "out")
        expect(f"volume: redirected ({record}): the twin", start(led, disk, "pass", f"ok-{record}", write=[root / "out"]) == 0)

    # Earlier records: readable, never rewritten by themselves; local ones work, external ones refuse until registered
    root, disk, fake, led, proj = world("old", register=False)
    beside = disk.parent.parent / "beside"
    beside.mkdir()
    data = proj.load()
    data["storage"]["roots"] = [str(root), str(beside)]
    proj.save(data)
    expect("volume: an earlier local record works", start(led, disk, "pass", "a", write=[beside]) == 0 and "locations" not in proj.load()["storage"])
    data = proj.load()
    data["storage"]["roots"].append(str(disk / "cache"))
    data["storage"].pop("observed", None)
    proj.save(data)
    out = []
    expect("volume: an earlier external record refuses", start(led, disk, "pass", "b", out) == 1 and "no identity was recorded" in str(out), out)
    refused("volume: its identity needs the owner", lambda: project_root(proj, [disk / "cache"]), "needs-authorization")
    expect("volume: a refused registration changes nothing", "locations" not in proj.load()["storage"])
    project_root(proj, [disk / "cache"], reference=quote())
    expect("volume: registered again it runs", start(led, disk, "pass", "c") == 0)
    fake.ids[7] = "volume:another"
    refused("volume: another disk does not take its place", lambda: project_root(proj, [disk / "cache"]), "needs-authorization")
    fake.ids[7] = "volume:disk"
    project_root(proj, [beside])
    expect("volume: a local one is recorded freely", {"path": str(beside), "volume": {"place": "local"}} in proj.load()["storage"]["locations"])
    fake.mounts = {}
    refused("volume: a folder of an unmounted volume is not registered", lambda: project_root(proj, [disk / "cache"], reference=quote()), "ordinary folder")

    # A marker where the system gives no identifier, only with the owner's words
    root, disk, fake, led, proj = world("marker", register=False)
    del fake.ids[7]
    refused("volume: no identifier", lambda: project_root(proj, [disk / "cache"]), "unverifiable")
    refused("volume: a marker needs the owner", lambda: project_root(proj, [disk / "cache"], marker=True), "needs-authorization")
    expect("volume: and nothing was written", os.listdir(disk / "cache") == [])
    project_root(proj, [disk / "cache"], marker=True, reference=quote())
    expect("volume: with a marker it runs", start(led, disk, "pass", "a") == 0 and proj.load()["storage"]["locations"][0]["volume"]["method"] == "marker")
    fake.mounts = {}
    expect("volume: a marker without its mount does not", start(led, disk, "pass", "b") == 1)

    # Workspaces, scratch and removal
    root, disk, fake, led, proj = world("spaces")
    wid = workspace_add(proj, led, disk / "cache", "cache", "disposable", state="retained")
    fake.mounts = {}
    w = next(x for x in proj.load()["workspaces"] if x["id"] == wid)
    expect("volume: a workspace on it is not eligible", "ordinary folder" in str(cleanup_blockers(proj, proj.load(), w)))
    data = proj.load()
    data["workspaces"][0].update(state="cleanup-failed", outcome="interrupted")
    proj.save(data)
    os.rename(disk, str(disk) + "-gone")
    done, text = cleanup(proj, wid, quote())
    expect("volume: what is not mounted is not already gone", not done and "absent" in text and proj.load()["workspaces"][0]["state"] == "cleanup-failed", text)
    os.rename(str(disk) + "-gone", disk)
    fake.mounts = {str(disk): 7}
    (root / ".agent-state" / "scratch").mkdir(exist_ok=True)
    fake.mounts[str(root / ".agent-state" / "scratch")] = 9
    out = []
    data = proj.load()
    data["workspaces"] = []
    proj.save(data)
    code = start(led, disk, "pass", "s", out, scratch=True)
    expect("volume: scratch on another volume refuses, before it is created", code == 1 and "another volume" in str(out) and
           os.listdir(root / ".agent-state" / "scratch") == [], (code, out))
    del fake.mounts[str(root / ".agent-state" / "scratch")]
    expect("volume: scratch in the checkout runs", start(led, disk, "pass", "s2", scratch=True) == 0)
    w = proj.load()["workspaces"][-1]
    fake.mounts[w["path"]] = 9
    done, text = cleanup(proj, w["id"], quote(), use=lambda p: (True, "CLEAR"))
    expect("volume: scratch that something is mounted over is not removed", not done and "another volume" in text and Path(w["path"]).exists(), text)
    fake.mounts[w["path"]] = 1
    done, text = cleanup(proj, w["id"], quote(), use=lambda p: (True, "CLEAR"))
    expect("volume: nor one with the same device mounted over it", not done and "another volume" in text and Path(w["path"]).exists(), text)
    del fake.mounts[w["path"]]
    for record in ("with its place", "earlier"):                    # an interrupted removal whose folder was redirected, into the checkout
        data = proj.load()
        data["workspaces"][-1].update(state="cleanup-failed", outcome="interrupted")
        if record == "earlier":
            del data["workspaces"][-1]["volume"]
        proj.save(data)
        base, moved = root / ".agent-state" / "scratch", root / ".agent-state" / "moved"
        os.rename(base, moved)
        (root / "empty").mkdir(exist_ok=True)
        os.symlink(root / "empty", base)
        done, text = cleanup(proj, w["id"], quote(), use=lambda p: (True, "CLEAR"))
        expect(f"volume: redirected is not already gone, {record}", not done and "through a symlink" in text and proj.load()["workspaces"][-1]["state"] == "cleanup-failed"
               and (moved / w["id"]).exists(), text)
        expect(f"volume: nor eligible, {record}", "through a symlink" in str(cleanup_blockers(proj, proj.load(), proj.load()["workspaces"][-1])))
        os.remove(base)
        os.rename(moved, base)
    expect("volume: the twin is removed", cleanup(proj, w["id"], quote(), use=lambda p: (True, "CLEAR"))[0] and not Path(w["path"]).exists())
    data = proj.load()
    data["workspaces"][-1].update(state="cleanup-failed")
    proj.save(data)
    expect("volume: really gone is already gone", cleanup(proj, w["id"], quote()) == (True, proj.load()["workspaces"][-1]["outcome"]) and
           proj.load()["workspaces"][-1]["state"] == "removed")

    # The real command line, on this machine's own volume
    r = cli(root, "project", "root", str(root))
    expect("volume: the command line registers a local root", "error" not in r.stderr and any(x["path"] == str(root) and x["volume"]["place"] == "local"
                                                                                            for x in proj.load()["storage"]["locations"]), r.stderr)


def _shared_tests(tmp: Path, expect, refused, est, quote, go, cli, repo) -> None:
    """Shared locations: synthetic folders and files of a few MiB, two checkouts, and the stand-in for volumes. No real cache is read."""
    ops, MIB = module("artifact_ops"), 1 << 20

    class Fake(ops.Volumes):
        def __init__(self, disk):
            self.parents, self.disk, self.ident, self.mounted = (os.path.dirname(disk),), disk, "volume:disk", True
            self.others, self.going, self.unasked = set(), set(), set()      # other mounts; entries that go when asked for; that cannot be asked for

        def mount(self, path, follow=True):
            path = os.fspath(path)
            if path in self.going:
                os.remove(path)
            try:
                os.lstat(path)
            except OSError as e:                                    # as the real one says it
                raise ops.Unmeasurable(f"where {path} is mounted cannot be established: {e}") from None
            if path in self.unasked:
                raise ops.Unmeasurable(f"where {path} is mounted cannot be established")
            some = self.others | ({self.disk} if self.mounted else set())
            at = max((x for x in some if f"{path}/".startswith(x + "/")), key=len, default="/")
            return at, at, "/"

        def identify(self, path):
            return self.ident

    def put(path, mib, name=None):
        path = path / (name or secrets.token_hex(4))
        with open(path, "wb") as f:
            f.write(os.urandom(int(mib * MIB)))
            os.fsync(f.fileno())
        return path

    def world(name: str, limits=None, where=None, register=True):
        top = tmp / f"shared-{name}"
        (top / "mnt" / "Disk" / "cache").mkdir(parents=True)
        root, cache = repo(top, "repo"), where or top / "cache"
        cache.mkdir(exist_ok=True)
        (root / "out").mkdir()
        led, proj = Ledger(root, "t"), Project(root)
        led.volumes = proj.volumes = Fake(str(top / "mnt" / "Disk"))
        project_init(proj, name)
        project_registers(proj, [])
        project_root(proj, [root])
        if register:
            put(cache, 3)
            project_shared(proj, cache, quote())
        if limits != {}:
            project_limit(proj, limits or {"operation_growth_gib": 64 * MIB / GIB, "retained_gib": 1}, None)
        return root, cache, led, proj

    def check(label: str, ok: bool, detail="") -> None:
        expect("shared: " + label, ok, detail)

    def no(label: str, fn, why: str) -> None:
        refused("shared: " + label, fn, why)

    def need(mib: float) -> dict:
        return est("storage_gib", 0, mib * MIB / GIB)

    def rec(proj, n=0) -> dict:
        return proj.load()["storage"]["shared"][n]

    def mib(value):
        return None if value is None else round(value / MIB, 1)

    def counts(proj, n=0) -> tuple:
        s = rec(proj, n)
        return mib(s["charged"]), mib(s["unattributed"]), mib(s["shrunk"])

    def grows(path, n) -> str:
        return f"import os; f = open({str(path)!r}, 'wb'); f.write(os.urandom({int(n * MIB)})); f.flush(); os.fsync(f.fileno())"

    def start(led, where, code="pass", op="o", out=None, **kw):
        kw = {"estimate": need(32), "basis": "pilot", "write": where if isinstance(where, list) else [where], **kw}
        return go(led, code, op_id=op, out=(out if out is not None else []).append, **kw)

    def seen(led, op, n=0) -> dict:
        return find_op(led.load(), op)["storage"]["shared"][n]

    def settled(led, op, *words) -> str:
        try:
            return settle(led, op, *words)
        except SystemExit as e:
            return str(e.code)

    def blind(path):
        def measure(paths, **kw):
            if any(str(p) == str(path) for p in paths):
                raise ops.Unmeasurable("simulated: unreadable")
            return ops.measure(paths, **kw)
        return measure

    def tried(fn) -> str:
        try:
            return str(fn())
        except (SystemExit, Exception) as e:  # noqa: BLE001
            return repr(e)

    def at_once(led, where, during, op="a", code="pass", hold=0, **kw):
        """An operation that runs until `during` has been done while it is at work, and then `hold` seconds, unless it ends before."""
        ready, done, got = led.root.parent / f"{op}-ready", led.root.parent / f"{op}-done", []
        wait = f"import os, time\n{code}\nopen({str(ready)!r}, 'w')\nwhile not os.path.exists({str(done)!r}): time.sleep(0.02)"
        t = threading.Thread(target=lambda: got.append(start(led, where, wait, op, **kw)))
        t.start()
        while not ready.exists() and t.is_alive():
            time.sleep(0.02)
        during()
        t.join(hold)
        done.write_text("")
        t.join()
        return got[0]

    # Registration: the owner's, a baseline charged to nobody, one entry whatever its name, and one accounting per path
    root, cache, led, proj = world("register", register=False)
    put(cache, 3)
    no("registering is the owner's", lambda: project_shared(proj, cache, None), "needs-authorization")
    check("a refusal registers nothing", "shared" not in proj.load()["storage"])
    project_shared(proj, cache, quote(), role="dependencies", storage_class="6-dependency")
    s, st = rec(proj), os.lstat(cache)
    check("baseline, identity and words are kept", (mib(s["baseline"]), counts(proj), s["dev"], s["ino"], s["volume"], s["authorization"]["quote"], s["role"]) ==
           (3.0, (0, 0, 0), st.st_dev, st.st_ino, {"place": "local"}, "yes", "dependencies"), s)
    check("the record is private", (proj.path.stat().st_mode & 0o077) == 0 and (root / ".agent-state" / ".gitignore").read_text() == "*\n")
    os.symlink(cache, root.parent / "alias")
    put(cache, 1)
    before = rec(proj)
    texts = [tried(lambda n=name: project_shared(proj, n, quote())) for name in (cache, root.parent / "alias")]
    check("registering it again changes nothing", all("already registered" in x for x in texts) and rec(proj) == before, texts)
    real_stat = os.stat
    other = root.parent / "second-mount"                            # another name with the same identity, as a second mount gives
    other.mkdir()
    os.stat = lambda p, *a, **k: real_stat(cache if str(p) == str(other) else p, *a, **k)
    try:
        text = project_shared(proj, other, quote())
        no("nor is one private under another name", lambda: project_root(proj, [other], reference=quote()), "one accounting")
    finally:
        os.stat = real_stat
    check("a second name is the same entry, unchanged", "another name" in text and len(proj.load()["storage"]["shared"]) == 1 and rec(proj) == before, text)
    (cache / "mine").mkdir()
    no("no private root in it", lambda: project_root(proj, [cache / "mine"]), "one accounting")
    no("no workspace in it", lambda: workspace_add(proj, led, cache / "mine", "x", "reference"), "one accounting")
    (root.parent / "big" / "mine").mkdir(parents=True)
    project_root(proj, [root.parent / "big" / "mine"])
    no("nor around a private one", lambda: project_shared(proj, root.parent / "big", quote()), "one accounting")
    no("nor around the checkout", lambda: project_shared(proj, root.parent, quote()), "checkout")
    no("nor the tool's own state", lambda: project_shared(proj, root / ".agent-state", quote()), "checkout")
    (root.parent / "beside").mkdir()
    check("the twin, beside both", "baseline" in project_shared(proj, root.parent / "beside", quote()))
    no("a charge is not set by registering", lambda: project_shared(proj, cache, quote(), charge=0), "--rebase")
    entries = sorted(os.listdir(cache))
    status(led)
    check("nothing there is touched", sorted(os.listdir(cache)) == entries)

    # Private occupancy is without it, nested ones are carved out of one another, and a hard link is in both and added nowhere
    root, cache, led, proj = world("carve", register=False)
    inside, put_ = root / "deps", put(root / "out", 2, "a")
    (inside / "nested").mkdir(parents=True)
    put(inside, 4)
    put(inside / "nested", 5)
    whole = occupancy(proj, proj.load(), ops.measure)["retained"]
    project_shared(proj, inside, quote())
    check("in a private root, left out of it", mib(whole - occupancy(proj, proj.load(), ops.measure)["retained"]) == 9.0)
    put(inside, 1)
    project_shared(proj, inside / "nested", quote())
    check("nested, carved out of the outer one", (mib(rec(proj)["last"]["allocated"]), mib(rec(proj, 1)["baseline"])) == (5.0, 5.0) and
           counts(proj) == (0, 1.0, 0), proj.load()["storage"]["shared"])
    private = occupancy(proj, proj.load(), ops.measure, fresh=True)["retained"]
    os.link(put_, inside / "linked")
    check("writing in the inner one declares only it", start(led, inside / "nested" / "x", "pass", "n") == 0 and
           [x["path"] for x in find_op(led.load(), "n")["storage"]["shared"]] == [str(inside / "nested")])
    code = start(led, root, grows(inside / "nested" / "y", 2), "r")
    op = find_op(led.load(), "r")["storage"]
    check("writing around them declares what they hold", [x["path"] for x in op.get("shared", [])] == [str(inside), str(inside / "nested")], op)
    check("writing around them declares both", code == 0 and [x["path"] for x in op["shared"]] == [str(inside), str(inside / "nested")] and
           [mib(x["increase"]) for x in op["shared"]] == [0, 2.0] and mib(op["end"] - op["baseline"]) == 0 and mib(op["combined_growth"]) == 2.0, op)
    check("a hard link is in both figures", mib(rec(proj)["last"]["allocated"]) == 7.0 and abs(occupancy(proj, proj.load(), ops.measure, fresh=True)["retained"] - private) < MIB / 4)
    _, lines = project_lines(proj)
    check("which is said of each", "hard links may be in a shared figure too" in lines[0] and any("several hard links" in x for x in op["limitations"]), lines)
    code = start(led, [root / "out", inside], f"import os; {grows(root / 'out' / 'b', 6)}; os.link({str(root / 'out' / 'b')!r}, {str(inside / 'b')!r})", "link",
                 estimate=need(8))
    op = find_op(led.load(), "link")
    check("a growth counts a linked file once", code == 0 and mib(op["storage"]["combined_growth"]) == 6.0 and mib(op["actual"]["storage_gib"] * GIB) == 6.0 and
           mib(op["storage"]["shared"][0]["increase"]) == 6.0 and mib(op["storage"]["end"] - op["storage"]["baseline"]) == 6.0, op)

    # The rule: growth between operations is nobody's, during one it is charged whoever wrote, and a decrease refunds nothing
    root, cache, led, proj = world("rule")
    kept = put(cache, 2)
    check("an operation that adds nothing", start(led, cache, "pass", "a") == 0 and counts(proj) == (0, 2.0, 0), counts(proj))
    check("its own growth", start(led, cache, grows(cache / "own", 4), "b") == 0 and counts(proj) == (4.0, 2.0, 0) and
           (mib(seen(led, "b")["increase"]), seen(led, "b")["overlaps"], seen(led, "b")["causal_contribution"]) == (4.0, [], "unknown"), seen(led, "b"))
    check("an unwrapped writer meanwhile", at_once(led, cache, lambda: put(cache, 3), "c") == 0 and counts(proj) == (7.0, 2.0, 0) and
           mib(seen(led, "c")["increase"]) == 3.0 and seen(led, "c")["causal_contribution"] == "unknown", counts(proj))
    kept.unlink()
    check("shrinkage refunds nothing", start(led, cache, "pass", "d") == 0 and counts(proj) == (7.0, 2.0, 2.0), counts(proj))
    check("nor within an operation", start(led, cache, f"import os; os.remove({str(cache / 'own')!r})", "e") == 0 and counts(proj) == (7.0, 2.0, 6.0) and
           seen(led, "e")["increase"] == 0, counts(proj))
    check("an undeclared writer is nobody's", start(led, root / "out", grows(cache / "quiet", 1), "f") == 0 and "shared" not in find_op(led.load(), "f")["storage"]
           and counts(proj) == (7.0, 2.0, 6.0))
    put(cache, 1)
    cli(root, "project", "measure")
    check("a measurement observes", counts(proj) == (7.0, 4.0, 6.0), counts(proj))
    code = start(led, cache, f"{grows(cache / 'z', 1)}; import os, pathlib; pathlib.Path(os.environ['BUDGET_SCRATCH'], 'y').write_bytes(os.urandom({2 * MIB}))", "s", scratch=True)
    check("with scratch: each apart, and both together", code == 0 and counts(proj)[0] == 8.0 and mib(find_op(led.load(), "s")["storage"]["combined_growth"]) == 3.0 and
          mib(seen(led, "s")["increase"]) == 1.0, find_op(led.load(), "s"))
    _, lines = project_lines(proj)
    text = "\n".join(lines)
    check("four quantities under four names", all(x in text for x in (f"measured {rec(proj)['last']['allocated'] / GIB:.4g} GiB allocated", "observed growth between operations 0.003906 GiB, unattributed",
           "shrinkage 0.005859 GiB, refunds nothing", "budget charge 0.007812 GiB", "causal contribution unknown")), text)
    check("no bound, cause or total", "not a measurement, not a lower or upper bound, not what this project caused" in text and "never added" in text and
           "in no total" in text and "without the operations that declared a shared location" in lines[1] and "growth at least 0 GiB" in lines[1], text)
    plain = [x for x in lines if "bound" in x and "shared" not in x and "budget charge" not in x]
    check("the handoff says it too", any("budget charge" in x for x in status(led, True)[1]) and len(plain) <= 1, plain)
    sizes = [mib(v) for o in led.load()["operations"] for v in (o["storage"]["baseline"], o["storage"]["end"], o["storage"].get("observed_peak")) if v is not None]
    check("its size is in no size of an operation", max(sizes) < 3 and len(sizes) > 9 and proj.load()["storage"]["observed"]["retained"] < 3 * MIB, sizes)

    # Overlapping operations of one project: each sees all of it, the project is charged for an interval once
    root, cache, led, proj = world("overlap")
    other_task = Ledger(root, "u")
    other_task.volumes = led.volumes
    during = lambda: start(other_task, cache, grows(cache / "b", 4), "b")  # noqa: E731
    check("overlap: both end well", at_once(led, cache, during, "a", grows(cache / "a", 2)) == 0 and find_op(other_task.load(), "b")["status"] == "completed")
    a, b = seen(led, "a"), seen(other_task, "b")
    check("overlap: each records all it saw", (mib(a["increase"]), mib(b["increase"])) == (6.0, 4.0), (a, b))
    check("overlap: charged once", counts(proj) == (6.0, 0, 0) and a["charge_added"] + b["charge_added"] == rec(proj)["charged"] and
           (mib(a["charge_added"]), mib(b["charge_added"])) == (0, 6.0), (counts(proj), a, b))
    check("overlap: marked in both, cause unknown", a["overlaps"] == ["u/b"] and b["overlaps"] == ["t/a"] and a["causal_contribution"] == b["causal_contribution"] == "unknown", (a, b))
    check("overlap: alone again", start(led, cache, grows(cache / "c", 1), "c") == 0 and seen(led, "c")["overlaps"] == [] and counts(proj) == (7.0, 0, 0))
    project_limit(proj, {"operation_growth_gib": 5 * MIB / GIB}, None)
    code = at_once(led, cache, lambda: put(cache, 6), "l", estimate=need(1))
    check("overlap: the whole increase meets the operation's own limit", code == 125 and find_op(led.load(), "l")["resource_verdict"] == "violated", find_op(led.load(), "l"))

    # Two projects: each is charged for what it observes, so the same growth can be charged twice, and no sum of it exists
    root2, _, led2, proj2 = world("second", where=cache)
    at = [counts(proj), counts(proj2)]
    check("two projects", at_once(led2, cache, lambda: start(led, cache, grows(cache / "d", 2), "two", estimate=need(4)), "x") == 0)
    check("both are charged, neither for the other's baseline", [round(b[0] - a[0], 1) for a, b in zip(at, (counts(proj), counts(proj2)))] == [2.0, 2.0], (at, counts(proj), counts(proj2)))
    check("nothing of the other is known", seen(led2, "x")["overlaps"] == [] and "never added" in "\n".join(status(led2)[1]))

    # Limits: the estimate is reserved, the charge counts as retained, headroom is the location's, and one growth hides no other
    root, cache, led, proj = world("limits", {"operation_growth_gib": 6 * MIB / GIB, "retained_gib": 20 * MIB / GIB, "min_free_gib": 0.0001})
    out: list = []
    check("without a declaration nothing starts", start(led, cache.parent / "elsewhere", "pass", "no", out) == 1 and "shared location" in str(out), out)
    check("nor without an estimate", start(led, cache, "pass", "no", out := [], estimate=None) == 1 and "no storage estimate" in str(out), out)
    check("nor without headroom there", start(led, cache, "pass", "no", out := [], estimate=need(1), free=lambda p: 0 if str(p) == str(cache) else 1 << 40) == 4, out)
    some = {"estimate": need(5.5)}
    kept = put(cache, 4)
    code = start(led, [cache, root / "out"], f"import os; os.remove({str(kept)!r}); " + grows(cache / "big", 4) + "; " + grows(root / "out" / "big", 5), "hid", **some)
    check("inside the limit", code == 0 and [mib(find_op(led.load(), "hid")["storage"][k]) for k in ("combined_growth",)] == [5.0], find_op(led.load(), "hid"))
    (cache / "big").unlink()
    (root / "out" / "big").unlink()
    put(cache, 9, "theirs")
    code = start(led, [cache, root / "out"], f"import os; os.remove({str(cache / 'theirs')!r}); " + grows(root / "out" / "mine", 8), "hidden", **some)
    check("what shrinks there hides no growth here", code == 125 and find_op(led.load(), "hidden")["resource_verdict"] == "violated", find_op(led.load(), "hidden"))
    code = start(led, [cache, root / "out"], f"import os; os.remove({str(root / 'out' / 'mine')!r}); " + grows(cache / "grown", 8), "over", **some)
    check("nor the reverse", code == 125 and find_op(led.load(), "over")["resource_verdict"] == "violated" and counts(proj)[0] == 8.0, (code, counts(proj)))
    cli(root, "project", "measure")
    check("the charge counts as retained", start(led, cache, "pass", "r", out := [], **some) == 0, out)
    for n in range(2):
        start(led, cache, grows(cache / f"more-{n}", 5), f"more-{n}", **some)
    check("and refuses when the estimate would pass it", counts(proj)[0] == 18.0 and start(led, cache, "pass", "no", out := [], **some) == 3 and "budget charge" in str(out), (counts(proj), out))
    for f in cache.iterdir():
        f.unlink()
    check("an empty cache refunds none of it", start(led, cache, "pass", "no", out := [], **some) == 3 and counts(proj)[0] == 18.0, out)
    no("re-basing is the owner's", lambda: project_shared(proj, cache, None, rebase="emptied", charge=0), "needs-authorization")
    project_shared(proj, cache, quote(), rebase="emptied by the owner")
    check("and keeps the charge unless they say", counts(proj)[0] == 18.0 and rec(proj)["baseline"] < MIB)
    project_shared(proj, cache, quote(), rebase="emptied by the owner", charge=0)
    check("what was charged stays in the record", counts(proj)[0] == 0 and [mib(x["charged"]) for x in rec(proj)["rebased"]] == [18.0, 18.0] and start(led, cache, "pass", "ok", **some) == 0)
    over = {"estimate": need(1)}
    code = start(led, cache, grows(cache / "x", 7) + "; import time; time.sleep(5)", "stopped", out := [], **over)
    check("growth there stops it while it runs", code == 125 and find_op(led.load(), "stopped")["stop_reason"] == "operation_growth" and counts(proj)[0] == 7.0, (code, out))
    check("reservations count it", at_once(led, cache, lambda: out.append(reserved_bytes(proj.load())), "held", **some) == 0 and out[-1] == 5.5 * MIB and reserved_bytes(proj.load()) == 0, out)
    flag = cache / "flag"
    code = start(led, cache, f"import time; open({str(flag)!r}, 'w'); time.sleep(5)", "room", free=lambda p: 0 if flag.exists() and str(p) == str(cache) else 1 << 40, **some)
    check("the headroom of its volume stops it while it runs", code == 125 and find_op(led.load(), "room")["stop_reason"] == "headroom" and counts(proj)[0] == 7.0, (code, counts(proj)))

    # Retained: what was charged, whatever shrank beside it, whoever observed it, and whatever the monitor knew when it began
    def limited(name: str, retained: float, caches: int = 1, **more):
        root, cache, led, proj = world(name, {"retained_gib": retained * MIB / GIB, **{k: v * MIB / GIB for k, v in more.items()}})
        some = [cache] + [cache.parent / f"cache-{n}" for n in range(1, caches)]
        for c in some[1:]:
            c.mkdir()
            put(c, 8, "seed")
            project_shared(proj, c, quote())
        second = Ledger(root, "u")
        second.volumes = led.volumes
        return root, some, led, proj, second

    def verdict(led, op: str) -> str:
        return find_op(led.load(), op)["resource_verdict"]
    for retained, code, judged in ((6, 125, "violated"), (9, 0, "within")):
        root, c, led, proj, second = limited(f"offset-{retained}", retained, 3)
        got = start(led, c, f"import os; os.remove({str(c[2] / 'seed')!r}); {grows(c[0] / 'a', 4)}; {grows(c[1] / 'b', 4)}", out=(out := []), estimate=need(4))
        op = find_op(led.load(), "o")
        check(f"retained {retained}: growths are not offset by shrinkage elsewhere", (got, op["resource_verdict"], op["exit_code"]) == (code, judged, 0) and
              [counts(proj, n)[0] for n in range(3)] == [4.0, 4.0, 0] and ("by the project's accounting" in str(out)) == (code > 0), (op, out))
        check(f"retained {retained}: growth, task storage and charge are three figures", mib(op["storage"]["combined_growth"]) == mib(op["actual"]["storage_gib"] * GIB) == 4.0)

        def observed(*change) -> None:
            with proj.locked():
                for do in change:
                    do()
                    data = proj.load()
                    project_observe(proj, data, ops.measure)
                    proj.save(data)
        root, c, led, proj, second = limited(f"observed-{retained}", retained)
        kept = c[0] / "kept"
        got = at_once(led, c, lambda: (observed(lambda: put(c[0], 4, "kept"), lambda: kept.unlink()), put(c[0], 4)), estimate=need(5))
        check(f"retained {retained}: what was observed and charged meanwhile", (got, verdict(led, "a")) == (code, judged) and counts(proj) == (8.0, 0, 4.0) and
              mib(seen(led, "a")["charge_added"]) == 4.0, (got, counts(proj), find_op(led.load(), "a")))
        root, c, led, proj, second = limited(f"snapshot-{retained}", retained)
        got = at_once(led, root / "out", lambda: start(second, c, f"{grows(c[0] / 'x', 4)}; {grows(c[0] / 'y', 3.5)}", "b", estimate=need(4)), estimate=need(1))
        check(f"retained {retained}: one that overlapped, and declared nothing there", (got, verdict(led, "a"), verdict(second, "b")) == (code, judged, judged), find_op(led.load(), "a"))
    back = "import os, signal, sys, time; signal.signal(signal.SIGTERM, lambda *_: (os.remove({0!r}), sys.exit())); {1}; time.sleep(6)"
    root, c, led, proj, second = limited("peak", 5)
    got = start(led, root / "out", back.format(str(root / "out" / "p"), grows(root / "out" / "p", 8)), "private", estimate=need(1))
    check("retained: a peak of private storage is a violation", got == 125 and verdict(led, "private") == "violated" and find_op(led.load(), "private")["stop_reason"] == "retained")
    got = start(led, c, back.format(str(c[0] / "p"), grows(c[0] / "p", 8)), "there", out := [], estimate=need(1))
    op = find_op(led.load(), "there")
    check("retained: a projection stops, and is no verdict: what came and went was not charged", got == 125 and (op["status"], op["stop_reason"], op["resource_verdict"]) == ("stopped", "retained", "within")
          and counts(proj)[0] == 0 and "projected" in str(out), (op, out))
    root, c, led, proj, second = limited("estimate", 8)
    start(led, root / "out", grows(root / "out" / "gone", 5), "p", estimate=need(5.5))
    (root / "out" / "gone").unlink()
    got = start(led, [root / "out", *c], f"{grows(c[0] / 'a', 4)}; {grows(root / 'out' / 'kept', 1)}", estimate=need(2))
    data = proj.load()
    check("retained: an estimate alone is no verdict", got == 0 and verdict(led, "o") == "within" and data["storage"]["observed"]["retained"] < 2 * MIB, find_op(led.load(), "o"))
    check("retained: what that measurement holds is not added again", find_op(data, "t/o")["storage"].get("counted") and occupancy(proj, data, ops.measure)["retained"] == data["storage"]["observed"]["retained"])

    for label, age, more in (("a recent estimate below the limit", 0, 0), ("one that is too old", 7200, 0), ("one above the limit", 0, 100)):
        for stays in (True, False):                                 # another private volume, of no path that the operation declares
            root, c, led, proj, second = limited(f"volume-{age}-{more}-{stays}", 50)
            other = root.parent / "mnt" / "Disk" / "data"
            other.mkdir()
            project_root(proj, [other])
            start(led, root / "out", "pass", "first", estimate=need(1))

            def changes() -> None:
                data = proj.load()
                last = data["storage"]["observed"]
                last["retained"] += more * MIB
                last["at"] = (utc() - datetime.timedelta(seconds=age)).strftime("%Y-%m-%dT%H:%M:%SZ")
                proj.save(data)
                led.volumes.mounted = stays
            got = at_once(led, root / "out", changes, estimate=need(1))
            op = find_op(led.load(), "a")
            check(f"retained: {label} stands on its volumes, {'the twin' if stays else 'one gone'}", (got, op["resource_verdict"], op["exit_code"]) == ((0, "within", 0) if stays else (125, "unknown", 0)) and
                  ("its volume is" in op.get("stop_reason", "")) != stays and "volume_lost" not in op, op)

    # A reservation and what was charged under it are not counted twice; two that keep to their estimates disturb neither
    for retained, code in ((9.5, 0), (7.5, 3)):
        root, c, led, proj, second = limited(f"reserved-{retained}", retained)
        got, held = [], []
        ran = at_once(led, c, lambda: (put(c[0], 4), got.append(start(second, c, grows(c[0] / "b", 1), "b", estimate=need(3))), held.append(reserved_bytes(proj.load()))), estimate=need(5))
        check(f"reserved {retained}: the next one", (ran, got[0], verdict(led, "a")) == (0, code, "within") and counts(proj)[0] == (4.0 if code else 5.0), (ran, got, counts(proj)))
        check(f"reserved {retained}: what is left of it", held[0] == MIB if code else held[0] < 1.1 * MIB and find_op(proj.load(), "t/a")["reserved_bytes"] == 5 * MIB, held)
    root, c, led, proj, second = limited("floor", 8)
    ran = at_once(led, c, lambda: got.append(start(second, c, grows(c[0] / "b", 5), "b", estimate=need(5))), hold=2.5, estimate=need(1))
    check("reserved: a fast one inside its own estimate stops no other", ran == 0 and got[-1] == 0 and verdict(led, "a") == verdict(second, "b") == "within", find_op(led.load(), "a"))
    root, c, led, proj, second = limited("scratch", 64, scratch_gib=2)
    got = start(led, c, f"{grows(c[0] / 'b', 5)}; import time; time.sleep(1.5)", estimate=need(1), scratch=True)
    check("what grows there is not scratch", got == 0 and verdict(led, "o") == "within", find_op(led.load(), "o"))

    # An incomplete charge: status, launch and result agree on what each limit means
    for label, some, agreed in (("retained", {"retained_gib": 64}, ("unknown", 1, "unknown")), ("reassess", {"reassess_gib": 64}, ("reassess", 0, "within")),
                                ("both", {"retained_gib": 64, "reassess_gib": 0.001}, ("unknown", 1, "unknown")), ("neither", {"operation_growth_gib": 64}, ("within", 0, "within"))):
        root, cache, led, proj = world(f"open-{label}", {k: v * MIB / GIB for k, v in some.items()})

        def opened() -> None:
            data = proj.load()
            data["storage"]["shared"][0]["unknown"] = ["t/x"]
            proj.save(data)
        at_once(led, root / "out", opened, estimate=need(1))
        got = (project_lines(proj)[0], start(led, root / "out", "pass", "b", out := [], estimate=need(1)), verdict(led, "a"))
        check(f"incomplete, {label}", got == agreed and ("not established" in str(out)) == (label == "reassess") and ("not observed throughout" in str(out)) == (label != "neither"), (got, out))

    # What an operation records: private sizes of one scope, each location apart, and growth at the end and at its highest under two names
    root, cache, led, proj = world("figures")
    put(root / "out", 1)
    code = start(led, [root / "out", cache], f"{grows(root / 'out' / 'x', 1)}; {grows(cache / 'y', 4)}; import time; time.sleep(3.0); os.remove({str(cache / 'y')!r}); os.remove({str(root / 'out' / 'x')!r})")
    op, own = find_op(led.load(), "o"), ops.measure([root / "out"])
    check("figures: private, allocated and logical, of one scope", code == 0 and (op["storage"]["end"], op["storage"]["logical_end"]) == (own["allocated"], own["logical"]) and
          "logical" not in str(op["storage"]["shared"]), op["storage"])
    check("figures: growth at the end, its highest, and the charge", (mib(op["storage"]["combined_growth"]), mib(op["actual"]["storage_gib"] * GIB), mib(op["storage"]["combined_peak"]), counts(proj)[0],
          mib(seen(led, "o")["increase"])) == (0, 0, 5.0, 0, 4.0), op)
    check("figures: no sum of increases of a growth", not {"observed_peak", "observed_growth"} & set(op["storage"]) and "highest single-operation peak none" in "\n".join(project_lines(proj)[1]))

    # Its own mount and no other: folders and files mounted in it, and another name of it
    root, cache, led, proj = world("mounts")
    fake, asked = led.volumes, []
    (cache / "disk").mkdir()
    put(cache / "disk", 3)
    put(cache, 1, "file")
    os.symlink(cache / "disk", cache / "link")

    def unheard(p) -> int:
        asked.append(str(p))
        return 1 << 40
    check("mounts: nothing else mounted, the twin", start(led, cache, "pass", "twin") == 0 and counts(proj) == (0, 4.0, 0), counts(proj))
    first = rec(proj)
    for label, what in (("folder", cache / "disk"), ("file", cache / "file")):
        fake.others = {str(what)}
        put(cache, 1)
        check(f"mounts: {label}: refused", start(led, cache, "pass", "no", out := []) == 1 and "is not to be measured" in str(out), out)
        data = proj.load()
        check(f"mounts: {label}: not observed, and said", "not to be measured" in str(project_observe(proj, data, ops.measure)) and data["storage"]["shared"][0] == first)
        no(f"mounts: {label}: not re-based", lambda: project_shared(proj, cache, quote(), rebase="x"), "complete measurement")
        check(f"mounts: {label}: no free space of another", start(led, what / "x" if what.is_dir() else what, "pass", "no", out := [], free=unheard) == 1 and asked == [], (out, asked))
        fake.others = set()
    (cache.parent / "new" / "disk").mkdir(parents=True)
    fake.others = {str(cache.parent / "new" / "disk")}
    no("mounts: nor registered around one", lambda: project_shared(proj, cache.parent / "new", quote()), "complete measurement")
    fake.others = {str(cache / "disk")}
    check("mounts: other work goes on", start(led, root / "out", "pass", "m") == 0)
    project_shared(proj, cache / "disk", quote())
    check("mounts: registered, it is carved out of the outer one, whose own files are read", mib(rec(proj)["last"]["allocated"]) == 6.0 and counts(proj) == (0, 4.0, 1.0) and mib(rec(proj, 1)["baseline"]) == 3.0,
          proj.load()["storage"]["shared"])
    check("mounts: and both can be declared", start(led, [cache, cache / "disk"], grows(cache / "disk" / "y", 2), "ok") == 0 and (counts(proj), counts(proj, 1)) == ((0, 4.0, 1.0), (2.0, 0, 0)), (counts(proj), counts(proj, 1)))
    here = put(cache, 1, "here")
    code = at_once(led, cache, lambda: fake.others.add(str(here)), "meanwhile", hold=3)
    check("mounts: mounted meanwhile is unknown", code == 125 and seen(led, "meanwhile")["end"] is None and rec(proj)["unknown"] == ["t/meanwhile"], find_op(led.load(), "meanwhile"))
    fake.others.discard(str(here))
    project_shared(proj, cache, quote(), rebase="nothing is mounted there now")
    put(cache, 0.1, "brief")
    fake.going = {str(cache / "brief")}
    check("mounts: an entry that goes meanwhile is no mount", start(led, cache, "pass", "brief") == 0 and not (cache / "brief").exists())
    fake.going, fake.unasked = set(), {str(here)}
    check("mounts: one that cannot be asked about is unknown", start(led, cache, "pass", "no", out := []) == 1 and "is mounted cannot be established" in str(out), out)
    fake.unasked = set()
    second_name = cache.parent / "second"
    second_name.mkdir()
    real_stat, walked, out = os.stat, [], []
    os.stat = lambda p, *a, **k: real_stat(cache if str(p) == str(second_name) else p, *a, **k)
    try:
        got = tried(lambda: start(led, second_name / "x", "pass", "no", out, measure=lambda *a, **k: walked.append(a), free=unheard)), str(out), list(walked), list(asked)
    finally:
        os.stat = real_stat
    check("mounts: another name is refused before anything is read", got[0] == "1" and "another name" in got[1] and got[2:] == ([], []), got)
    os.stat = lambda p, *a, **k: real_stat(cache.parent if str(p) == str(second_name) else p, *a, **k)
    try:
        got = start(led, second_name, "pass", "no", out := []), str(out)
    finally:
        os.stat = real_stat
    check("mounts: so is one of what holds it", got[0] == 1 and "another name" in got[1], got)
    check("mounts: its registered name, the twin", start(led, cache / "x", "pass", "canonical") == 0)

    # No limit is needed to refuse a mount that is not established; what merely cannot be read stays recorded as unknown
    root, cache, led, proj = world("unlimited", {})
    fake = led.volumes
    (cache / "disk").mkdir()
    (cache / "sub").mkdir()
    for path in (cache / "disk", cache / "sub", cache):
        put(path, 0.1, "file")
    os.symlink(cache / "disk", cache / "link")
    for label, others, unasked in (("folder", {cache / "disk"}, set()), ("file", {cache / "file"}, set()), ("deeper file", {cache / "sub" / "file"}, set()), ("not established", set(), {cache / "file"})):
        for scratch in (False, True):
            fake.others, fake.unasked, first = {str(x) for x in others}, {str(x) for x in unasked}, proj.path.read_bytes()
            got = start(led, [cache, root / "out"], f"open({str(root / 'ran')!r}, 'w')", "no", out := [], scratch=scratch, measure=blind(root / "out"))
            check(f"unlimited: {label}{', with scratch' if scratch else ''}: refused before anything is made or started", got == 1 and "cache: " in str(out) and not (root / "ran").exists() and
                  find_op(led.load(), "no") is None and proj.path.read_bytes() == first, out)
        check(f"unlimited: {label}: work elsewhere goes on", start(led, root / "out", "pass", f"else-{label}") == 0)
    fake.others, fake.unasked = {str(cache / "disk")}, set()
    project_shared(proj, cache / "disk", quote())
    check("unlimited: registered and carved out, the twin", start(led, cache, "pass", "carved") == 0 and seen(led, "carved")["end"] is not None and rec(proj)["unknown"] == [])
    check("unlimited: what cannot be read is recorded, not refused", start(led, cache, "pass", "unread", measure=blind(cache)) == 0 and seen(led, "unread")["baseline"] is None)

    # Unknown: not measured, not there, interrupted, or gone meanwhile; never zero, never refunded, never filled in
    root, cache, led, proj = world("unknown")
    start(led, cache, grows(cache / "a", 2), "a")
    check("an unreadable one refuses before the start", start(led, cache, "pass", "no", out := [], measure=blind(cache)) == 1 and "unreadable" in str(out) and
           counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == [], out)
    check("and concerns no other operation", start(led, root / "out", "pass", "other", measure=blind(cache)) == 0)
    calls: list = []

    def ends_blind(paths, **kw):
        calls.append(1)
        return (blind(cache) if (cache / "b").exists() else ops.measure)(paths, **kw)
    code = start(led, cache, grows(cache / "b", 4), "b", measure=ends_blind)
    op = find_op(led.load(), "b")
    check("an unreadable end is unknown, not zero", code == 125 and op["resource_verdict"] == "unknown" and op["actual"]["storage_gib"] is None and
           seen(led, "b")["end"] is None and seen(led, "b")["increase"] is None and rec(proj)["last"]["allocated"] is None, op)
    check("the charge stays, and is incomplete", counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == ["t/b"] and "UNKNOWN since" in str(project_lines(proj)[1]))
    out = []
    check("under a limit, unknown refuses", start(led, root / "out", "pass", "no", out) == 1 and "not observed throughout" in str(out) and status(led)[0] == "unknown", out)
    cli(root, "project", "measure")
    check("measuring again fills nothing in", counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == ["t/b"] and mib(rec(proj)["last"]["allocated"]) == 9.0)
    project_shared(proj, cache, quote(), rebase="read again, accepted as unknown")
    check("the owner settles it, in the record", start(led, root / "out", "pass", "yes") == 0 and rec(proj)["unknown"] == [] and rec(proj)["rebased"][0]["unknown"] == ["t/b"] and
           counts(proj) == (2.0, 0, 0))
    for (label, change, why) in (("removed", lambda: os.rename(cache, str(cache) + "-x"), "is not there"),
                                 ("replaced", lambda: (os.rename(cache, str(cache) + "-x"), cache.mkdir()), "another directory")):
        change()
        check(f"{label}: refused", start(led, cache, "pass", "no", out := []) == 1 and why in str(out) and counts(proj) == (2.0, 0, 0), out)
        no(f"{label}: not registered over", lambda: project_shared(proj, cache, quote()), why if cache.exists() else "not a directory")
        check(f"{label}: shown as unknown, the charge kept", why in str(project_lines(proj)[1]) and "budget charge 0.001953" in str(project_lines(proj)[1]))
        if cache.exists():
            os.rmdir(cache)
        os.rename(str(cache) + "-x", cache)
        check(f"{label}: the twin", start(led, cache, "pass", label) == 0)
    at_once(led, cache, lambda: os.rename(cache, str(cache) + "-x"), "gone", hold=4)
    op = find_op(led.load(), "gone")
    check("gone meanwhile: lost, held, unknown", op["status"] == "stopped" and "is not there" in op["volume_lost"] and seen(led, "gone")["end"] is None and
           reserved_bytes(proj.load()) == 32 * MIB and counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == ["t/gone"], op)
    cache.mkdir()
    check("gone meanwhile: what replaced it settles nothing", "another directory" in settled(led, "gone") and reserved_bytes(proj.load()) == 32 * MIB)
    cache.rmdir()
    os.rename(str(cache) + "-x", cache)
    check("gone meanwhile: the registered one does, and charges nothing", "recorded result is kept" in settled(led, "gone") and counts(proj) == (2.0, 0, 0) and
           rec(proj)["unknown"] == ["t/gone"] and find_op(led.load(), "gone")["actual"]["storage_gib"] is None)
    project_shared(proj, cache, quote(), rebase="known again")
    start(led, cache, "pass", "dead")                               # an interrupted one: its executor is gone, and nobody saw its end
    for x, ident in ((led, "dead"), (proj, "t/dead")):
        data = x.load()
        op = find_op(data, ident)
        for k in set(op) - {"id", "what", "started", "estimate", "executor", "job", "storage", "guarded", "reserved_bytes"}:
            del op[k]
        op.update(status="running", actual={}, executor=find_op(led.load(), "dead")["job"])
        x.save(data)
    put(cache, 5)
    no("not re-based under an operation", lambda: project_shared(proj, cache, quote(), rebase="x"), "may be at work")
    (root.parent / "late").mkdir()
    no("nor registered", lambda: project_shared(proj, root.parent / "late", quote()), "may be at work")
    check("interrupted: settled, its growth is not made up", "consumed is unknown" in settled(led, "dead") and counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == ["t/dead"] and
           rec(proj)["last"]["allocated"] is None, rec(proj))

    # An interval another operation covers is not unknown; one that stays at work keeps later growth charged
    root, cache, led, proj = world("covered", {})
    second = Ledger(root, "u")
    second.volumes = led.volumes
    flag = root.parent / "flag"

    def partly(paths, **kw):
        return (blind(cache) if flag.exists() else ops.measure)(paths, **kw)
    check("covered: ends", at_once(led, cache, lambda: start(second, cache, grows(cache / "b", 2) + f"; open({str(flag)!r}, 'w')", "b", measure=partly)) == 0)
    check("covered: an unmeasured end inside another interval", seen(second, "b")["end"] is None and counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == [], rec(proj))
    data = proj.load()
    find_op(data, "t/a")["process_group"] = "alive"
    proj.save(data)
    put(cache, 1)
    start(led, cache, "pass", "c")
    check("one not known to have ended is at work", counts(proj) == (3.0, 0, 0) and seen(led, "c")["overlaps"] == ["t/a"], (counts(proj), seen(led, "c")))
    check("without limits, an unreadable start is recorded", start(led, cache, "pass", "d", measure=blind(cache)) == 0 and seen(led, "d")["baseline"] is None and
           rec(proj)["unknown"] == [], rec(proj))
    data = proj.load()
    find_op(data, "t/a")["process_group"] = "empty"
    proj.save(data)
    start(led, cache, "pass", "e", measure=blind(cache))
    check("and unknown when nothing else covers it", rec(proj)["unknown"] == ["t/e"] and rec(proj)["last"]["allocated"] is None)

    # An external one: its volume as in Phase 4b, its identity in the record, and no effect on work that does not need it
    root, _, led, proj = world("external", register=False)
    disk = root.parent / "mnt" / "Disk"
    cache, fake = disk / "cache", led.volumes
    fake.mounted = False
    no("an unmounted volume is not registered", lambda: project_shared(proj, cache, quote()), "ordinary folder")
    fake.mounted = True
    project_shared(proj, cache, quote())
    check("external: verified runs", start(led, cache, grows(cache / "a", 2), "a") == 0 and rec(proj)["volume"]["id"] == "volume:disk" and counts(proj) == (2.0, 0, 0))
    for label, change, why in (("absent", lambda: setattr(fake, "mounted", False), "ordinary folder"), ("replaced", lambda: setattr(fake, "ident", "volume:B"), "another volume")):
        change()
        check(f"external: {label}: refused, charge and last observation kept", start(led, cache, "pass", "no", out := []) == 1 and why in str(out) and counts(proj) == (2.0, 0, 0) and
               rec(proj)["last"]["allocated"] is not None, out)
        check(f"external: {label}: size unknown, charge shown", f"measured UNKNOWN ({cache}: its volume is wrong" in str(project_lines(proj)[1]) and "budget charge 0.001953" in str(project_lines(proj)[1]))
        check(f"external: {label}: other work goes on", start(led, root / "out", "pass", f"else-{label}") == 0)
        fake.mounted, fake.ident, first = True, "volume:disk", rec(proj)
        code = at_once(led, cache, change, f"lost-{label}", hold=4)
        op = find_op(led.load(), f"lost-{label}")
        check(f"external: {label} meanwhile", code == 125 and op["status"] == "stopped" and why in op["volume_lost"] and op["resource_verdict"] == "unknown" and seen(led, f"lost-{label}")["end"] is None and
               f"t/lost-{label}" in rec(proj)["unknown"] and reserved_bytes(proj.load()) == 32 * MIB and
              all(rec(proj)[k] == first[k] for k in ("baseline", "charged", "volume", "ino")), op)
        no(f"external: {label}: not settled", lambda: settle(led, f"lost-{label}"), why)
        fake.mounted, fake.ident = True, "volume:disk"
        check(f"external: {label}: settled once verified, charge as before", "kept" in settled(led, f"lost-{label}") and counts(proj) == (2.0, 0, 0))
        project_shared(proj, cache, quote(), rebase="verified again")
    def turns(paths, **kw):                                         # another disk, after the last size was read
        m = ops.measure(paths, **kw)
        fake.ident = "volume:B" if (cache / "flag").exists() else "volume:disk"
        return m
    code = start(led, cache, f"open({str(cache / 'flag')!r}, 'w')", "turn", measure=turns)
    check("external: what was read before the loss is not kept", code == 125 and seen(led, "turn")["end"] is None and seen(led, "turn")["increase"] is None and
          find_op(led.load(), "turn")["storage"]["end"] is None and counts(proj) == (2.0, 0, 0) and rec(proj)["unknown"] == ["t/turn"], find_op(led.load(), "turn"))
    fake.ident = "volume:disk"
    settled(led, "turn")
    fake.ident = "volume:B"
    no("external: another disk does not take its place", lambda: project_shared(proj, cache, quote()), "--rebase")
    project_shared(proj, cache, quote(), rebase="the owner changed the disk")
    check("external: unless the owner says so, and then the charge stays", rec(proj)["volume"]["id"] == "volume:B" and rec(proj)["rebased"][-1]["volume"]["id"] == "volume:disk" and
          counts(proj) == (2.0, 0, 0) and start(led, cache, "pass", "onb") == 0)
    (root / "mounted").mkdir()
    fake.disk, fake.parents = str(root / "mounted"), (str(root.parent / "mnt"),)
    project_shared(proj, root / "mounted", quote())
    fake.mounted = False
    check("what is carved out is established to be it", start(led, root / "out", "pass", "no", out := []) == 1 and "volume" in str(out), out)
    root, pool, led, proj = world("pool", {})
    (pool / "disk").mkdir()
    led.volumes.disk, led.volumes.parents = str(pool / "disk"), ()
    project_shared(proj, pool / "disk", quote())
    check("in another shared one, the twin", start(led, pool / "x", "pass", "ok") == 0 and [x["path"] for x in find_op(led.load(), "ok")["storage"]["shared"]] == [str(pool)])
    led.volumes.mounted = False
    check("in another shared one too", start(led, pool / "x", "pass", "no", out := []) == 1 and "ordinary folder" in str(out), out)

    # A class is a statement: it protects, and makes nothing eligible; a shared location in a workspace is never removed with it
    root, cache, led, proj = world("class")
    for n in ("w", "v"):
        (root / n / "deps").mkdir(parents=True)
    wid = workspace_add(proj, led, root / "w", "x", "disposable")
    workspace_state(proj, wid, "completed")

    def why() -> str:
        pdata = proj.load()
        return str(cleanup_blockers(proj, pdata, next(w for w in pdata["workspaces"] if w["id"] == wid), (set(), [], set())))
    plain_why = why()
    check("class: none is no statement, and without one it is unknown", "class is not established" in plain_why and plain_why.count("'") == 2 and "storage_class" not in proj.load()["workspaces"][0], plain_why)
    for c in CLASSES:
        data = proj.load()
        data["workspaces"][0]["storage_class"] = c
        proj.save(data)
        check(f"class: {c}", (c in why()) == (c[0] in "12348"), why())
        check(f"class: {c} establishes nothing", "class is not established" in why(), why())
    check("class: none of them removes anything", not cleanup(proj, wid, quote())[0])
    no("class: lowering needs the owner", lambda: workspace_add(proj, led, root / "w", "x", "disposable", storage_class="7-scratch") if set_class(
        {"storage_class": "8-unknown"}, "5-intermediate", None) else None, "needs-authorization")
    check("class: raising is free", workspace_add(proj, led, root / "w", "x", "disposable", storage_class="2-evidence") == wid and proj.load()["workspaces"][0]["storage_class"] == "2-evidence")
    project_root(proj, [root / "v"], storage_class="4-state")
    project_root(proj, [root / "v"])
    check("class: kept when registered again", next(x for x in proj.load()["storage"]["locations"] if x["path"] == str(root / "v"))["storage_class"] == "4-state")
    data = proj.load()
    del data["workspaces"][0]["storage_class"]
    proj.save(data)
    project_shared(proj, root / "w" / "deps", quote())
    check("a workspace that holds one is not eligible", "holds the shared location" in why(), why())

    # Earlier records, and the command line
    root, cache, led, proj = world("earlier", register=False)
    start(led, root / "out", "pass", "a")
    check("an earlier record is readable and unchanged by this", "shared" not in proj.load()["storage"] and not {"shared", "combined_growth", "combined_peak"} & set(find_op(led.load(), "a")["storage"])
           and "reserved_charged" not in proj.path.read_text()
           and "shared" not in "\n".join(project_lines(proj)[1]))
    r = cli(root, "project", "shared", str(cache))
    check("the command line asks for the words", r.returncode == 3 and "owner's words" in r.stderr, r.stderr)
    words = ("--owner-quote", "yes, share it", "--by", "github:example-owner")
    r = cli(root, "project", "shared", str(cache), "--role", "models", "--storage-class", "6-dependency", *words)
    check("the command line registers", "charged to nobody" in r.stdout and rec(proj)["role"] == "models" and "never added" in r.stdout, (r.stdout, r.stderr))
    r = cli(root, "--task", "t", "run", "--op", "c", "--estimate", "storage_gib=0:0.01", "--basis", "p", "--write", str(cache), "--", sys.executable, "-c", grows(cache / "c", 1))
    check("the command line runs", r.returncode == 0 and counts(proj)[0] == 1.0, (r.stdout, r.stderr))
    r = cli(root, "project", "shared", str(cache), "--rebase", "x", "--charge", "-1", *words)
    check("a charge is an amount", r.returncode == 2 and counts(proj)[0] == 1.0, r.stderr)


def _release_tests(tmp: Path, expect, quote, go, repo) -> None:
    """Release records and the one removal: synthetic records, checked by the formats. `release.py` itself is in evals/demos/cross_skill.py."""
    root, ops, work = repo(tmp, "released"), module("artifact_ops"), {}

    def git(*a):
        subprocess.run(["git", "-C", str(root), "-c", "user.email=a@example.invalid", "-c", "user.name=a", *a], check=True, capture_output=True)
    (root / ".gitignore").write_text(".agent-state/\nprivate/\n")
    (root / "kept.pkg").write_text("kept")
    git("add", "-A")
    git("commit", "-qm", "x")
    led, proj = Ledger(root, "t"), Project(root)
    project_init(proj, "released")
    project_registers(proj, [])
    project_root(proj, [root])
    for name in ("held", "other"):
        go(led, "import os, pathlib as p; w = p.Path(os.environ['BUDGET_SCRATCH']); (w / 'a.pkg').write_text(str(w)); (w / 'b.vst3').mkdir(); (w / 'b.vst3' / 'bin').write_text('tree'); "
                "os.symlink('bin', w / 'b.vst3' / 'l')", op_id=name, scratch=True)
        work[name] = proj.load()["workspaces"][-1]
    inside = os.path.relpath(Path(work["held"]["path"]) / "work", root)
    sha = lambda f: hashlib.sha256((root / f).read_bytes()).hexdigest()  # noqa: E731
    made: list[Path] = []

    def put(where: str, value) -> str:
        path = root / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value, indent=2))
        made.append(path)
        expect(f"release: fixture {where}", isinstance(value, str) or not checker().check_json(value, where) or "bad" in value, value)
        return sha(where)

    def man(subject="kept.pkg", kind="file", digest=None, **kw) -> dict:
        return {"kind": "artifact-manifest", "version": 1, "class": "audition", "product": "demo", "version_label": "1.0", "product_version": "1.0", "created": "2026-01-01T00:00:00Z",
                "subjects": [{"name": "pkg", "path": subject, "type": kind, "sha256": digest or "1" * 64}], "source": {"repository": "r", "commit": "a" * 40, "dirty": False, "basis": "checkout"},
                "build": {"builder": "agent", "command": "make", "configuration": "r", "toolchain": ["cc 1"]}, "dependencies": [], "reproduction": {"status": "none", "evidence": []}, **kw}

    def rel(where: str, digest: str, **kw) -> dict:
        return {"kind": "release", "version": 1, "product": "demo", "version_label": "1.0", "product_version": "1.0", "candidate": {"path": where, "sha256": digest}, "gates": {"path": "kept.pkg", "sha256": "2" * 64},
                "results": [], "issues": [], "waivers": [], "decisions": [], "events": [{"destination": "store", "event": "published", "at": "2026-01-01T00:00:00Z", "by": "agent", "observed": "there"}], **kw}

    def result(*files) -> list:
        return [{"gate": "tests", "result": "fail", "subjects": [{"name": "pkg", "sha256": "1" * 64}], "at": "2026-01-01T00:00:00Z", "by": "agent", "label": "OBSERVED", "summary": "s",
                 "evidence": [{"type": "file", "id": f, "sha256": "3" * 64} for f in files]}]

    def plan(**kw) -> dict:
        return {"kind": "publication-plan", "version": 1, "product": "demo", "store_product_id": "X", "product_version": "1.0", "price": {"amount": "1.00", "currency": "USD"},
                "release": {"path": "ops/releases/1.0/release.json", "candidate": "1" * 64, "basis": "1" * 64}, "artifacts": [{"name": "pkg", "sha256": "1" * 64}], "copy": [], "assets": [],
                "destinations": [{"id": "store", "kind": "store", "target": "https://store.example", "action": "publish", "artifacts": ["pkg"], "copy": [], "assets": [], "undo": "u"}], "valid_until": "2030-01-01T00:00:00Z", **kw}

    def free(_):
        return True, "CLEAR"

    def says(name="held") -> str:
        return next(x for x in project_lines(proj)[1] if work[name]["id"] in x)

    def case(label: str, why: str, unknown=False, again=True) -> None:
        listed, (done, text), other = says(), cleanup(proj, work["held"]["id"], quote(), use=free), says("other")
        expect(f"release: {label}: not eligible, and not removed with the owner's words", why in listed and "not eligible" in listed and not done and why in text and
               (root / inside / "a.pkg").exists() and (root / inside / "b.vst3" / "bin").exists(), (listed, text))
        expect(f"release: {label}: {'nothing is' if unknown else 'the other one is'} eligible", ("not eligible" in other) == unknown, other)
        for x in reversed(made if again else []):
            x.unlink() if x.is_symlink() or x.exists() else None
        made.clear() if again else None
    ref = "a release record references "
    expect("release: the twin, no record at all", "not eligible" not in says() and "not eligible" not in says("other"), says())
    put("ops/releases/1.0/m.json", man(f"{inside}/a.pkg"))
    case("an audition's file", ref + "a.pkg")
    put("ops/releases/1.0/m.json", man(f"{inside}/b.vst3", "tree"))
    case("a folder", ref + "b.vst3")
    put("ops/releases/1.0/m.json", man(".agent-state/scratch", "tree"))
    listed = says()
    expect("release: a folder around it", ref + "scratch, which contains it" in listed, listed)
    for where in ("builds/m.json", "builds/m", "private/m.json", f"{inside}/m.json"):
        put("ops/releases/1.0/m.json", man())
        put(where, man(f"{inside}/a.pkg"))
        case(f"a manifest at {where if inside not in where else 'itself'}", ref)
    put(f"{inside}/m", man())
    case("a record in it, of any name", "it holds what may be a release record (m)")
    put("ops/releases/1.0/release.json", rel("private/m", put("private/m", man(f"{inside}/a.pkg"))))
    case("a published release, through its candidate's manifest", ref + "a.pkg")
    put("ops/releases/1.0/release.json", rel("private/m", put("private/m", man()), results=result(f"{inside}/a.pkg", put("ops/releases/1.0/log.json", "[]") and "ops/releases/1.0/log.json")))
    case("qualification evidence", ref + "a.pkg")
    run_ = {"kind": "run", "version": 1, "id": "20260101T000000Z-r", "purpose": "exploratory", "question": "q", "created": "2026-01-01T00:00:00Z", "source": {"repository": "r", "commit": None, "dirty": None, "verified": False},
            "command": ["x"], "inputs": [], "outputs_class": "evidence", "toolchain": [], "status": "planned", "outputs": [{"path": f"{inside}/a.pkg", "sha256": "0" * 64}], "cost": {}}
    put("private/run", run_)
    put("ops/releases/1.0/release.json", rel("private/m", put("private/m", man()), results=result("private/run")))
    case("a run that is evidence, through its record", ref + "a.pkg")
    put("ops/releases/1.0/release.json", rel("private/m", put("private/m", man())))
    put("private/plan.json", plan(copy=[{"path": f"{inside}/a.pkg", "sha256": "0" * 64}]))
    case("a plan's copy", ref + "a.pkg")
    put("ops/releases/1.0/m.json", man(dependencies=[{"name": "sdk", "sha256": sha(f"{inside}/a.pkg")}]))
    case("a file known by its digest only", "digest only")
    h = hashlib.sha256()
    for x in ("bin", "l"):
        f = root / inside / "b.vst3" / x
        mode = f"{os.lstat(f).st_mode & 0o7777:o}"
        h.update((f"L l {mode} bin\n" if x == "l" else f"F bin {mode} {hashlib.sha256(b'tree').hexdigest()}\n").encode())
    put("ops/releases/1.0/m.json", man(dependencies=[{"name": "sdk", "sha256": h.hexdigest()}]))
    listed = says(), says("other")
    expect("release: a folder known by its digest only, in each copy of it", all("folder kept by digest only" in x for x in listed), listed)
    made.pop().unlink()
    put("ops/releases/1.0/m.json", man("gone/a.pkg", digest=sha(f"{inside}/a.pkg")))
    case("what a record names and is gone, by its digest", "digest only")
    put("ops/releases/1.0/m.json", man(f"{inside}/a.pkg"))
    git("switch", "-qc", "release")
    git("add", "-A")
    git("commit", "-qm", "r")
    git("switch", "-q", "-")
    made.clear()
    case("a record of another branch", ref + "a.pkg")
    git("branch", "-D", "release")
    expect("release: the twin, that branch gone", "not eligible" not in says(), says())

    # Coverage that is not established protects everything
    for label, why, records_ in (
            ("not JSON", "not readable as one", lambda: put("ops/releases/1.0/m.json", '{"kind": "artifact-manifest"')), ("incomplete", "is not a valid artifact-manifest", lambda: put("ops/releases/1.0/m.json", {"kind": "artifact-manifest", "version": 1, "bad": 1})),
            ("not JSON, elsewhere", "may be a release record", lambda: put("private/m.json", '{"kind": "artifact-manifest"')), ("no record, and named by none", "is no record", lambda: put("ops/releases/1.0/x.json", {"bad": 1})),
            ("a candidate that is missing", "private/m is missing", lambda: put("ops/releases/1.0/release.json", rel("private/m", "0" * 64))),
            ("a candidate that changed", "changed since", lambda: (put("private/m", man()), put("ops/releases/1.0/release.json", rel("private/m", "0" * 64)))),
            ("a candidate of another kind", "not a valid artifact-manifest", lambda: put("ops/releases/1.0/release.json", rel("private/r", put("private/r", run_)))),
            ("a plan without its release", "release.json is missing", lambda: put("private/plan.json", plan())), ("a link", "is a link", lambda: (put("private/m.json", man()), put("ops/releases/1.0/y.json", man()), made[-1].unlink(), os.symlink(root / "private/m.json", made[-1]))),
            ("larger than a record", "not readable as one", lambda: put("ops/releases/1.0/m.json", "x" * (RECORD_MAX + 1)))):
        records_()
        case(label, why, unknown=True)
    if not (hasattr(os, "geteuid") and os.geteuid() == 0):
        for where, why in (("ops/releases/1.0/m.json", "could not be searched"), ("private/m.json", "could not be searched")):
            put(where, man())
            os.chmod(root / where, 0)
            case(f"unreadable: {where}", why, unknown=True)

    # Between the question and the removal; and what is not a record's goes on
    put("ops/releases/1.0/m.json", man())

    def meanwhile(_):
        put("ops/releases/1.0/late.json", man(f"{inside}/a.pkg"))
        return True, "CLEAR"
    done, text = cleanup(proj, work["held"]["id"], quote(), use=meanwhile)
    state = next(x for x in proj.load()["workspaces"] if x["id"] == work["held"]["id"])["state"]
    expect("release: one that appears after the first question", not done and ref + "a.pkg" in text and (root / inside / "a.pkg").exists() and state == "completed", (text, state))
    with contextlib.suppress(ImportError):
        import fcntl
        fd = os.open(root / "ops/releases", os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_EX)
        done, text = cleanup(proj, work["other"]["id"], quote(), use=free)
        os.close(fd)
        expect("release: while a record is being changed", not done and "is being changed" in text and Path(work["other"]["path"]).exists(), text)
    done, text = cleanup(proj, work["other"]["id"], quote(), use=free)
    expect("release: the twin: an unrelated scratch is removed beside it", done and not Path(work["other"]["path"]).exists() and "not eligible" in says(), text)
    for x in made:
        x.unlink()
    done, text = cleanup(proj, work["held"]["id"], quote(), use=free)
    expect("release: the twin: and this one when nothing names it", done and not Path(work["held"]["path"]).exists(), text)


def _protected_tests(tmp: Path, expect, quote, go, repo) -> None:
    """What no registration or retention overrides, in the listing and in the removal: git, the paths that records name, other registrations; and the lock.
    Each condition has a workspace of its own, registered (r) or a run's scratch (s)."""
    root, work, unused = repo(tmp, "protected"), {}, lambda _: (True, "CLEAR")

    def git(*a, at=root):
        subprocess.run(["git", "-C", str(at), "-c", "user.email=a@example.invalid", "-c", "user.name=a", *a], check=True, capture_output=True)
    (root / ".gitignore").write_text(".agent-state/\nws/\n")
    git("add", "-A")
    git("commit", "-qm", "x")
    led, proj = Ledger(root, "t"), Project(root)
    project_init(proj, "protected")
    project_registers(proj, [])
    project_root(proj, [root])

    def add(path: Path, retention="disposable", **kw) -> dict:
        (path / "work").mkdir(parents=True, exist_ok=True)
        (path / "work" / "f").write_text("x")
        ident = workspace_add(proj, led, path, "p", retention, **kw)
        workspace_state(proj, ident, "completed")
        return next(w for w in proj.load()["workspaces"] if w["id"] == ident)

    def make(*names, at=None) -> None:
        for n in names:
            if n.startswith("s "):
                go(led, "import os, pathlib as p; (p.Path(os.environ['BUDGET_SCRATCH']) / 'f').write_text('x')", op_id=n.replace(" ", "-"), scratch=True)
            work[n] = proj.load()["workspaces"][-1] if n.startswith("s ") else add((at or root / "ws") / n.split(" ", 1)[1].replace(" ", "-"))

    def file(n: str, at=root) -> str:
        return os.path.relpath(Path(work[n]["path"]) / "work" / "f", at)

    def case(label: str, why: dict) -> None:
        """Everything in `why` is protected for that reason, listed and asked to be removed. Everything else: a scratch is eligible, and what is merely
        registered is unknown, and for no other reason not eligible."""
        lines = project_lines(proj)[1]
        for n, w in work.items():
            line = next(x for x in lines if w["id"] in x)
            expect(f"protected: {label}: {n}", ("not eligible" in line and why[n] in line) if n in why else "not eligible" not in line if n.startswith("s ") else
                   re.search("not eligible: its class is not established, [^;]*$", line), line)
            if n in why and n.startswith("s "):
                done, text = cleanup(proj, w["id"], quote(), use=unused)
                expect(f"protected: {label}: {n}: not removed", not done and why[n] in text and (Path(w["path"]) / "work" / "f").exists(), text)

    # what git tracks: staged, committed, and deleted from the index only; any repository around it
    tracks, named, inside = "git tracks files in it", "h.md names it", tmp / "elsewhere"
    make("r staged", "s staged", "r committed", "s committed", "r unstaged", "s unstaged", "r no-longer", "r Case", "r its own", "r plain", "s plain")
    make("r below", at=root / "ws" / "other")
    make("r outside", "r twin", at=inside)
    git("add", "-f", *map(file, ("r committed", "s committed", "r unstaged", "s unstaged", "r no-longer")))
    git("commit", "-qm", "y")
    git("rm", "-q", "--cached", file("r no-longer"))
    git("commit", "-qm", "z")
    git("rm", "-q", "--cached", file("r unstaged"), file("s unstaged"))
    git("add", "-f", file("r staged"), file("s staged"))
    git("update-index", "--add", "--cacheinfo", f"100644,{'1' * 40},ws/cASE/work/f")
    for n, at in (("r its own", Path(work["r its own"]["path"])), ("r below", root / "ws" / "other"), ("r outside", inside)):
        git("init", "-q", at=at)
        git("add", file(n, at), at=at)
    held = {n: tracks for n in work if n not in ("r no-longer", "r plain", "s plain", "r twin")}
    os.environ["GIT_INDEX_FILE"], os.environ["GIT_DIR"] = str(tmp / "no-index"), str(tmp / "no-dir")      # as in a hook: another repository's
    case("git", held)
    del os.environ["GIT_INDEX_FILE"], os.environ["GIT_DIR"]
    index = (root / ".git" / "index").read_bytes()
    (root / ".git" / "index").write_bytes(b"DIRC")
    case("an index that cannot be read", {**{n: "what git tracks" for n in work if "outside" not in n and "twin" not in n}, "r outside": tracks})
    (root / ".git" / "index").write_bytes(index)

    # what records name by path, and what else is registered there
    work.clear()
    make("r relative", "r itself", "r absolute", "s absolute", "r depended on", "r evidence", "s evidence", "r class", "s root", "r root", "r disposable", "s spare", "r take-1", "r it")
    make("r in original", at=root / "ws" / "original")
    make("r in a root", at=root / "ws" / "root")
    make("r in a folder", "r in another", at=root / "ws" / "folder")
    make("r far", "r also far", "r twin", at=inside / "2")
    note = root / ".agent-state" / "handoffs" / "history" / "h.md"
    note.parent.mkdir(parents=True)
    text = "\n".join((f"Checkout: host:{root}", f"`{file('r relative')}`", f"see ws/itself. {root}/{file('r absolute')}", work["s absolute"]["path"], work["r far"]["path"], f"{os.path.relpath(work['r also far']['path'], root)}/x",
                      "ws/take-10, ws/take-1.bak, it, ws/folder/x, ws"))
    note.write_text(text)
    add(root / "ws" / "more", depends=[file("r depended on")])
    for n, retention, kw in (("r evidence", "qualification", {}), ("s evidence", "original", {}), ("r class", "disposable", {"storage_class": "2-evidence"}), ("r disposable", "disposable", {"storage_class": "5-intermediate"})):
        add(Path(work[n]["path"]) / "inner", retention, **kw)
    add(root / "ws" / "original", "original")
    project_root(proj, [root / "ws" / "root", Path(work["s root"]["path"]) / "work", Path(work["r root"]["path"])], storage_class="4-state")
    project_root(proj, [root], storage_class="1-source")
    held = {**{n: named for n in ("r relative", "r itself", "r absolute", "s absolute", "r far", "r also far")}, "r depended on": " names it", "r evidence": "registered as qualification", "s evidence": "registered as original",
            "r class": "registered as 2-evidence", "r in original": "it lies in", "r in a root": "it lies in", "s root": "registered as 4-state", "r root": "registered as 4-state"}
    case("records", held)
    note.write_text(text + "\nkeep `ws/folder/` and .agent-state/scratch/")
    case("a handoff names what contains it", {**held, **{n: named for n in work if n.startswith("s ") or " in a" in n}, "r in a root": "it lies in"})
    os.symlink(tmp, note.parent / "more")
    case("a folder of handoffs that is not read", {n: "is a link to a folder" for n in work})
    (note.parent / "more").unlink()
    note.unlink()

    # a run's own scratch is established as one, interrupted or not, and holds no repository; none is asked about itself
    import shutil
    earlier = {n: work[n] for n in ("s absolute", "s spare")}
    work.clear()
    make("s top", "s deep", "s Case", "s pointer", "s bare", "s like one", "s unmarked", "s another's", "s replaced", "s partial", "s partial repo", "s emptied", "s gone", "s last")
    at, marker = {n: Path(work[n]["path"]) for n in work}, module("artifact_ops").MARKER
    for n, where in (("s top", ".git"), ("s deep", "work/a/b/.git"), ("s Case", "work/.GIT"), ("s partial repo", "work/.git"), *(("s bare", f"work/x/{x}") for x in ("HEAD", "objects", "refs")), ("s like one", "work/refs"), ("s like one", "work/git")):
        (at[n] / where).mkdir(parents=True)
    for n, where in (("s pointer", "work/.git"), ("s like one", "work/HEAD"), ("s like one", "work/.gitignore"), ("s another's", marker)):
        (at[n] / where).write_text('{"id": "x"}')
    (at["s unmarked"] / marker).unlink()
    at["s replaced"].rename(tmp / "replaced")
    shutil.copytree(tmp / "replaced", at["s replaced"])
    work["r claimed"] = add(root / ".agent-state" / "scratch" / "claimed")

    def change(changes: dict) -> None:
        data = proj.load()
        for n, new in changes.items():
            next(w for w in data["workspaces"] if w["id"] == work[n]["id"]).update(new)
        proj.save(data)
    failed, asked, real = {"state": "cleanup-failed", "outcome": "removal started, not finished"}, [], _git_search
    change({"s partial": failed, "s partial repo": failed, "r claimed": {"run_owned": True}})
    globals()["_git_search"] = lambda top, *a: asked.append(Path(top)) or real(top, *a)
    repository = "repository"
    case("scratch", {**{n: repository for n in ("s top", "s deep", "s Case", "s pointer", "s bare", "s partial repo")}, "s unmarked": "it has no marker", "s another's": "marker names another", "s replaced": "another directory", "r claimed": "it has no marker"})
    globals()["_git_search"] = real
    expect("protected: scratch: no repository in one is asked", asked and not any(lies_in(x, p) for x in asked for p in at.values()), asked)
    for n in ("s emptied", "s gone"):
        shutil.rmtree(at[n])
    os.mkdir(at["s emptied"])
    change({"s emptied": {"ino": os.lstat(at["s emptied"]).st_ino}})
    says = lambda n: str(cleanup_blockers(proj, proj.load(), next(w for w in proj.load()["workspaces"] if w["id"] == work[n]["id"])))  # noqa: E731
    expect("protected: scratch: emptied, and no interrupted removal is recorded", "it has no marker" in says("s emptied") and not cleanup(proj, work["s emptied"]["id"], quote(), use=unused)[0], says("s emptied"))
    change({"s emptied": failed, "s gone": failed})
    expect("protected: scratch: an interrupted removal is listed, and gone is not", says("s emptied") == says("s partial") == "[]" and "No such file" in says("s gone"), (says("s emptied"), says("s partial"), says("s gone")))
    for n in ("s emptied", "s partial", "s gone"):
        done, said = cleanup(proj, work[n]["id"], quote(), use=unused)
        expect(f"protected: scratch: {n}: the interrupted removal is finished", done and not at[n].exists(), said)

    code = go(led, "import os, pathlib as p; (p.Path(os.environ['BUDGET_SCRATCH']) / '.git').mkdir()", op_id="with-a-repository", scratch=True, remove_scratch=True, cleanup_approval=quote())
    w = proj.load()["workspaces"][-1]
    expect("protected: scratch: a command whose scratch holds a repository does not remove it, and says so", code == 1 and w["state"] == "completed" and Path(w["path"], "work", ".git").is_dir(), (code, w))

    # the lock: nothing to hold only where there are established to be no records
    def lock(text: str, label: str) -> None:
        with _release_lock(root) as why:
            expect(f"protected: lock: {label}", text in str(why), why)
        if text != "None":
            done, said = cleanup(proj, work["s last"]["id"], quote(), use=unused)
            expect(f"protected: lock: {label}: not removed", not done and text in said and Path(work["s last"]["path"]).exists(), said)
    lock("None", "no records yet")
    os.symlink(tmp / "not mounted", root / "ops")
    lock("cannot be taken (ops is not a plain folder)", "a link that leads nowhere")
    (root / "ops").unlink()
    (root / "ops" / "releases").mkdir(parents=True)
    lock("None", "it can be taken")
    real, sys.modules["fcntl"] = sys.modules.get("fcntl"), None
    lock("cannot be taken", "no file locks here")
    sys.modules["fcntl"] = real
    if not (hasattr(os, "geteuid") and os.geteuid() == 0):
        for at in (root / "ops" / "releases", root / "ops"):
            os.chmod(at, 0)
            lock("cannot be taken", f"{at.name} cannot be opened")
            os.chmod(at, 0o700)
    work.update(earlier)
    for n in ("s like one", "s last", *earlier):
        done, said = cleanup(proj, work[n]["id"], quote(), use=unused)
        expect(f"protected: the twin: {n} is removed when nothing holds it", done and not Path(work[n]["path"]).exists(), said)


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main())
