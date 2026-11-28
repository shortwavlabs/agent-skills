#!/usr/bin/env python3
"""Resource budgeting: declared task budgets, a cumulative ledger, measured and reported actuals, verdicts.

    budget.py declare --limit DIM=N... [--hard DIM=N]... [--owner-quote TEXT --by ID | --standing REF --by ID]
    budget.py check --estimate DIM=LOW:HIGH... --basis TEXT       verdict for a planned operation
    budget.py run [--op ID] [--what TEXT] [--estimate DIM=LOW:HIGH... --basis TEXT] [--watch PATH]...
                  [--max-wall-hours H] [--none DIM]... -- COMMAND...
    budget.py record --op ID --what TEXT --set DIM=VALUE|unknown... --label L --basis TEXT
    budget.py ingest MANIFEST                                     a research-provenance run manifest, once
    budget.py ci --run ID [--repo OWNER/NAME]                     GitHub Actions spending, estimated
    budget.py status [--handoff | --all]
    budget.py --self-test
Every command takes --task T (default: the current branch), --budget PATH (default ops/budget.json) and
--ledger-dir DIR (default .agent-state/budget) before it.

Verdicts, per dimension and overall (the worst wins): within (0), unknown or reassess (1), needs-authorization (3),
hard-stop (4). The known sum is a lower bound; an explicit null is unknown, never zero; a dimension the task neither
limits nor estimates is not tracked. Without a budget file, per-operation thresholds are unknown. A limit at or above
a threshold, or with unknown thresholds, needs an authorization reference, whose status is structural only: only
agent-handoff's verify-auth can verify a standing one. `run` is the only executor: it refuses an operation whose
verdict is needs-authorization or hard-stop, measures elapsed and CPU time (and disk growth of watched paths), and
stops the command's process group at the remaining hard wall-time limit. Everything else is advisory. The ledger is
private (.agent-state/), written atomically under a lock, so several sessions can share a task. Standard library only.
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
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DIMS = ("cpu_hours", "wall_hours", "storage_gib", "network_gib", "ci_usd", "api_usd", "paid_gpu_usd")
RANK = {"within": 0, "unknown": 1, "reassess": 2, "needs-authorization": 3, "hard-stop": 4}
EXIT = {"within": 0, "unknown": 1, "reassess": 1, "needs-authorization": 3, "hard-stop": 4}
FINISHED = ("completed", "failed", "stopped")
DEFAULT_OVERRUN = 1.25           # RFC 0001 D9: the approved material-deviation factor, when no budget file says otherwise
STANDARD_RUNNER = re.compile(r"^(ubuntu|windows|macos)-(latest|[0-9][0-9.]*)$")
_modules: dict = {}


def module(name: str):
    """A shared module: the generated copy beside this script, or the repository's own source."""
    if name not in _modules:
        path = HERE / f"{name}.py"
        if not path.exists():
            repo = HERE.parent.parent.parent
            path = repo / ("scripts" if name == "operational_records" else "operational") / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"budget_{name}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _modules[name] = mod
    return _modules[name]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def checker():
    rec = module("operational_records")
    return rec.Checker(rec.load_formats())


def parse(items, ranges: bool) -> dict:
    out = {}
    for item in items or []:
        name, _, value = item.partition("=")
        if name not in DIMS:
            raise SystemExit(f"error: unknown dimension {name!r} (known: {', '.join(DIMS)})")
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
    def __init__(self, root: Path, task: str, ledger_dir: Path | None = None, budget: Path | None = None):
        self.root, self.task = root, task
        self.dir = ledger_dir or root / ".agent-state" / "budget"
        name = f"{urllib.parse.quote(task, safe='-_.')}.{hashlib.sha256(task.encode()).hexdigest()[:10]}.json"
        self.path = self.dir / name
        self.budget_path = budget or root / "ops" / "budget.json"

    def budget(self) -> dict | None:
        """The owner's budget file, or None (thresholds unknown). An invalid file is an error, never ignored."""
        if not self.budget_path.exists():
            return None
        data = module("operational_records").strict_json(self.budget_path.read_text(encoding="utf-8"))
        problems = checker().check_json(data, self.budget_path.name)
        problems += [f"{self.budget_path.name}: unknown dimension {k!r}" for k in data.get("per_operation", {})
                     if k not in DIMS] if isinstance(data, dict) and isinstance(data.get("per_operation"), dict) else []
        if problems:
            raise SystemExit("error: the budget file is invalid:\n  " + "\n  ".join(problems))
        return data

    def load(self) -> dict:
        if not self.path.exists():
            return {"kind": "ledger", "version": 1, "task": self.task, "limits": {}, "hard": {}, "authorizations": [],
                    "operations": []}
        data = module("operational_records").strict_json(self.path.read_text(encoding="utf-8"))
        problems = checker().check_json(data, self.path.name)
        if not problems and data["task"] != self.task:
            problems.append(f"{self.path.name}: the ledger belongs to task {data['task']!r}")
        if not problems:
            for where, dims in [("limits", data["limits"]), ("hard", data["hard"])] + \
                    [(f"operations.{o['id']}.actual", o["actual"]) for o in data["operations"]]:
                problems += [f"{where}: unknown dimension {k!r}" for k in dims if k not in DIMS]
        if problems:
            raise SystemExit("error: the ledger is invalid; it is never trusted or rewritten:\n  " + "\n  ".join(problems))
        return data

    def save(self, data: dict) -> None:
        problems = checker().check_json(data, self.path.name)
        if problems:
            raise SystemExit("error: refusing to write an invalid ledger: " + "; ".join(problems))
        state = self.root / ".agent-state"
        if self.dir.is_relative_to(state) and not (state / ".gitignore").exists():
            state.mkdir(parents=True, exist_ok=True)
            (state / ".gitignore").write_text("*\n")           # self-ignoring, before anything else is written there
        self.dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=f".{self.path.name}.")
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
        self.dir.mkdir(parents=True, exist_ok=True)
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


def find_op(data: dict, op_id: str) -> dict | None:
    return next((o for o in data["operations"] if o["id"] == op_id), None)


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


def evaluate(data: dict, budget: dict | None, planned: dict | None = None) -> tuple[str, dict, list[str]]:
    """(overall verdict, per-dimension rows, reasons) for the ledger, plus an optional planned estimate."""
    overrun = budget["material_overrun"] if budget else DEFAULT_OVERRUN
    thresholds = budget["per_operation"] if budget else None
    authorized = bool(data["authorizations"])
    rows, reasons = {}, []
    for dim in tracked(data, planned):
        known = sum(o["actual"][dim] for o in data["operations"]
                    if o["status"] in FINISHED and o["actual"].get(dim) is not None)
        unknown = [o["id"] for o in data["operations"] if o["status"] in FINISHED and dim in o["actual"]
                   and o["actual"][dim] is None]
        pending = sum(o.get("estimate", {}).get(dim, {}).get("high", 0) for o in data["operations"]
                      if o["status"] in ("planned", "running"))
        new = (planned or {}).get(dim, {}).get("high", 0)
        limit, hard = data["limits"].get(dim), data["hard"].get(dim)
        verdict, why = "within", []
        if hard is not None and known > 0 and known >= hard:
            verdict, why = "hard-stop", [f"{dim}: {known:g} already reaches the hard limit {hard:g}"]
        elif hard is not None and known + pending + new > hard:
            verdict, why = "needs-authorization", [f"{dim}: {known:g} + planned {pending + new:g} would pass the hard "
                                                   f"limit {hard:g}; only the owner can raise it"]
        elif limit is not None and known + pending + new > limit:
            verdict, why = "needs-authorization", [f"{dim}: {known:g} + planned {pending + new:g} would pass the task "
                                                   f"budget {limit:g}"]
        elif planned and dim in planned and not (authorized and limit is not None):
            threshold = thresholds.get(dim) if thresholds is not None else None
            if thresholds is None:
                verdict, why = "unknown", [f"{dim}: no budget file, so the per-operation threshold is unknown"]
            elif threshold is not None and new > 0 and new >= threshold:
                verdict, why = "needs-authorization", [f"{dim}: the estimate's high value {new:g} reaches the "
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
    if planned and not rows:
        overall = "unknown"
    return overall, rows, reasons


# --- commands -----------------------------------------------------------------------------------------------------

def declare(led: Ledger, limits: dict, hard: dict, reference: dict | None) -> list[str]:
    """Sets the task budget. A limit at or above a per-operation threshold (or with no budget file) needs an
    authorization reference; lowering never does. Returns notes."""
    budget, notes = led.budget(), []
    with led.locked():
        data = led.load()
        needs = []
        for kind, values in (("limits", limits), ("hard", hard)):
            for dim, value in values.items():
                if value is None:
                    raise SystemExit(f"error: a limit cannot be unknown ({dim})")
                previous = data[kind].get(dim)
                if previous is not None:
                    if value > previous:                           # any raise of a declared value needs the owner
                        needs.append(f"{dim} ({kind})")
                    continue
                threshold = budget["per_operation"].get(dim) if budget else None
                if value > 0 and (budget is None or (threshold is not None and value >= threshold)):
                    needs.append(f"{dim} ({kind})")
        merged_limits, merged_hard = {**data["limits"], **limits}, {**data["hard"], **hard}
        for dim in set(merged_limits) & set(merged_hard):
            if merged_limits[dim] > merged_hard[dim]:
                raise SystemExit(f"error: the task budget for {dim} ({merged_limits[dim]:g}) cannot exceed its hard limit "
                                 f"({merged_hard[dim]:g})")
        if needs and reference is None:
            raise SystemExit(f"needs-authorization: raising {', '.join(needs)} needs the owner's approval "
                             "(--owner-quote with --by, or --standing with --by); for a standing cost-only entry, verify "
                             "it first: handoff.py verify-auth --action spend-budget --level R2 --aspect spend "
                             f"--purpose {led.task} --cost-usd <amount>")
        if reference is not None:
            problems = []
            c = checker()
            c.check_object(reference, "authorization-reference", "authorization", problems)
            if problems:
                raise SystemExit("error: " + "; ".join(problems))
            data["authorizations"].append(reference)
            status = c.references[-1][1] if c.references else "invalid"
            notes.append(f"authorization recorded with structural status {status}: it grants no authority by itself")
        data["limits"].update(limits)
        data["hard"].update(hard)
        led.save(data)
    return notes


def disk_bytes(paths) -> int | None:
    """Allocated bytes under the watched paths; None if any cannot be read."""
    total = 0
    try:
        for p in paths:
            p = Path(p)
            if not p.exists():
                continue
            items = [p] if not p.is_dir() else [Path(t) / f for t, ds, fs in os.walk(p) for f in fs + ds]
            for item in items:
                st = item.lstat()
                total += getattr(st, "st_blocks", 0) * 512 or st.st_size
    except OSError:
        return None
    return total


def run(led: Ledger, command: list[str], op_id: str | None = None, what: str | None = None, estimate=None,
        basis: str | None = None, watch=(), max_wall_hours: float | None = None, none=(), out=print) -> int:
    """Executes COMMAND as one operation of the task: refuses it when the verdict forbids it, measures it, and stops
    its process group at the remaining hard wall-time limit."""
    pi = module("process_identity")
    budget = led.budget()
    with led.locked():
        data = led.load()
        verdict, _, reasons = evaluate(data, budget, estimate or None)
        if verdict in ("needs-authorization", "hard-stop"):
            for r in reasons:
                out(f"  {r}")
            out(f"refused: {verdict}")
            return EXIT[verdict]
        op_id = op_id or new_op_id(data)
        if find_op(data, op_id) is not None:
            raise SystemExit(f"error: operation {op_id} already exists in this task")
        wall_left = None
        if "wall_hours" in data["hard"]:
            used = sum(o["actual"].get("wall_hours") or 0 for o in data["operations"] if o["status"] in FINISHED)
            wall_left = max(0.0, data["hard"]["wall_hours"] - used) * 3600
        if max_wall_hours is not None:
            wall_left = min(wall_left, max_wall_hours * 3600) if wall_left is not None else max_wall_hours * 3600
        op = {"id": op_id, "what": what or " ".join(command)[:200], "status": "running", "started": now(),
              "actual": {}, "agent": os.environ.get("USER", "agent")}
        if estimate:
            op["estimate"] = {"basis": basis or "not stated", **estimate}
        data["operations"].append(op)
        led.save(data)
    for r in reasons:
        out(f"  note: {r}")
    before = disk_bytes(watch) if watch else None
    usage0 = _children_cpu()
    t0 = time.monotonic()
    stopped = False
    try:
        child = subprocess.Popen(command, start_new_session=True)
    except OSError as e:
        child, code = None, 127
        out(f"error: cannot start {command[0]}: {e}")
    if child is not None:
        try:
            try:                                                   # bookkeeping never leaves the child unwaited
                here, start = pi.here(), pi.process_start(child.pid)
                _update(led, op_id, job={"agent": op["agent"], "host": here["host"],
                                         "pid": child.pid if start else None, "process_start": start,
                                         **({"boot": here["boot"]} if here["boot"] else {})})
            except (Exception, SystemExit) as e:  # noqa: BLE001
                out(f"  note: the job's identity was not recorded ({e})")
            code = child.wait(timeout=wall_left)
        except subprocess.TimeoutExpired:
            stopped = True
            _stop(child)
            code = 124
        except KeyboardInterrupt:
            stopped = True
            _stop(child)
            code = 130
        finally:
            if child.poll() is None:
                stopped = True
                _stop(child)
                code = 130
    elapsed = time.monotonic() - t0
    cpu = _children_cpu()
    actual = {"wall_hours": elapsed / 3600}
    labels = {"wall_hours": "VERIFIED"}
    if cpu is not None and usage0 is not None:
        actual["cpu_hours"] = max(0.0, cpu - usage0) / 3600
        labels["cpu_hours"] = "OBSERVED" if stopped else "VERIFIED"   # a stopped group's unreaped children are missed
    else:
        actual["cpu_hours"] = None
    if watch:
        after = disk_bytes(watch)
        actual["storage_gib"] = None if before is None or after is None else max(0, after - before) / 2**30
        if actual["storage_gib"] is not None:
            labels["storage_gib"] = "VERIFIED"
    current = led.load()
    declared = set(current["limits"]) | set(current["hard"]) | set(estimate or {})
    for dim in declared - set(actual):
        actual[dim] = 0.0 if dim in none else None                     # unmeasured stays unknown, unless declared none
        if dim in none:
            labels[dim] = "INFERRED"
    status = "stopped" if stopped else ("completed" if code == 0 else "failed")
    _update(led, op_id, status=status, ended=now(), actual=actual, labels=labels)
    out(f"{op_id}: {status} (exit {code}) in {elapsed:.1f} s" + (", stopped at the wall-time limit" if code == 124 else ""))
    return code


def _children_cpu() -> float | None:
    try:
        import resource
    except ImportError:
        return None
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def _stop(child: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(child.pid, sig)
        try:
            child.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            continue


def _update(led: Ledger, op_id: str, **fields) -> None:
    with led.locked():
        data = led.load()
        op = find_op(data, op_id)
        op.update({k: v for k, v in fields.items() if v is not None})
        led.save(data)


def record(led: Ledger, op_id: str, what: str, values: dict, label: str, basis: str) -> None:
    """Records actuals measured or reported elsewhere (an inference bill, a download size). null stays unknown."""
    with led.locked():
        data = led.load()
        op = find_op(data, op_id)
        if op is None:
            op = {"id": op_id, "what": what, "status": "completed", "actual": {}}
            data["operations"].append(op)
        op["actual"].update(values)
        op.setdefault("labels", {}).update({d: label for d, v in values.items() if v is not None})
        op["basis"] = basis
        if op["status"] in ("planned", "running"):
            op["status"] = "completed"
        led.save(data)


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
        op["status"] = status if op["status"] not in FINISHED else op["status"]
        op["run"] = manifest["id"]
        if "estimate" in manifest and "estimate" not in op:
            op["estimate"] = manifest["estimate"]
        for dim, value in manifest["cost"].items():
            if dim in DIMS and op["actual"].get(dim) is None:
                op["actual"][dim] = value
                if value is not None:
                    op.setdefault("labels", {})[dim] = "REPORTED"
        for key in ("started", "ended"):
            if manifest.get(key) and key not in op:
                op[key] = manifest[key]
        led.save(data)
    return manifest["id"]


def ci(led: Ledger, run_id: str, repo: str | None = None, gh=None) -> tuple[float | None, str]:
    """Estimates a GitHub Actions run's spending from its jobs' durations (each rounded up to the minute) and runner
    labels, priced from the budget file's dated price list. Unknown when anything needed is missing."""
    gh = gh or _gh
    budget = led.budget()
    repo = repo or _repo_name(led.root)
    if repo is None:
        raise SystemExit("error: give --repo OWNER/NAME")
    info, jobs = gh(f"repos/{repo}"), gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")
    value, basis = None, ""
    if info is None or jobs is None:
        basis = "GitHub could not be read: unknown"
    elif jobs.get("total_count", 0) > len(jobs.get("jobs", [])):
        basis = "more than 100 jobs: unknown"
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
        op["actual"]["ci_usd"] = value
        op["labels"] = {"ci_usd": "INFERRED"} if value is not None else {}
        op["basis"] = basis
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


def status(led: Ledger, handoff: bool = False) -> tuple[str, list[str]]:
    pi = module("process_identity")
    budget = led.budget()
    data = led.load()
    verdict, rows, reasons = evaluate(data, budget)
    lines = []
    if handoff:
        for dim, r in rows.items():
            limit = r["limit"] if r["limit"] is not None else r["hard"]
            spent = f"{r['known']:g}" + (f" plus {r['unknown']} unknown" if r["unknown"] else "")
            remains = f"{limit - r['known']:g} at most" if limit is not None else "no limit declared"
            lines.append(f"- {dim}: spent {spent}; limit {limit if limit is not None else 'none'}; remains {remains}")
        lines.append(f"- verdict: {verdict} (budget.py status --task {led.task})")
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
    local = pi.here()
    for o in data["operations"]:
        if o["status"] in ("running", "planned"):
            job = o.get("job")
            state = pi.liveness(job.get("pid"), job.get("process_start"), job.get("host"), job.get("boot"), local) \
                if job else ("unknown", "no process recorded")
            lines.append(f"  job {o['id']} ({o['what']}): {o['status']} since {o.get('started', '?')}; {state[0]}: {state[1]}")
    return verdict, lines


# --- command line -------------------------------------------------------------------------------------------------

def reference_from(args, task: str, dims: dict) -> dict | None:
    if not (args.owner_quote or args.standing):
        return None
    if not args.by:
        raise SystemExit("error: --by IDENTITY is required with an authorization")
    scope = f"Budget for task {task}: " + ", ".join(f"{k} {v:g}" for k, v in dims.items())
    if args.owner_quote:
        return {"level": "R2", "scope": scope, "source": "owner-session", "by": args.by,
                "ref": f"owner session of {now()[:10]}", "quote": args.owner_quote, "granted": now(), "expires": "task-end"}
    return {"level": "R2", "scope": scope, "source": "standing", "by": args.by, "ref": args.standing, "granted": now(),
            "expires": args.expires or "task-end"}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("budget self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="budget.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--task")
    ap.add_argument("--budget")
    ap.add_argument("--ledger-dir")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("declare")
    d.add_argument("--limit", action="append", default=[])
    d.add_argument("--hard", action="append", default=[])
    d.add_argument("--owner-quote", help="the owner's words in this session approving the budget")
    d.add_argument("--standing", help="a standing authorization reference: path@commit#id")
    d.add_argument("--by", help="the approving owner identity, for example github:<login>")
    d.add_argument("--expires")
    c = sub.add_parser("check")
    c.add_argument("--estimate", action="append", default=[], required=True)
    c.add_argument("--basis", required=True)
    r = sub.add_parser("run")
    r.add_argument("--op")
    r.add_argument("--what")
    r.add_argument("--estimate", action="append", default=[])
    r.add_argument("--basis")
    r.add_argument("--watch", action="append", default=[])
    r.add_argument("--max-wall-hours", type=float)
    r.add_argument("--none", action="append", default=[], choices=DIMS, help="this operation does not consume DIM")
    rec = sub.add_parser("record")
    rec.add_argument("--op", required=True)
    rec.add_argument("--what", required=True)
    rec.add_argument("--set", action="append", default=[], required=True)
    rec.add_argument("--label", required=True, choices=["VERIFIED", "OBSERVED", "REPORTED", "INFERRED"])
    rec.add_argument("--basis", required=True)
    ing = sub.add_parser("ingest")
    ing.add_argument("manifest")
    g = sub.add_parser("ci")
    g.add_argument("--run", required=True)
    g.add_argument("--repo")
    s = sub.add_parser("status")
    s.add_argument("--handoff", action="store_true")
    s.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel") or Path.cwd())
    task = a.task or git(root, "symbolic-ref", "--short", "-q", "HEAD")
    if not task:
        ap.error("no current branch: give --task")
    led = Ledger(root, task, Path(a.ledger_dir) if a.ledger_dir else None, Path(a.budget) if a.budget else None)
    try:
        if a.cmd == "declare":
            limits, hard = parse(a.limit, False), parse(a.hard, False)
            for n in declare(led, limits, hard, reference_from(a, task, {**limits, **hard})):
                print("note:", n)
            print(f"declared for task {task}")
        elif a.cmd == "check":
            verdict, _, reasons = evaluate(led.load(), led.budget(), parse(a.estimate, True))
            for x in reasons:
                print("reason:", x)
            print("verdict:", verdict)
            return EXIT[verdict]
        elif a.cmd == "run":
            if not command:
                ap.error("give the command after --")
            return run(led, command, a.op, a.what, parse(a.estimate, True), a.basis, a.watch, a.max_wall_hours, a.none)
        elif a.cmd == "record":
            record(led, a.op, a.what, parse(a.set, False), a.label, a.basis)
            print(f"recorded: {a.op}")
        elif a.cmd == "ingest":
            print("ingested:", ingest(led, Path(a.manifest)))
        elif a.cmd == "ci":
            value, basis = ci(led, a.run, a.repo)
            print(f"ci_usd: {'unknown' if value is None else value} ({basis})")
        elif a.cmd == "status":
            if a.all:
                worst = "within"
                for p in sorted(led.dir.glob("*.json")) if led.dir.exists() else []:
                    t = json.loads(p.read_text()).get("task", "?")
                    v, lines = status(Ledger(root, t, led.dir, led.budget_path))
                    print("\n".join(lines))
                    worst = max(worst, v, key=RANK.get)
                return EXIT[worst]
            verdict, lines = status(led, a.handoff)
            print("\n".join(lines))
            return EXIT[verdict]
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 3 if e.code.startswith("needs-authorization") else 2
        raise
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


# --- self-test ----------------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    """Explicit checks, not assert, so it also runs under python -O. Offline; temporary directories only."""
    failures: list[str] = []

    def expect(label: str, condition: bool, detail="") -> None:
        if not condition:
            failures.append(f"{label}{': ' + str(detail) if detail else ''}")

    def refused(label: str, fn, fragment: str) -> None:
        try:
            fn()
            failures.append(f"{label}: not refused")
        except SystemExit as e:
            expect(label, fragment in str(e.code), e.code)

    quiet = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        budget_file = root / "ops" / "budget.json"
        led = Ledger(root, "feature/x", budget=budget_file)

        # No budget file: thresholds unknown; declaring needs authorization; nothing is invented.
        expect("empty ledger is within", evaluate(led.load(), None)[0] == "within")
        verdict, _, reasons = evaluate(led.load(), None, {"cpu_hours": {"low": 1, "high": 2}})
        expect("unknown threshold", verdict == "unknown" and "threshold is unknown" in reasons[0], (verdict, reasons))
        refused("declare without budget file", lambda: declare(led, {"cpu_hours": 2}, {}, None), "needs-authorization")
        expect("refused declare wrote nothing", not led.path.exists())

        budget_file.parent.mkdir()
        budget_file.write_text(json.dumps({"kind": "budget", "version": 1, "scope": "test",
                                           "approved": {"by": "github:example-owner", "ref": "ops/budget.json@x"},
                                           "per_operation": {"cpu_hours": 8, "wall_hours": 2, "ci_usd": 2, "api_usd": 5},
                                           "material_overrun": 1.25,
                                           "prices": {"as_of": "2026-11-28", "source": "example", "public_repositories_free": True,
                                                      "ci_usd_per_minute": {"linux": 0.006, "macos": 0.062}}}))
        notes = declare(led, {"cpu_hours": 2, "api_usd": 1}, {"wall_hours": 0.01}, None)
        expect("below thresholds needs nothing", notes == [] and led.path.exists(), notes)
        expect("ledger is private", (led.path.stat().st_mode & 0o077) == 0)
        expect("self-ignoring state", (root / ".agent-state" / ".gitignore").read_text() == "*\n")
        refused("raise to threshold", lambda: declare(led, {"cpu_hours": 8}, {}, None), "needs-authorization")
        refused("unknown limit", lambda: declare(led, {"cpu_hours": None}, {}, None), "cannot be unknown")
        ref = {"level": "R2", "scope": "Budget", "source": "owner-session", "by": "github:example-owner",
               "ref": "session", "quote": "yes, up to 8 CPU hours", "granted": now(), "expires": "task-end"}
        notes = declare(led, {"cpu_hours": 8}, {}, ref)
        expect("authorization recorded, structural only", any("grants no authority" in n for n in notes), notes)
        bad_ref = dict(ref, level="R3")
        refused("malformed authorization", lambda: declare(led, {"cpu_hours": 9}, {}, bad_ref), "not one of")
        expect("lowering needs nothing", declare(led, {"cpu_hours": 3}, {}, None) == [])
        refused("any raise of a declared value", lambda: declare(led, {"cpu_hours": 4}, {}, None), "needs-authorization")
        refused("soft and hard checked separately", lambda: declare(led, {"api_usd": 4}, {"api_usd": 4.5}, None),
                "api_usd (limits)")
        refused("budget above its hard limit", lambda: declare(led, {"api_usd": 0.5}, {"api_usd": 0.1}, None),
                "cannot exceed its hard limit")
        ledger_z = Ledger(root, "feature/zero", budget=budget_file)
        data = json.loads(budget_file.read_text())
        data["per_operation"]["paid_gpu_usd"] = 0
        budget_file.write_text(json.dumps(data))
        expect("a zero hard limit needs nothing", declare(ledger_z, {}, {"paid_gpu_usd": 0}, None) == [])
        expect("a zero hard limit is not a hard stop", evaluate(ledger_z.load(), ledger_z.budget())[0] == "within",
               evaluate(ledger_z.load(), ledger_z.budget()))
        verdict, _, reasons = evaluate(ledger_z.load(), ledger_z.budget(), {"paid_gpu_usd": {"low": 0, "high": 0}})
        expect("a zero estimate does not reach a zero threshold", verdict == "within", (verdict, reasons))
        record(ledger_z, "gpu-1", "rented GPU", {"paid_gpu_usd": 0.5}, "REPORTED", "invoice")
        expect("any spend passes a zero hard limit", evaluate(ledger_z.load(), ledger_z.budget())[0] == "hard-stop")
        ledger_a = Ledger(root, "feature/authorized", budget=budget_file)
        declare(ledger_a, {"cpu_hours": 10}, {}, ref)
        expect("lowering above a threshold needs nothing", declare(ledger_a, {"cpu_hours": 9}, {}, None) == [])
        verdict, _, reasons = evaluate(ledger_a.load(), ledger_a.budget(), {"cpu_hours": {"low": 8, "high": 9}})
        expect("an authorized task budget covers its operations", verdict == "within", (verdict, reasons))
        data = ledger_a.load()
        data["operations"].append({"id": "op-running", "what": "long job", "status": "running", "actual": {},
                                   "estimate": {"basis": "pilot", "cpu_hours": {"low": 4, "high": 5}}})
        ledger_a.save(data)
        verdict, _, reasons = evaluate(ledger_a.load(), ledger_a.budget(), {"cpu_hours": {"low": 4, "high": 5}})
        expect("running estimates count as planned", verdict == "needs-authorization" and "planned 10" in reasons[0],
               (verdict, reasons))
        ledger_h = Ledger(root, "feature/hard-only", budget=budget_file)
        declare(ledger_h, {}, {"api_usd": 1}, None)
        verdict, _, reasons = evaluate(ledger_h.load(), ledger_h.budget(), {"api_usd": {"low": 1, "high": 2}})
        expect("planned work cannot pass a hard limit", verdict == "needs-authorization" and "only the owner" in reasons[0],
               (verdict, reasons))

        # Accounting: unknown is a lower bound, never zero; undeclared dimensions do not poison the verdict.
        record(led, "inference-1", "session inference", {"api_usd": None}, "REPORTED", "no usage report")
        verdict, rows, reasons = evaluate(led.load(), led.budget())
        expect("unknown inference", verdict == "unknown" and rows["api_usd"]["unknown"] == 1, (verdict, rows))
        record(led, "inference-1", "session inference", {"api_usd": 0.4}, "REPORTED", "provider usage page")
        expect("known after report", evaluate(led.load(), led.budget())[0] == "within")
        record(led, "download-1", "model download", {"network_gib": None}, "REPORTED", "size not shown")
        verdict, rows, _ = evaluate(led.load(), led.budget())
        expect("an undeclared dimension does not poison", verdict == "within" and rows["network_gib"]["unknown"] == 1,
               (verdict, rows))
        record(led, "download-1", "model download", {"network_gib": 0.2}, "OBSERVED", "Content-Length")
        verdict, _, reasons = evaluate(led.load(), led.budget(), {"api_usd": {"low": 0.5, "high": 0.6}})
        expect("cumulative within", verdict == "within", (verdict, reasons))
        verdict, _, reasons = evaluate(led.load(), led.budget(), {"api_usd": {"low": 0.5, "high": 0.7}})
        expect("cumulative over the task budget", verdict == "needs-authorization" and "task budget 1" in reasons[0],
               (verdict, reasons))
        verdict, _, _ = evaluate(led.load(), led.budget(), {"ci_usd": {"low": 1, "high": 3}})
        expect("per-operation threshold", verdict == "needs-authorization")

        # The executor: measures, refuses over budget, stops at the hard wall limit, never loses the record.
        py = sys.executable
        code = run(led, [py, "-c", "sum(range(10**6))"], op_id="op-measure", estimate={"cpu_hours": {"low": 0, "high": 0.001}},
                   basis="tiny", out=quiet.append)
        op = find_op(led.load(), "op-measure")
        expect("run completes", code == 0 and op["status"] == "completed", (code, op))
        expect("wall measured", op["actual"]["wall_hours"] > 0 and op["labels"]["wall_hours"] == "VERIFIED", op)
        expect("cpu measured or unknown", op["actual"].get("cpu_hours") is None or op["actual"]["cpu_hours"] >= 0, op)
        expect("an unmeasurable declared dimension stays unknown", op["actual"].get("api_usd", "missing") is None, op)
        expect("an undeclared dimension is not recorded", "network_gib" not in op["actual"], op["actual"])
        expect("job identity recorded", op["job"]["pid"] > 0, op.get("job"))
        code = run(led, [py, "-c", "pass"], op_id="op-none", none=["api_usd"], out=quiet.append)
        op = find_op(led.load(), "op-none")
        expect("declared none", op["actual"]["api_usd"] == 0 and op["labels"]["api_usd"] == "INFERRED", op)
        code = run(led, [py, "-c", "import sys; sys.exit(3)"], op_id="op-fail", out=quiet.append)
        expect("failed command", code == 3 and find_op(led.load(), "op-fail")["status"] == "failed")
        refused("duplicate op id", lambda: run(led, [py, "-c", "pass"], op_id="op-fail", out=quiet.append), "already exists")
        t0 = time.monotonic()
        code = run(led, [py, "-c", "import time; time.sleep(30)"], op_id="op-slow", max_wall_hours=0.5 / 3600,
                   out=quiet.append)
        op = find_op(led.load(), "op-slow")
        expect("stopped at the wall limit", code == 124 and op["status"] == "stopped" and time.monotonic() - t0 < 20,
               (code, op["status"]))
        used = sum(o["actual"].get("wall_hours") or 0 for o in led.load()["operations"] if o["status"] in FINISHED)
        declare(led, {}, {"wall_hours": used + 1 / 3600}, None)             # lowering: one more second of wall time
        t0 = time.monotonic()
        code = run(led, [py, "-c", "import time; time.sleep(30)"], op_id="op-hard", out=quiet.append)
        expect("stopped at the hard limit", code == 124 and time.monotonic() - t0 < 20, code)
        expect("hard limit reached", evaluate(led.load(), led.budget())[0] == "hard-stop",
               evaluate(led.load(), led.budget()))
        code = run(led, [py, "-c", "pass"], op_id="op-after", out=quiet.append)
        expect("refused after hard stop", code == 4 and find_op(led.load(), "op-after") is None, code)
        expect("missing command", run(Ledger(root, "other", budget=budget_file), ["/no/such/binary"], out=quiet.append) == 127)
        real_start = module("process_identity").process_start
        module("process_identity").process_start = lambda pid: None      # an unreadable start time
        try:
            code = run(Ledger(root, "unreadable", budget=budget_file), [py, "-c", "pass"], op_id="op-u", out=quiet.append)
        finally:
            module("process_identity").process_start = real_start
        op = find_op(Ledger(root, "unreadable", budget=budget_file).load(), "op-u")
        expect("unreadable start time: pid and start null together", code == 0 and op["job"]["pid"] is None, op)

        # Overrun: actual above 1.25 x the high estimate means reassess.
        led2 = Ledger(root, "feature/y", budget=budget_file)
        record(led2, "op-1", "sweep", {"cpu_hours": 3}, "VERIFIED", "measured")
        data = led2.load()
        data["operations"][0]["estimate"] = {"basis": "pilot", "cpu_hours": {"low": 1, "high": 2}}
        led2.save(data)
        verdict, _, reasons = evaluate(led2.load(), led2.budget())
        expect("reassess", verdict == "reassess" and "1.25 x" in reasons[0], (verdict, reasons))

        # Ingesting a run manifest is idempotent and keeps measured values.
        manifest = root / "run.json"
        m = {"kind": "run", "version": 1, "id": "20261128T120000Z-sweep", "purpose": "exploratory", "question": "q",
             "created": "2026-11-28T12:00:00Z", "source": {"repository": "r", "commit": None, "dirty": None, "verified": False},
             "command": ["x"], "inputs": [], "outputs_class": "disposable-cache", "toolchain": [], "status": "completed",
             "outputs": [], "cost": {"wall_hours": 0.5, "cpu_hours": None}}
        manifest.write_text(json.dumps(m))
        ingest(led2, manifest)
        ingest(led2, manifest)
        ops = [o for o in led2.load()["operations"] if o["id"] == m["id"]]
        expect("ingested once", len(ops) == 1 and ops[0]["actual"] == {"wall_hours": 0.5, "cpu_hours": None}, ops)
        expect("reported label", ops[0]["labels"] == {"wall_hours": "REPORTED"}, ops[0].get("labels"))
        data = led2.load()
        data["operations"].append({"id": "20261128T130000Z-measured", "what": "measured by run", "status": "completed",
                                   "actual": {"wall_hours": 0.1}, "labels": {"wall_hours": "VERIFIED"}})
        led2.save(data)
        manifest.write_text(json.dumps(dict(m, id="20261128T130000Z-measured", cost={"wall_hours": 0.9, "cpu_hours": 0.2})))
        ingest(led2, manifest)
        op = find_op(led2.load(), "20261128T130000Z-measured")
        expect("ingest keeps measured values", op["actual"] == {"wall_hours": 0.1, "cpu_hours": 0.2} and
               op["labels"] == {"wall_hours": "VERIFIED", "cpu_hours": "REPORTED"}, op)
        manifest.write_text(json.dumps(dict(m, kind="claim")))
        refused("not a manifest", lambda: ingest(led2, manifest), "not a valid run manifest")

        # CI: priced from job durations and the dated list; public free; unknown when anything is missing.
        def fake(visibility, jobs):
            return lambda path: {"visibility": visibility} if path.count("/") == 2 else {"total_count": len(jobs), "jobs": jobs}
        job = lambda labels, secs, status="completed": {"name": "j", "labels": labels, "status": status,  # noqa: E731
                                                        "started_at": "2026-11-28T12:00:00Z",
                                                        "completed_at": f"2026-11-28T12:{secs // 60:02d}:{secs % 60:02d}Z"}
        value, basis = ci(led2, "1", "o/r", fake("private", [job(["ubuntu-latest"], 61), job(["macos-15"], 30)]))
        expect("private priced", value == round(2 * 0.006 + 1 * 0.062, 4), (value, basis))
        value, _ = ci(led2, "2", "o/r", fake("public", [job(["macos-15"], 600)]))
        expect("public free", value == 0.0)
        value, basis = ci(led2, "3", "o/r", fake("private", [job(["ubuntu-24.04-16core"], 60)]))
        expect("larger runner unknown", value is None and "not a standard runner" in basis, basis)
        value, basis = ci(led2, "4", "o/r", fake("private", [job(["windows-2025"], 60)]))
        expect("unpriced runner unknown", value is None and "no price" in basis, basis)
        value, basis = ci(led2, "5", "o/r", lambda path: None)
        expect("unreachable unknown", value is None and "could not be read" in basis)
        value, _ = ci(led2, "6", "o/r", fake("private", [job(["ubuntu-latest"], 60, "in_progress")]))
        expect("unfinished unknown", value is None)
        ci(led2, "1", "o/r", fake("private", [job(["ubuntu-latest"], 61)]))
        expect("ci idempotent", sum(1 for o in led2.load()["operations"] if o["id"] == "ci-1") == 1)
        expect("ci unknown makes verdict unknown", evaluate(led2.load(), led2.budget())[0] in ("unknown", "reassess"))

        # Status and the handoff lines; damaged files are never trusted or rewritten.
        verdict, lines = status(led, handoff=True)
        expect("handoff lines", any(l.startswith("- wall_hours: spent") for l in lines) and verdict == "hard-stop", lines)
        verdict, lines = status(led)
        expect("status lists dimensions", any("api_usd" in l for l in lines), lines)
        expect("status compares estimate and actual", any(l.startswith("  estimate vs actual op-measure cpu_hours")
               for l in lines), lines)
        led.path.write_text(led.path.read_text().replace('"task": "feature/x"', '"task": "feature/z"'))
        refused("ledger of another task", led.load, "belongs to task")
        led.path.write_text('{"kind": "ledger", "version": 1, "task": "feature/x", "limits": {"cpu_hour": 1}, "hard": {},'
                            ' "authorizations": [], "operations": []}')
        refused("unknown dimension in ledger", led.load, "unknown dimension 'cpu_hour'")
        before = led.path.read_bytes()
        refused("no write over a damaged ledger", lambda: record(led, "x", "x", {"api_usd": 1.0}, "REPORTED", "b"),
                "never trusted")
        expect("damaged ledger untouched", led.path.read_bytes() == before)
        budget_file.write_text('{"kind": "budget", "version": 2}')
        refused("invalid budget file", led2.budget, "budget file is invalid")
        refused("unknown dimension", lambda: parse(["gpu_hours=1"], False), "unknown dimension")
        refused("inverted range", lambda: parse(["cpu_hours=2:1"], True), "bad value")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            expect("cli exit for invalid budget", main(["--task", "feature/y", "--budget", str(budget_file),
                                                        "--ledger-dir", str(led2.dir), "status"]) == 2)
    return failures


if __name__ == "__main__":
    sys.exit(main())
