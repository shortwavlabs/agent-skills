#!/usr/bin/env python3
"""Research provenance: preserved sources, classified findings and run manifests, checked by digest.

    provenance.py source add FILE --type T --title T --origin O [--revision R] [--no-copy] [--notes N]
    provenance.py finding add --statement S --class C [--basis ID]... [--status open|accepted] [--label L]
                              [--limitation X]... [--contradicts F]... [--by AGENT]
    provenance.py finding update F [--status S] [--reason R] [--superseded-by F] [--resolution R]
                              [--limitation X]... [--contradicts F]... [--label L]
    provenance.py run start --purpose P --question Q [--input PATH|S<n>]... [--held-out PATH|S<n>]...
                            [--config PATH]... [--criteria PATH] [--amendment PATH] [--class C] [--qualifies F]...
                            [--tool T]... [--estimate DIM=LOW:HIGH]... [--basis TEXT] [--stop TEXT] [--slug S] -- COMMAND...
    provenance.py run finish RUN --status completed|failed|aborted [--verdict V] [--summary S]
                            [--output PATH]... [--retention CLASS] [--cost DIM=VALUE|unknown]...
    provenance.py retire RUN PATH --basis demonstrated|backup|accepted-loss|disposable --evidence TEXT
                            --authorization TEXT        records a disposition; deletes nothing
    provenance.py check                  exit 0 valid; 1 problems; 2 unreadable register
    provenance.py cite ID                exit 0 citable; 1 not citable as it stands
    provenance.py --self-test
Every command takes --register PATH before it (default research/provenance.json at the repository root).

The register (`research` version 1) lists original sources (identity, origin, revision, digest, preserved copy) and
findings. A finding's class is the kind of basis it has: measured (a run, or a measurement source), documented (a
source), inferred (premises it lists), hypothetical (none yet). Its label is the evidence label: whether the
recording agent checked it. Run manifests (`run` version 1) are written before a run, next to its results, and
completed when it ends; this tool never runs the command, so a status and a verdict are the finishing agent's report.
The register keeps a digest of what `start` wrote and of what `finish` wrote, so a later edit shows. Finishing a
qualification compares the source revision, checkout, criteria, configuration and evidence with what `start` declared;
any drift, or anything that cannot be compared, makes it inconclusive, whatever verdict is reported. Sources are copied into a content-addressed, read-only
store and never staged or committed by this tool: the project decides whether its store is committed or ignored and
backed up. `check` changes nothing. Reused research is REPORTED until re-verified. Standard library only.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DIMS = ("cpu_hours", "wall_hours", "storage_gib", "network_gib", "ci_usd", "api_usd", "paid_gpu_usd")
CLASSES = ("measured", "documented", "inferred", "hypothetical")
RETENTION = ("original", "qualification", "reference", "diagnostic", "disposable")
DEFAULT_RETENTION = {"evidence": "qualification", "expensive-reproducible": "reference", "disposable-cache": "disposable"}
RETIRE_BASES = {"original": (), "qualification": ("backup",), "reference": ("demonstrated", "backup", "accepted-loss"),
                "diagnostic": ("demonstrated", "backup", "accepted-loss", "disposable"),
                "disposable": ("demonstrated", "backup", "accepted-loss", "disposable")}
STARTED = ("id", "purpose", "question", "created", "source", "command", "inputs", "config", "criteria", "outputs_class",
           "toolchain", "qualifies", "estimate", "stop")                # what start wrote: none of it changes afterwards
HOME_PATH = re.compile(r"(?:/Users/|/home/|\\Users\\)[^\s/\\\"']+")
SETTLED = ("completed", "failed")          # a failed run's manifest supports negative results; unfinished or aborted do not
_modules: dict = {}


def records():
    """The shared record checker: the generated copy beside this script, or the repository's own."""
    if "rec" not in _modules:
        path = HERE / "operational_records.py"
        if not path.exists():
            path = HERE.parent.parent.parent / "scripts" / "operational_records.py"
        spec = importlib.util.spec_from_file_location("provenance_operational_records", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _modules["rec"] = module
    return _modules["rec"]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tree_sha256(path: Path) -> str:
    """A digest of a directory: every file's relative path and content digest, symlinks by target, in sorted order."""
    h = hashlib.sha256()
    for top, dirs, files in os.walk(path, onerror=lambda e: (_ for _ in ()).throw(e)):
        dirs.sort()
        for name in sorted(files + [d for d in dirs if (Path(top) / d).is_symlink()]):
            p = Path(top) / name
            rel = p.relative_to(path).as_posix()
            h.update(f"{rel}\0link:{os.readlink(p)}\n".encode() if p.is_symlink() else f"{rel}\0{sha256_file(p)}\n".encode())
    return h.hexdigest()


def digest(path: Path) -> tuple[str, bool]:
    """(sha256, is_tree) of a file or directory."""
    return (tree_sha256(path), True) if path.is_dir() and not path.is_symlink() else (sha256_file(path), False)


def git_bytes(root: Path, *args: str) -> bytes | None:
    try:
        run = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return run.stdout if run.returncode == 0 else None


def git(root: Path, *args: str) -> str | None:
    out = git_bytes(root, *args)
    return None if out is None else out.decode("utf-8", "surrogateescape")


def start_digest(manifest: dict) -> str:
    return hashlib.sha256(json.dumps({k: manifest[k] for k in STARTED if k in manifest}, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def private_paths(value) -> list[str]:
    """Home-directory paths in a record that is meant to be committed."""
    if isinstance(value, str):
        return HOME_PATH.findall(value)
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [x for item in items for x in private_paths(item)]


def refuse_private(record, what: str) -> None:
    if private_paths(record):
        raise SystemExit(f"error: {what} would record a home-directory path, and these records are meant to be committed: "
                         "use paths relative to the repository")


def repo_root(start: Path) -> Path:
    top = git(start, "rev-parse", "--show-toplevel")
    return Path(top.strip()) if top else start.resolve()


class Register:
    """The register file, its root (paths in records are relative to it) and its store and runs directories."""

    def __init__(self, path: Path):
        self.path = path.resolve()
        existing = next(p for p in self.path.parents if p.exists())     # the register's directory may not exist yet
        self.root = repo_root(existing)
        self.store = self.path.parent / "sources"
        self.runs = self.path.parent / "runs"

    def rel(self, p: Path) -> str:
        p = p.resolve()
        try:
            return p.relative_to(self.root).as_posix()
        except ValueError:
            raise SystemExit(f"error: {p} is outside the repository root {self.root}") from None

    def load(self) -> dict:
        if not self.path.exists():
            return {"kind": "research", "version": 1, "project": self.root.name, "sources": [], "findings": [], "runs": []}
        data = records().strict_json(self.path.read_text(encoding="utf-8"))
        problems = records().Checker(records().load_formats()).check_json(data, self.path.name)
        if problems:
            raise SystemExit("error: the register is invalid; fix it first:\n  " + "\n  ".join(problems))
        return data

    def save(self, data: dict) -> None:
        refuse_private(data, "the register")
        publish(self.path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def publish(path: Path, text: str) -> None:
    """Atomic replacement: never a half-written record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


@contextlib.contextmanager
def locked(path: Path):
    """Serializes writers of one record across sessions (POSIX; elsewhere writes are atomic but unserialized)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:                                            # Windows: atomic replacement only
        yield
        return
    with open(path.with_name(path.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def next_id(items: list, prefix: str) -> str:
    numbers = [int(i["id"][1:]) for i in items if re.fullmatch(prefix + r"[1-9][0-9]*", str(i.get("id")))]
    return f"{prefix}{max(numbers, default=0) + 1}"


def by_id(items: list) -> dict:
    return {i["id"]: i for i in items if isinstance(i, dict) and "id" in i}


# --- sources ------------------------------------------------------------------------------------------------------

def source_add(reg: Register, file: Path, type_: str, title: str, origin: str, revision: str | None,
               copy: bool = True, notes: str | None = None) -> tuple[str, bool]:
    """Registers an original source by digest; copies it into the read-only store unless told not to.
    Returns (id, added). Adding the same bytes again returns the existing entry."""
    if not file.is_file() or file.is_symlink():
        raise SystemExit(f"error: {file} is not a regular file")
    with locked(reg.path):
        data = reg.load()
        digest_ = sha256_file(file)
        for s in data["sources"]:
            if s["sha256"] == digest_:
                return s["id"], False
        preserved = None
        if copy:
            target = reg.store / digest_ / file.name
            if target.exists() and (target.is_symlink() or sha256_file(target) != digest_):
                raise SystemExit(f"error: the store already holds another file at {reg.rel(target)}: investigate it")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(f".{target.name}.part")
                shutil.copyfile(file, tmp)
                if sha256_file(tmp) != digest_:
                    tmp.unlink()
                    raise SystemExit(f"error: {file} changed while it was being copied")
                os.chmod(tmp, 0o444)
                os.replace(tmp, target)
            preserved = reg.rel(target)
        entry = {"id": next_id(data["sources"], "S"), "title": title, "type": type_, "origin": origin,
                 "revision": revision, "retrieved": now(), "sha256": digest_, "preserved": preserved}
        if notes:
            entry["notes"] = notes
        data["sources"].append(entry)
        reg.save(data)
        return entry["id"], True


# --- findings -----------------------------------------------------------------------------------------------------

def finding_add(reg: Register, statement: str, class_: str, basis: list[str], status: str = "open",
                label: str = "UNKNOWN", limitations=(), contradicts=(), by: str = "agent") -> str:
    with locked(reg.path):
        data = reg.load()
        entry = {"id": next_id(data["findings"], "F"), "statement": statement, "class": class_, "basis": list(basis),
                 "status": status, "label": label, "recorded": now(), "by": by}
        if limitations:
            entry["limitations"] = list(limitations)
        if contradicts:
            entry["contradicts"] = list(contradicts)
            entry["resolution"] = None
        data["findings"].append(entry)
        problems = finding_problems(data, entry, load_runs(reg, data, []))
        if problems:
            raise SystemExit("error: " + "; ".join(problems))
        reg.save(data)
        return entry["id"]


def finding_update(reg: Register, fid: str, status=None, reason=None, superseded_by=None, resolution=None,
                   limitations=(), contradicts=(), label=None) -> None:
    with locked(reg.path):
        data = reg.load()
        entry = by_id(data["findings"]).get(fid)
        if entry is None:
            raise SystemExit(f"error: no finding {fid}")
        for key, value in (("status", status), ("reason", reason), ("superseded_by", superseded_by),
                           ("resolution", resolution), ("label", label)):
            if value is not None:
                entry[key] = value
        entry.setdefault("limitations", []).extend(x for x in limitations if x not in entry.get("limitations", []))
        if not entry["limitations"]:
            del entry["limitations"]
        if contradicts:
            entry.setdefault("contradicts", []).extend(c for c in contradicts if c not in entry.get("contradicts", []))
            entry.setdefault("resolution", None)
        problems = records().Checker(records().load_formats()).check_json(data, reg.path.name) + \
            finding_problems(data, entry, load_runs(reg, data, []))
        if problems:
            raise SystemExit("error: " + "; ".join(problems))
        reg.save(data)


def finding_problems(data: dict, f: dict, runs: dict | None = None) -> list[str]:
    """The class, status and basis rules for one finding (form is checked separately)."""
    sources, findings = by_id(data["sources"]), by_id(data["findings"])
    run_ids = {r["id"] for r in data["runs"]}
    runs = runs or {}
    out, fid = [], f["id"]
    for b in f["basis"]:
        if b not in sources and b not in findings and b not in run_ids:
            out.append(f"{fid}: basis {b} is not in the register")
    if fid in f["basis"]:
        out.append(f"{fid}: a finding cannot rest on itself")
    has_run = any(b in run_ids for b in f["basis"])
    has_source = any(b in sources for b in f["basis"])
    measured_source = any(sources.get(b, {}).get("type") == "measurement" for b in f["basis"])
    if f["class"] == "measured" and not (has_run or measured_source):
        out.append(f"{fid}: a measured finding needs a run or a measurement source in its basis")
    if f["class"] == "documented" and not has_source:
        out.append(f"{fid}: a documented finding needs a source in its basis")
    if f["class"] == "inferred" and not f["basis"]:
        out.append(f"{fid}: an inferred finding lists its premises in its basis")
    if f["class"] == "hypothetical" and f["status"] == "accepted":
        out.append(f"{fid}: a hypothesis cannot be accepted; record what established it as a new finding")
    if f["status"] == "accepted":
        for b in f["basis"]:
            dep = findings.get(b)
            if dep is not None and (dep["status"] != "accepted" or dep["class"] == "hypothetical"):
                out.append(f"{fid}: accepted, but rests on {b}, which is {dep['status']} {dep['class']}")
            run = runs.get(b)
            if run is not None and run.get("status") not in SETTLED:
                out.append(f"{fid}: accepted, but rests on run {b}, which is {run.get('status')}")
            elif run is not None and run["purpose"] == "qualification" and run.get("integrity", {}).get("status") != "intact":
                out.append(f"{fid}: accepted, but rests on qualification run {b}, whose identities at completion were not those "
                           "it declared, or could not be established")
    for c in f.get("contradicts", []):
        if c not in findings:
            out.append(f"{fid}: contradicts {c}, which is not in the register")
    if f.get("superseded_by") and f["superseded_by"] not in findings:
        out.append(f"{fid}: superseded by {f['superseded_by']}, which is not in the register")
    return out


def contradictions(data: dict) -> list[tuple[str, str, bool]]:
    """Each contradicting pair once: (a, b, resolved). Resolved when either side records a resolution."""
    findings = by_id(data["findings"])
    pairs = {}
    for f in data["findings"]:
        for c in f.get("contradicts", []):
            if c in findings:
                key = tuple(sorted((f["id"], c)))
                resolved = bool(f.get("resolution")) or bool(findings[c].get("resolution"))
                pairs[key] = pairs.get(key, False) or resolved
    return [(a, b, r) for (a, b), r in sorted(pairs.items())]


# --- runs ---------------------------------------------------------------------------------------------------------

def parse_dims(items, ranges: bool):
    out = {}
    for item in items or []:
        name, _, value = item.partition("=")
        if name not in DIMS:
            raise SystemExit(f"error: unknown dimension {name!r} (known: {', '.join(DIMS)})")
        try:
            if ranges:
                low, _, high = value.partition(":")
                low, high = float(low), float(high or low)
                if not 0 <= low <= high < float("inf"):
                    raise ValueError
                out[name] = {"low": low, "high": high}
            else:
                out[name] = None if value == "unknown" else float(value)
                if out[name] is not None and not 0 <= out[name] < float("inf"):
                    raise ValueError
        except ValueError:
            raise SystemExit(f"error: bad value for {name}: {value!r}") from None
    return out


def resolve_input(reg: Register, data: dict, ref: str, role: str) -> dict:
    sources = by_id(data["sources"])
    if ref in sources:
        s = sources[ref]
        if s["preserved"]:
            p = reg.root / s["preserved"]
            if not p.is_file() or sha256_file(p) != s["sha256"]:
                raise SystemExit(f"error: source {ref}'s preserved copy is missing or changed")
        return {"source": ref, "sha256": s["sha256"], "role": role}
    p = Path(ref)
    if not p.exists():
        raise SystemExit(f"error: input {ref} is neither a source ID nor an existing path")
    d, tree = digest(p)
    entry = {"path": reg.rel(p), "sha256": d, "role": role}
    if tree:
        entry["tree"] = True
    return entry


def run_start(reg: Register, purpose: str, question: str, command: list[str], inputs=(), held_out=(), configs=(),
              criteria: str | None = None, outputs_class: str = "evidence", qualifies=(), tools=(),
              estimate=None, basis: str | None = None, stop: str | None = None, slug: str = "run",
              amendment: str | None = None) -> tuple[str, Path]:
    """Writes the manifest before the run. A qualification run needs a clean, committed source and committed,
    unmodified criteria; otherwise nothing is written."""
    if not command:
        raise SystemExit("error: give the run's command after --")
    head = git(reg.root, "rev-parse", "HEAD")
    status = git(reg.root, "status", "--porcelain")
    if head is None or status is None:
        source = {"repository": reg.root.name, "commit": None, "dirty": None, "verified": False}
    else:
        source = {"repository": reg.root.name, "commit": head.strip(), "dirty": bool(status.strip()), "verified": True}
    crit = None
    if criteria:
        cp = Path(criteria).resolve()
        rel = reg.rel(cp)
        committed = git_bytes(reg.root, "show", f"HEAD:{rel}") if head else None
        current = sha256_file(cp) if cp.is_file() else None
        frozen = committed is not None and current is not None and hashlib.sha256(committed).hexdigest() == current
        crit = {"path": rel, "sha256": current or "0" * 64, "commit": head.strip() if head else "0" * 40,
                "frozen_before_run": frozen}
        if amendment:
            ap = Path(amendment).resolve()
            text = git_bytes(reg.root, "show", f"HEAD:{reg.rel(ap)}") if head else None
            if text is None or not ap.is_file() or hashlib.sha256(text).hexdigest() != sha256_file(ap):
                raise SystemExit("refused: the amendment record is not committed unchanged at HEAD")
            crit["amendment"] = {"path": reg.rel(ap), "sha256": sha256_file(ap)}
    if purpose == "qualification":
        refusals = []
        if not source["verified"]:
            refusals.append("the source is not a git checkout whose commit could be read")
        elif source["dirty"]:
            refusals.append("the source has uncommitted changes (commit or stash them; a qualification run needs a "
                            "clean, committed source)")
        if crit is None:
            refusals.append("a qualification run needs --criteria")
        elif not crit["frozen_before_run"]:
            refusals.append(f"the criteria {crit['path']} are not committed unchanged at HEAD: freeze them first")
        if not qualifies:
            refusals.append("a qualification run needs --qualifies: its independence is judged against those findings")
        if not held_out:
            refusals.append("a qualification run needs --held-out evidence: without any, independence means nothing")
        if refusals:
            raise SystemExit("refused: " + "; ".join(refusals))
    with locked(reg.path):
        data = reg.load()
        findings = by_id(data["findings"])
        for q in qualifies:
            if q not in findings:
                raise SystemExit(f"error: --qualifies {q}: no such finding")
        if purpose == "qualification" and "amendment" not in crit:
            for rid_, old in load_runs(reg, data, []).items():
                if old["purpose"] == "qualification" and set(old.get("qualifies", [])) & set(qualifies) \
                        and old["criteria"]["sha256"] != crit["sha256"]:
                    raise SystemExit(f"refused: {rid_} qualified the same finding against other criteria; changing them "
                                     "needs a committed amendment record citing the owner's approval (--amendment)")
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-") or "run"
        rid, n = f"{stamp}-{slug}", 2
        while rid in {r["id"] for r in data["runs"]}:
            rid, n = f"{stamp}-{slug}-{n}", n + 1
        manifest = {
            "kind": "run", "version": 1, "id": rid, "purpose": purpose, "question": question, "created": now(),
            "source": source, "command": list(command),
            "inputs": [resolve_input(reg, data, r, "input") for r in inputs] +
                      [resolve_input(reg, data, r, "held-out") for r in held_out],
            "outputs_class": outputs_class,
            "toolchain": [f"{platform.system()} {platform.release()}", *tools],
            "status": "planned", "outputs": [], "cost": {}}
        if configs:
            manifest["config"] = [{k: v for k, v in resolve_input(reg, data, c, "config").items() if k != "role"}
                                  for c in configs]
        if crit:
            manifest["criteria"] = crit
        if qualifies:
            manifest["qualifies"] = list(qualifies)
        if estimate:
            manifest["estimate"] = {"basis": basis or "not stated", **estimate}
        if stop:
            manifest["stop"] = stop
        path = reg.runs / f"{rid}.json"
        refuse_private(manifest, "this run")
        problems = records().Checker(records().load_formats()).check_json(manifest, path.name)
        if problems:
            raise SystemExit("error: " + "; ".join(problems))
        publish(path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        data["runs"].append({"id": rid, "path": reg.rel(path), "start_sha256": start_digest(manifest)})
        reg.save(data)
        return rid, path


def completion_problems(reg: Register, data: dict, manifest: dict, outputs) -> tuple[list[str], list[str]]:
    """(drift, unverifiable): how a run's declared identities differ now from what start recorded. It compares both ends
    only: a change undone in between is not seen."""
    drift, blind = [], []
    source, sources = manifest["source"], by_id(data["sources"])
    head, status = git(reg.root, "rev-parse", "HEAD"), git_bytes(reg.root, "status", "--porcelain", "-z", "--untracked-files=all")
    if head is None or status is None:
        blind.append("the source revision and checkout state cannot be read")
    else:
        ours = {reg.path, reg.path.with_name(reg.path.name + ".lock")}
        declared = [Path(o).resolve() for o in outputs]

        def own(name: str) -> bool:
            q = (reg.root / name).resolve()
            return q in ours or reg.runs in q.parents or reg.store in q.parents
        if head.strip() != source["commit"]:                       # committing this tool's records alone moves no source
            moved = git_bytes(reg.root, "diff", "--name-only", "--no-renames", "-z", str(source["commit"]), "HEAD")
            changed = None if moved is None else [x for x in moved.decode("utf-8", "surrogateescape").split("\0") if x and not own(x)]
            if changed is None or changed:
                drift.append(f"the source revision moved from {str(source['commit'])[:12]} to {head.strip()[:12]}" +
                             (f": {', '.join(changed[:3])}" if changed else " and cannot be compared"))
        entries, i = status.decode("utf-8", "surrogateescape").split("\0"), 0
        while i < len(entries):
            entry, i = entries[i], i + 1
            if not entry:
                continue
            names = [entry[3:]]
            if entry[0] in "RC" and i < len(entries):
                names.append(entries[i])
                i += 1
            for name in names:
                q = (reg.root / name).resolve()
                if own(name) or any(q == d or d in q.parents for d in declared):
                    continue                                       # this tool's own records, and the outputs being declared
                drift.append(f"the checkout changed: {name}")

    def compare(what: str, path: str, sha: str) -> None:
        q = reg.root / path
        try:
            if not os.path.lexists(q):
                drift.append(f"{what} {path} is missing")
            elif digest(q)[0] != sha:
                drift.append(f"{what} {path} changed")
        except OSError as e:
            blind.append(f"{what} {path} cannot be read ({e.strerror})")
    crit = manifest.get("criteria")
    if crit:
        compare("the criteria", crit["path"], crit["sha256"])
        if "amendment" in crit:
            compare("the amendment record", crit["amendment"]["path"], crit["amendment"]["sha256"])
    for c in manifest.get("config", []):
        compare("configuration", c["path"], c["sha256"])
    for item in manifest["inputs"]:
        if "path" in item:
            compare(f"{item['role']} evidence", item["path"], item["sha256"])
            continue
        s = sources.get(item["source"])
        if s is None or s["sha256"] != item["sha256"]:
            drift.append(f"{item['role']} source {item['source']} is no longer the registered one")
        elif s["preserved"] is None:
            blind.append(f"{item['role']} source {item['source']} is kept by digest only: its bytes cannot be compared")
        else:
            compare(f"{item['role']} source {item['source']}", s["preserved"], s["sha256"])
    return drift, blind


def run_finish(reg: Register, rid: str, status: str, verdict: str | None = None, summary: str | None = None,
               outputs=(), cost=None, retention: str | None = None) -> Path:
    data = reg.load()
    ref = by_id(data["runs"]).get(rid)
    if ref is None:
        raise SystemExit(f"error: no run {rid} in the register")
    path = reg.root / ref["path"]
    with locked(path):
        manifest = records().strict_json(path.read_text(encoding="utf-8"))
        if manifest.get("status") in ("completed", "failed", "aborted"):
            raise SystemExit(f"error: run {rid} is already {manifest['status']}; its manifest is kept as it is")
        if "start_sha256" in ref and start_digest(manifest) != ref["start_sha256"]:
            raise SystemExit(f"error: run {rid}'s manifest is not what start wrote")
        integrity = None
        if manifest["purpose"] == "qualification":                 # before anything is written: what start declared, still so?
            drift, blind = completion_problems(reg, data, manifest, outputs)
            integrity = {"status": "drifted" if drift else "unverifiable" if blind else "intact", "checked": now(),
                         "problems": drift + blind}
            manifest["integrity"] = integrity
        manifest["status"] = status
        manifest.setdefault("started", manifest["created"])
        manifest["ended"] = now()
        if manifest["ended"] <= manifest["started"]:
            manifest["ended"] = (datetime.datetime.strptime(manifest["started"], "%Y-%m-%dT%H:%M:%SZ") +
                                 datetime.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for o in outputs:
            p = Path(o)
            if not p.exists():
                raise SystemExit(f"error: output {o} does not exist")
            d, tree = digest(p)
            manifest["outputs"].append({"path": reg.rel(p), "sha256": d, **({"tree": True} if tree else {}),
                                        **({"retention": retention} if retention else {})})
        manifest["cost"] = {**manifest.get("cost", {}), **(cost or {})}
        if verdict:
            manifest["result"] = {"verdict": verdict, "summary": summary, "evidence": [o["path"] for o in manifest["outputs"]]}
            if integrity and integrity["status"] != "intact":      # the execution happened; the qualification did not
                manifest["result"].update(verdict="inconclusive", reported=verdict)
        refuse_private(manifest, "this run")
        problems = records().Checker(records().load_formats()).check_json(manifest, path.name)
        if problems:
            raise SystemExit("error: " + "; ".join(problems))
        text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        publish(path, text)
        with locked(reg.path):
            data = reg.load()
            by_id(data["runs"])[rid]["finish_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            reg.save(data)
    return path


# --- check and cite -----------------------------------------------------------------------------------------------

def load_runs(reg: Register, data: dict, problems: list[str]) -> dict:
    runs, checker = {}, records().Checker(records().load_formats())
    for ref in data["runs"]:
        path = reg.root / ref["path"]
        try:
            manifest = records().strict_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            problems.append(f"run {ref['id']}: manifest {ref['path']} unreadable ({e.__class__.__name__})")
            continue
        found = checker.check_json(manifest, ref["path"])
        if found:
            problems.extend(found)
            continue
        if manifest["id"] != ref["id"]:
            problems.append(f"run {ref['id']}: its manifest says it is {manifest['id']}")
            continue
        if "start_sha256" in ref and start_digest(manifest) != ref["start_sha256"]:
            problems.append(f"run {ref['id']}: its manifest changed after it was started")
        if "finish_sha256" in ref and sha256_file(path) != ref["finish_sha256"]:
            problems.append(f"run {ref['id']}: its manifest changed after it was finished")
        elif "finish_sha256" not in ref and "start_sha256" in ref and manifest["status"] in ("completed", "failed", "aborted"):
            problems.append(f"run {ref['id']}: its manifest is settled, but not by this tool's finish")
        runs[ref["id"]] = manifest
    return runs


def lineage(data: dict, runs: dict, fid: str, exclude_run: str) -> set[str]:
    """Digests of everything a finding was derived from: sources, and the inputs, configuration and outputs of runs."""
    sources, findings = by_id(data["sources"]), by_id(data["findings"])
    seen, out, todo = set(), set(), [fid]
    while todo:
        node = todo.pop()
        if node in seen or node == exclude_run:
            continue
        seen.add(node)
        if node in sources:
            out.add(sources[node]["sha256"])
        elif node in findings:
            todo.extend(findings[node]["basis"])
        elif node in runs:
            run = runs[node]
            out.update(i["sha256"] for i in run["inputs"])
            out.update(c["sha256"] for c in run.get("config", []))
            out.update(o["sha256"] for o in run["outputs"])
            todo.extend(i["source"] for i in run["inputs"] if "source" in i)
    return out


def check(reg: Register) -> tuple[list[str], list[str], dict]:
    """(problems, notes, summary). Reads only."""
    data = reg.load()
    problems, notes = [], []
    sources, findings = by_id(data["sources"]), by_id(data["findings"])
    retired = {(r["run"], r["path"]): r for r in data.get("retired", [])}
    if private_paths(data):
        problems.append("the register holds a home-directory path, and it is meant to be committed")
    for s in data["sources"]:
        if s["preserved"] is None:
            notes.append(f"{s['id']} is not preserved: identified by digest only")
            continue
        p = reg.root / s["preserved"]
        if not p.is_file():
            problems.append(f"{s['id']}: preserved copy {s['preserved']} is missing")
        elif sha256_file(p) != s["sha256"]:
            problems.append(f"{s['id']}: preserved copy {s['preserved']} has changed")
    runs = load_runs(reg, data, problems)
    for f in data["findings"]:
        problems.extend(finding_problems(data, f, runs))
    for a, b, resolved in contradictions(data):
        if resolved:
            continue
        if findings[a]["status"] == "accepted" and findings[b]["status"] == "accepted":
            problems.append(f"{a} and {b} contradict and are both accepted: record a resolution or reopen one")
        else:
            notes.append(f"unresolved contradiction: {a} and {b}")
    for rid, run in runs.items():
        for i in run["inputs"]:
            if "source" in i:
                s = sources.get(i["source"])
                if s is None:
                    problems.append(f"run {rid}: input source {i['source']} is not in the register")
                elif s["sha256"] != i["sha256"]:
                    problems.append(f"run {rid}: input {i['source']} has digest {i['sha256'][:12]}, the source {s['sha256'][:12]}")
        if run["status"] in ("planned", "running"):
            notes.append(f"run {rid} is {run['status']}: not finished")
        if private_paths(run):
            problems.append(f"run {rid}: its manifest holds a home-directory path, and it is meant to be committed")
        for o in run["outputs"]:
            p, gone = reg.root / o["path"], retired.get((rid, o["path"]))
            if run["status"] not in SETTLED:
                continue
            if gone and not p.exists():
                notes.append(f"run {rid}: output {o['path']} is retired ({gone['basis']}), not locally present")
            elif gone:
                notes.append(f"run {rid}: output {o['path']} is recorded as retired but still present")
            if p.exists() and digest(p)[0] != o["sha256"] and kept_class(run, o) in ("original", "qualification", "reference"):
                problems.append(f"run {rid}: evidence output {o['path']} has changed")
            elif not p.exists() and not gone and kept_class(run, o) in ("original", "qualification"):
                problems.append(f"run {rid}: evidence output {o['path']} is missing")
            elif not p.exists() and not gone and kept_class(run, o) == "reference":
                notes.append(f"run {rid}: reference output {o['path']} is not present and was not retired: its availability "
                             "is unknown")
        if run["purpose"] == "qualification":
            if run["source"]["dirty"] is not False or not run["source"]["verified"]:
                problems.append(f"run {rid}: a qualification run from a dirty or unverified source")
            crit = run["criteria"]
            kept_ = run.get("integrity", {})
            if run["status"] in ("completed", "failed", "aborted") and kept_.get("status") != "intact":
                (problems if (run.get("result") or {}).get("verdict") == "pass" else notes).append(
                    f"run {rid}: not a valid qualification ({kept_.get('status', 'no completion check')}): " +
                    "; ".join(kept_.get("problems", []) or ["its identities at completion were not checked"]))
            if not crit["frozen_before_run"]:
                problems.append(f"run {rid}: qualification criteria were not frozen before the run")
            cp = reg.root / crit["path"]
            if cp.is_file() and sha256_file(cp) != crit["sha256"]:
                notes.append(f"run {rid}: criteria {crit['path']} changed after the run; its verdict stands, and a change "
                             "needs an amendment record citing the owner's approval")
            if not run.get("qualifies") or not any(i["role"] == "held-out" for i in run["inputs"]):
                problems.append(f"run {rid}: a qualification run without a finding it qualifies and held-out evidence "
                                "establishes no independence")
            for q in run.get("qualifies", []):
                if q not in findings:
                    problems.append(f"run {rid}: qualifies {q}, which is not in the register")
                    continue
                used = lineage(data, runs, q, rid)
                for i in run["inputs"]:
                    if i["sha256"] in used:
                        what = i.get("source") or i.get("path")
                        problems.append(f"run {rid} is not independent of {q}: input {what} was used to derive it")
    for f in data["findings"]:
        tests = [r for r in (runs[x["id"]] for x in data["runs"] if x["id"] in runs) if r["purpose"] == "qualification" and
                 f["id"] in r.get("qualifies", []) and r["status"] in ("completed", "failed", "aborted")]
        if f["status"] == "accepted" and tests and (tests[-1].get("result") or {}).get("verdict") != "pass":
            problems.append(f"{f['id']}: accepted, but its latest qualification run {tests[-1]['id']} did not pass")
        for a, b in zip(tests, tests[1:]):
            if a["criteria"]["sha256"] != b["criteria"]["sha256"] and "amendment" not in b["criteria"]:
                problems.append(f"{f['id']}: run {b['id']} used other criteria than {a['id']} without an amendment record")
    count = lambda key, value: sum(1 for f in data["findings"] if f[key] == value)  # noqa: E731
    summary = {"sources": len(data["sources"]),
               "preserved": sum(1 for s in data["sources"] if s["preserved"]),
               "findings": {c: count("class", c) for c in CLASSES},
               "status": {s: count("status", s) for s in ("open", "accepted", "rejected", "superseded")},
               "runs": len(data["runs"]), "retired_outputs": len(retired),
               "unresolved_contradictions": sum(1 for *_, r in contradictions(data) if not r)}
    return problems, notes, summary


def kept_class(run: dict, output: dict) -> str:
    return output.get("retention") or DEFAULT_RETENTION[run["outputs_class"]]


def retire(reg: Register, rid: str, path: str, basis: str, evidence: str, authorization: str) -> None:
    """Records that an output is no longer kept, and why that is safe. Deletes nothing: deletion is
    workspace-housekeeping's, under its own authorization. Manifests are never retired."""
    with locked(reg.path):
        data = reg.load()
        problems: list[str] = []
        runs = load_runs(reg, data, problems)
        if problems:
            raise SystemExit("refused: the records are not intact, so dependencies cannot be established: " + "; ".join(problems))
        run = runs.get(rid)
        output = next((o for o in run["outputs"] if o["path"] == path), None) if run else None
        if output is None:
            raise SystemExit(f"error: run {rid} records no output {path}")
        kind = kept_class(run, output)
        if basis not in RETIRE_BASES[kind]:
            raise SystemExit(f"refused: {kind} evidence is not retired on the basis {basis!r} "
                             f"(allowed: {', '.join(RETIRE_BASES[kind]) or 'none'})")
        if not evidence.strip() or not authorization.strip():
            raise SystemExit("refused: a retirement states its evidence and its authorization")
        if basis == "demonstrated":
            again = runs.get(evidence)
            if again is None or evidence == rid or again["status"] != "completed" or \
                    not any(o["sha256"] == output["sha256"] for o in again["outputs"]):
                raise SystemExit("refused: a demonstrated regeneration is another completed run with the same output digest; "
                                 "a program that could regenerate it demonstrates nothing")
        waiting = [k for k, r in runs.items() if r["status"] in ("planned", "running") and
                   any(i["sha256"] == output["sha256"] for i in r["inputs"])]
        relied = [f["id"] for f in data["findings"] if f["status"] == "accepted" and
                  output["sha256"] in lineage(data, runs, f["id"], "")]
        if waiting:
            raise SystemExit(f"refused: unfinished runs use it: {', '.join(waiting)}")
        if relied and basis in ("accepted-loss", "disposable"):
            raise SystemExit(f"refused: accepted findings rest on it ({', '.join(relied)}): demonstrate its regeneration or "
                             "verify a backup")
        data.setdefault("retired", []).append({"run": rid, "path": path, "sha256": output["sha256"], "retention": kind,
                                               "retired": now(), "authorization": authorization, "basis": basis,
                                               "evidence": evidence})
        reg.save(data)


def cite(reg: Register, ident: str) -> tuple[bool, list[str]]:
    """What a citation of ID rests on now. Verification does not transfer: the finding itself reads as REPORTED
    until re-verified; identities are re-checked by digest."""
    data = reg.load()
    problems: list[str] = []
    runs = load_runs(reg, data, problems)
    sources, findings = by_id(data["sources"]), by_id(data["findings"])
    lines, ok = [], not problems
    lines += [f"note: {p}" for p in problems]

    def source_line(s: dict, indent: str) -> bool:
        s = dict(s, revision=s["revision"] or "not stated")
        if s["preserved"] is None:
            lines.append(f"{indent}{s['id']} {s['type']} \"{s['title']}\" ({s['origin']}; revision {s['revision']}): "
                         f"not preserved, identity UNKNOWN beyond its recorded digest {s['sha256'][:12]}")
            return True
        p = reg.root / s["preserved"]
        intact = p.is_file() and sha256_file(p) == s["sha256"]
        lines.append(f"{indent}{s['id']} {s['type']} \"{s['title']}\" ({s['origin']}; revision {s['revision']}): "
                     + (f"identity VERIFIED (sha256 {s['sha256'][:12]})" if intact else "preserved copy MISSING OR CHANGED"))
        return intact

    if ident in sources:
        return source_line(sources[ident], ""), lines
    if ident in runs:
        r = runs[ident]
        lines.append(f"{ident}: {r['purpose']} run, {r['status']}, verdict "
                     f"{(r.get('result') or {}).get('verdict', 'none')}; question: {r['question']}")
        return ok and r["status"] in SETTLED, lines
    f = findings.get(ident)
    if f is None:
        return False, [f"no source, finding or run {ident} in {reg.path}"]
    lines.append(f"{ident} [{f['class']}, {f['status']}] {f['statement']}")
    lines.append(f"  recorded {f['recorded']} by {f['by']} as {f['label']}; reused here: REPORTED until re-verified")
    if f["status"] != "accepted":
        ok = False
        lines.append(f"  not accepted ({f['status']}" + (f": {f['reason']}" if f.get("reason") else "") + ")")
    for lim in f.get("limitations", []):
        lines.append(f"  limitation: {lim}")
    for a, b, resolved in contradictions(data):
        if ident in (a, b):
            other = b if a == ident else a
            lines.append(f"  contradicts {other} [{findings[other]['status']}]: " + ("resolved" if resolved else "UNRESOLVED"))
            ok = ok and resolved
    seen = set()

    def walk(node: str, indent: str) -> None:
        nonlocal ok
        if node in seen:
            return
        seen.add(node)
        if node in sources:
            ok = source_line(sources[node], indent) and ok
        elif node in runs:
            r = runs[node]
            lines.append(f"{indent}{node} {r['purpose']} run, {r['status']}, verdict "
                         f"{(r.get('result') or {}).get('verdict', 'none')}" +
                         (f"; completion check: {r['integrity']['status']}" if "integrity" in r else ""))
            if r["status"] not in SETTLED:
                ok = False
            for gone in data.get("retired", []):
                if gone["run"] == node or any(i["sha256"] == gone["sha256"] for i in r["inputs"]):
                    lines.append(f"{indent}  output {gone['path']} retired ({gone['basis']}): not claimed to be present")
            for i in r["inputs"]:
                if "source" in i:
                    walk(i["source"], indent + "  ")
        elif node in findings:
            d = findings[node]
            lines.append(f"{indent}{node} [{d['class']}, {d['status']}] {d['statement']}")
            if d["status"] != "accepted" or d["class"] == "hypothetical":
                ok = False
            for b in d["basis"]:
                walk(b, indent + "  ")
        else:
            lines.append(f"{indent}{node}: NOT IN THE REGISTER")
            ok = False

    lines.append("  basis:")
    for b in f["basis"]:
        walk(b, "    ")
    if not f["basis"]:
        lines.append("    (none)")
    ok = ok and not finding_problems(data, f, runs)
    return ok, lines


# --- command line -------------------------------------------------------------------------------------------------

def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("provenance self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="provenance.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--register", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    src = sub.add_parser("source").add_subparsers(dest="sub", required=True).add_parser("add")
    src.add_argument("file")
    src.add_argument("--type", required=True, choices=records().load_formats()["objects"]["source"]["required"]["type"][5:].split(","))
    src.add_argument("--title", required=True)
    src.add_argument("--origin", required=True)
    src.add_argument("--revision")
    src.add_argument("--notes")
    src.add_argument("--no-copy", action="store_true", help="identify by digest only (licence or size forbids a copy)")
    fnd = sub.add_parser("finding").add_subparsers(dest="sub", required=True)
    fa = fnd.add_parser("add")
    fa.add_argument("--statement", required=True)
    fa.add_argument("--class", dest="class_", required=True, choices=CLASSES)
    fa.add_argument("--basis", action="append", default=[])
    fa.add_argument("--status", default="open", choices=["open", "accepted"])
    fa.add_argument("--label", default="UNKNOWN", choices=records().load_formats()["labels"])
    fa.add_argument("--limitation", action="append", default=[])
    fa.add_argument("--contradicts", action="append", default=[])
    fa.add_argument("--by", default="agent", help="an agent or model name; never a local account name")
    fu = fnd.add_parser("update")
    fu.add_argument("id")
    fu.add_argument("--status", choices=["open", "accepted", "rejected", "superseded"])
    fu.add_argument("--reason")
    fu.add_argument("--superseded-by")
    fu.add_argument("--resolution")
    fu.add_argument("--label", choices=records().load_formats()["labels"])
    fu.add_argument("--limitation", action="append", default=[])
    fu.add_argument("--contradicts", action="append", default=[])
    run = sub.add_parser("run").add_subparsers(dest="sub", required=True)
    rs = run.add_parser("start")
    rs.add_argument("--purpose", required=True, choices=["exploratory", "confirmatory", "qualification"])
    rs.add_argument("--question", required=True)
    rs.add_argument("--input", action="append", default=[])
    rs.add_argument("--held-out", action="append", default=[])
    rs.add_argument("--config", action="append", default=[])
    rs.add_argument("--criteria")
    rs.add_argument("--amendment", help="the committed record of the owner's approval, when criteria changed")
    rs.add_argument("--class", dest="outputs_class", default="evidence",
                    choices=["evidence", "expensive-reproducible", "disposable-cache"])
    rs.add_argument("--qualifies", action="append", default=[])
    rs.add_argument("--tool", action="append", default=[], help='"name version", e.g. "ngspice-47"')
    rs.add_argument("--estimate", action="append", default=[], help="DIM=LOW:HIGH")
    rs.add_argument("--basis", help="what the estimate rests on (a pilot, a scaling assumption)")
    rs.add_argument("--stop")
    rs.add_argument("--slug", default="run")
    rf = run.add_parser("finish")
    rf.add_argument("id")
    rf.add_argument("--status", required=True, choices=["completed", "failed", "aborted"])
    rf.add_argument("--verdict", choices=["pass", "fail", "inconclusive"])
    rf.add_argument("--summary")
    rf.add_argument("--output", action="append", default=[])
    rf.add_argument("--retention", choices=RETENTION, help="how these outputs are kept (default: from the run's class)")
    rf.add_argument("--cost", action="append", default=[], help="DIM=VALUE, or DIM=unknown")
    rt = sub.add_parser("retire")
    rt.add_argument("run")
    rt.add_argument("path")
    rt.add_argument("--basis", required=True, choices=["demonstrated", "backup", "accepted-loss", "disposable"])
    rt.add_argument("--evidence", required=True)
    rt.add_argument("--authorization", required=True)
    sub.add_parser("check")
    ci = sub.add_parser("cite")
    ci.add_argument("id")
    a = ap.parse_args(argv)
    reg = Register(Path(a.register) if a.register else repo_root(Path.cwd()) / "research" / "provenance.json")
    if a.cmd == "run" and a.sub == "start" and not command:
        ap.error("give the run's command after --")
    try:
        if a.cmd == "source":
            sid, added = source_add(reg, Path(a.file), a.type, a.title, a.origin, a.revision, not a.no_copy, a.notes)
            print(f"{'added' if added else 'already registered'}: {sid}")
        elif a.cmd == "finding" and a.sub == "add":
            print("added:", finding_add(reg, a.statement, a.class_, a.basis, a.status, a.label, a.limitation,
                                        a.contradicts, a.by))
        elif a.cmd == "finding":
            finding_update(reg, a.id, a.status, a.reason, a.superseded_by, a.resolution, a.limitation, a.contradicts,
                           a.label)
            print("updated:", a.id)
        elif a.cmd == "run" and a.sub == "start":
            rid, path = run_start(reg, a.purpose, a.question, command, a.input, a.held_out, a.config, a.criteria,
                                  a.outputs_class, a.qualifies, a.tool, parse_dims(a.estimate, True), a.basis, a.stop,
                                  a.slug, a.amendment)
            print(f"planned: {rid} ({reg.rel(path)})")
        elif a.cmd == "run":
            print("finished:", reg.rel(run_finish(reg, a.id, a.status, a.verdict, a.summary, a.output,
                                                  parse_dims(a.cost, False), a.retention)))
        elif a.cmd == "retire":
            retire(reg, a.run, a.path, a.basis, a.evidence, a.authorization)
            print(f"recorded: {a.path} of {a.run} is retired; nothing was deleted")
        elif a.cmd == "check":
            problems, notes, summary = check(reg)
            for n in notes:
                print("note:", n)
            for p in problems:
                print("problem:", p)
            print("summary:", json.dumps(summary))
            print("verdict:", "valid" if not problems else f"{len(problems)} problems")
            return 1 if problems else 0
        elif a.cmd == "cite":
            ok, lines = cite(reg, a.id)
            print("\n".join(lines))
            print("citable:", "yes" if ok else "no, as it stands")
            return 0 if ok else 1
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 2 if e.code.startswith("error: the register is invalid") else 1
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

    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def sh(root: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, env=env)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "eq"
        root.mkdir()
        sh(root, "init", "-q")
        sh(root, "commit", "-q", "--allow-empty", "-m", "init")
        (root / "notes").mkdir()
        schem_a = root / "notes" / "schematic-1977.txt"
        schem_a.write_text("C12 0.047u (band 1 kHz)\n")
        schem_b = root / "notes" / "schematic-reissue.txt"
        schem_b.write_text("C12 0.033u (band 1 kHz)\n")
        capture = root / "notes" / "board-capture.csv"
        capture.write_text("f,dB\n1000,11.8\n")
        reg = Register(root / "research" / "provenance.json")

        # Sources: preserved read-only by digest; idempotent; a digest-only source.
        s1, added = source_add(reg, schem_a, "schematic", "Schematic, 1977", "owner archive scan", "1977")
        expect("first source", (s1, added) == ("S1", True), (s1, added))
        expect("same bytes again", source_add(reg, schem_a, "schematic", "dup", "dup", None) == ("S1", False))
        s2, _ = source_add(reg, schem_b, "schematic", "Schematic, reissue", "https://example.com/r.pdf", None, copy=False,
                           notes="licence forbids a copy")
        s3, _ = source_add(reg, capture, "measurement", "Board capture", "owner bench", "2026-11-28")
        data = reg.load()
        kept = root / by_id(data["sources"])["S1"]["preserved"]
        expect("preserved copy", kept.is_file() and sha256_file(kept) == sha256_file(schem_a))
        expect("preserved copy is read-only", not os.access(kept, os.W_OK) or os.geteuid() == 0)
        expect("digest-only source", by_id(data["sources"])["S2"]["preserved"] is None)
        refused("a directory is not a source", lambda: source_add(reg, root / "notes", "other", "t", "o", None),
                "not a regular file")

        # Findings: class rules.
        refused("documented without a source", lambda: finding_add(reg, "x", "documented", []), "needs a source")
        refused("measured from a schematic", lambda: finding_add(reg, "x", "measured", ["S1"]), "needs a run or a measurement")
        refused("inferred without premises", lambda: finding_add(reg, "x", "inferred", []), "lists its premises")
        refused("accepted hypothesis", lambda: finding_add(reg, "x", "hypothetical", [], "accepted"), "cannot be accepted")
        refused("unknown basis", lambda: finding_add(reg, "x", "documented", ["S9"]), "not in the register")
        f1 = finding_add(reg, "C12 is 0.047 uF", "documented", ["S1"], label="OBSERVED")
        f2 = finding_add(reg, "C12 is 0.033 uF", "documented", ["S2"], label="OBSERVED", contradicts=["F1"])
        f3 = finding_add(reg, "The band peaks near 1 kHz", "measured", ["S3"], "accepted", "VERIFIED")
        f4 = finding_add(reg, "Each band is a single pole", "hypothetical", [])
        expect("finding ids", [f1, f2, f3, f4] == ["F1", "F2", "F3", "F4"], [f1, f2, f3, f4])
        refused("accepted on a hypothesis", lambda: finding_add(reg, "y", "inferred", ["F4"], "accepted"), "rests on F4")
        refused("rejected needs a reason", lambda: finding_update(reg, "F4", status="rejected"), "required when status")
        finding_update(reg, "F4", status="rejected", reason="the sweep shows a second-order response")
        problems, notes, summary = check(reg)
        expect("open contradiction is a note", any("unresolved contradiction: F1 and F2" in n for n in notes), notes)
        expect("valid so far", not problems, problems)
        expect("digest-only note", any("S2 is not preserved" in n for n in notes), notes)
        expect("summary counts", summary["findings"]["documented"] == 2 and summary["status"]["rejected"] == 1, summary)
        finding_update(reg, "F1", status="accepted")
        finding_update(reg, "F2", status="accepted")
        problems, _, _ = check(reg)
        expect("both sides accepted", any("contradict and are both accepted" in p for p in problems), problems)
        ok, lines = cite(reg, "F1")
        expect("contradicted finding not citable", not ok and any("UNRESOLVED" in l for l in lines), lines)
        finding_update(reg, "F2", status="superseded", reason="the reissue differs", superseded_by="F1",
                       resolution="the 1977 board measures as 0.047 uF (F3)")
        problems, notes, _ = check(reg)
        expect("resolved", not problems and not any("unresolved" in n for n in notes), (problems, notes))
        ok, lines = cite(reg, "F1")
        expect("cite reads REPORTED", ok and any("REPORTED until re-verified" in l for l in lines), lines)
        expect("cite verifies identity", any("identity VERIFIED" in l for l in lines), lines)

        # Tampering with a preserved copy is detected; cite then refuses.
        os.chmod(kept, 0o644)
        kept.write_text("C12 0.1u\n")
        problems, _, _ = check(reg)
        expect("changed copy", any("has changed" in p for p in problems), problems)
        expect("not citable after tampering", not cite(reg, "F1")[0])
        kept.write_text("C12 0.047u (band 1 kHz)\n")
        os.chmod(kept, 0o444)
        moved = kept.with_name("moved-away")
        kept.rename(moved)
        problems, _, _ = check(reg)
        expect("missing copy", any("is missing" in p for p in problems), problems)
        moved.rename(kept)

        # Runs: a qualification run refuses a dirty source and unfrozen criteria; writes nothing then.
        (root / "criteria").mkdir()
        crit = root / "criteria" / "band.md"
        crit.write_text("Pass: centre within 3 % of 1 kHz\n")
        before = sorted(p.name for p in reg.runs.glob("*")) if reg.runs.exists() else []
        refused("dirty qualification", lambda: run_start(reg, "qualification", "q", ["sim"], criteria=str(crit)),
                "uncommitted changes")
        expect("nothing written on refusal", (sorted(p.name for p in reg.runs.glob("*")) if reg.runs.exists() else []) == before)
        sh(root, "add", "-A")
        sh(root, "commit", "-q", "-m", "evidence")
        crit.write_text("Pass: centre within 10 % of 1 kHz\n")
        refused("criteria changed after commit", lambda: run_start(reg, "qualification", "q", ["sim"], criteria=str(crit)),
                "uncommitted changes")
        xid, xpath = run_start(reg, "exploratory", "Try the loosened criterion", ["sim"], criteria=str(crit), slug="loose")
        expect("modified criteria are recorded as not frozen", json.loads(xpath.read_text())["criteria"]["frozen_before_run"]
               is False)
        run_finish(reg, xid, "aborted")
        sh(root, "checkout", "-q", "--", "criteria/band.md")
        refused("qualification without criteria", lambda: run_start(reg, "qualification", "q", ["sim"]), "needs --criteria")
        (root / ".gitignore").write_text("local-criteria/\n")
        sh(root, "add", ".gitignore")
        sh(root, "commit", "-q", "-m", "ignore local criteria")
        (root / "local-criteria").mkdir()
        (root / "local-criteria" / "c.md").write_text("Pass: anything\n")
        refused("criteria never committed (clean tree)", lambda: run_start(reg, "qualification", "q", ["sim"],
                criteria=str(root / "local-criteria" / "c.md")), "not committed unchanged at HEAD")

        # An exploratory derivation run, then a qualification run that reuses its input: not independent.
        deck = root / "notes" / "band.cir"
        deck.write_text("* band deck\n")
        sh(root, "add", "-A")
        sh(root, "commit", "-q", "-m", "deck")
        rid, mpath = run_start(reg, "exploratory", "Fit the band", ["ngspice", "-b", "notes/band.cir"],
                               inputs=["S1", str(deck)], tools=["ngspice-47"], slug="Fit band!",
                               estimate={"wall_hours": {"low": 0.001, "high": 0.01}}, basis="pilot")
        expect("slug normalised", rid.endswith("-fit-band"), rid)
        refused("finish unknown run", lambda: run_finish(reg, "20260101T000000Z-nope", "completed"), "no run")
        out = root / "out.raw"
        out.write_bytes(b"\x00\x01")
        run_finish(reg, rid, "completed", "pass", "fit done", [str(out)], {"wall_hours": 0.002, "cpu_hours": None})
        refused("finish twice", lambda: run_finish(reg, rid, "failed"), "already completed")
        manifest = json.loads(mpath.read_text())
        expect("cost unknown kept null", manifest["cost"] == {"wall_hours": 0.002, "cpu_hours": None}, manifest["cost"])
        f5 = finding_add(reg, "The fitted model centres at 1.02 kHz", "measured", [rid], "accepted", "VERIFIED")
        sh(root, "add", "-A")
        sh(root, "commit", "-q", "-m", "records")
        qid, _ = run_start(reg, "qualification", "Does the model meet the criteria?", ["ngspice", "-b", "q.cir"],
                           held_out=[str(deck)], criteria=str(crit), qualifies=[f5])
        run_finish(reg, qid, "completed", "pass")
        problems, _, _ = check(reg)
        expect("not independent", any(f"not independent of {f5}" in p and "notes/band.cir" in p for p in problems), problems)
        manifest_q = reg.root / by_id(reg.load()["runs"])[qid]["path"]
        q = json.loads(manifest_q.read_text())

        def as_started(m: dict) -> None:
            """The same manifest, as if start had written it so: the register's start digest follows."""
            manifest_q.write_text(json.dumps(m))
            d = reg.load()
            by_id(d["runs"])[qid].update(start_sha256=start_digest(m), finish_sha256=sha256_file(manifest_q))
            reg.save(d)
        edited = dict(q, question="something easier")
        manifest_q.write_text(json.dumps(edited))
        problems, _, _ = check(reg)
        expect("a manifest edited after its start shows", any("changed after it was started" in p for p in problems), problems)
        q["inputs"] = [{"source": "S3", "sha256": by_id(reg.load()["sources"])["S3"]["sha256"], "role": "held-out"}]
        as_started(q)
        problems, _, _ = check(reg)
        expect("independent with fresh evidence", not problems, problems)
        q["inputs"][0]["sha256"] = "0" * 64
        as_started(q)
        problems, _, _ = check(reg)
        expect("input digest differs from its source", any("has digest 000000000000" in p for p in problems), problems)
        q["inputs"][0]["sha256"] = by_id(reg.load()["sources"])["S3"]["sha256"]
        q["source"]["dirty"] = True
        as_started(q)
        problems, _, _ = check(reg)
        expect("dirty qualification manifest", any("from a dirty or unverified source" in p for p in problems), problems)
        q["source"]["dirty"] = False
        q["criteria"]["frozen_before_run"] = False
        as_started(q)
        problems, _, _ = check(reg)
        expect("unfrozen criteria in a manifest", any("were not frozen before the run" in p for p in problems), problems)
        q["criteria"]["frozen_before_run"] = True
        as_started(q)
        out.write_bytes(b"\x09")
        problems, _, _ = check(reg)
        expect("changed evidence output", any("evidence output out.raw has changed" in p for p in problems), problems)
        out.write_bytes(b"\x00\x01")
        crit.write_text("Pass: centre within 1 %\n")
        problems, notes, _ = check(reg)
        expect("criteria changed later is a note", not problems and any("amendment record" in n for n in notes),
               (problems, notes))

        # An unfinished run supports nothing yet; a failed run keeps its manifest and supports the negative result.
        frid, _ = run_start(reg, "exploratory", "Try a cheaper solver", ["solver"], slug="cheap")
        refused("accepted on an unfinished run", lambda: finding_add(reg, "cheap solver works", "measured", [frid],
                "accepted"), "which is planned")
        run_finish(reg, frid, "failed", "fail", "diverged at 20 kHz")
        neg = finding_add(reg, "The cheaper solver diverges above 20 kHz", "measured", [frid], "accepted", "VERIFIED")
        expect("negative result recorded", neg == "F6" and check(reg)[0] == [], (neg, check(reg)[0]))
        arid, _ = run_start(reg, "exploratory", "Interrupted sweep", ["sweep"], slug="interrupted")
        run_finish(reg, arid, "aborted")
        refused("accepted on an aborted run", lambda: finding_add(reg, "z", "measured", [arid], "accepted"), "aborted")

        # Reuse from another project: REPORTED, read-only.
        before = reg.path.read_bytes()
        ok, lines = cite(Register(reg.path), "F3")
        expect("reuse is read-only", reg.path.read_bytes() == before)
        expect("cite unknown id", cite(reg, "F99")[0] is False)
        ok, lines = cite(reg, "F4")
        expect("a rejected finding is not citable", not ok and any("not accepted (rejected" in l for l in lines), lines)
        f8 = finding_add(reg, "The output buffer is unity gain", "inferred", ["F1"])
        ok, lines = cite(reg, f8)
        expect("an open finding is not citable", not ok and any("not accepted (open" in l for l in lines), lines)
        expect("cite a source", cite(reg, "S1")[0] is True)

        # Damaged registers and manifests are reported, never trusted.
        bad = Register(root / "bad" / "provenance.json")
        bad.path.parent.mkdir()
        bad.path.write_text('{"kind": "research", "version": 2}')
        refused("incompatible register", bad.load, "invalid")
        bad.path.write_text('{"kind": "research", "kind": "research"}')
        try:
            bad.load()
            failures.append("duplicate key accepted")
        except (SystemExit, ValueError):
            pass
        # Audit findings: each was reproduced against the earlier code.
        def commit(message: str) -> None:
            sh(root, "add", "-A")
            sh(root, "commit", "-q", "--allow-empty", "-m", message)
        crit.write_text("Pass: centre within 3 % of 1 kHz\n")
        commit("criteria restored")
        qual = lambda **kw: run_start(reg, "qualification", "q", ["sim"], **{"criteria": str(crit), **kw})  # noqa: E731
        refused("qualification without a finding", lambda: qual(held_out=["S3"]), "needs --qualifies")
        refused("qualification without held-out evidence", lambda: qual(qualifies=[f5]), "needs --held-out")
        own, _ = qual(qualifies=[f5], held_out=[str(out)], slug="own")
        run_finish(reg, own, "completed", "pass")
        problems, _, _ = check(reg)
        expect("the fit's own output is not held out", any(f"{own} is not independent of {f5}" in p for p in problems), problems)
        commit("own")
        bad_q, _ = qual(qualifies=[f3], held_out=[str(schem_b)], slug="fails")
        run_finish(reg, bad_q, "completed", "fail")
        problems, _, _ = check(reg)
        expect("accepted, but its qualification failed", any(f"{f3}: accepted, but its latest qualification" in p for p in problems), problems)
        crit.write_text("Pass: centre within 30 % of 1 kHz\n")
        commit("looser criteria")
        refused("criteria changed between attempts", lambda: qual(qualifies=[f3], held_out=[str(schem_b)]), "amendment record")
        note_ = root / "criteria" / "amendment-1.md"
        note_.write_text("# Amendment 1\n")
        refused("an uncommitted amendment", lambda: qual(qualifies=[f3], held_out=[str(schem_b)], amendment=str(note_)),
                "not committed unchanged")
        commit("amendment")
        again, _ = qual(qualifies=[f3], held_out=[str(schem_b)], amendment=str(note_), slug="amended")
        run_finish(reg, again, "completed", "pass")
        problems, _, _ = check(reg)
        expect("an amended attempt stands beside the failed one", not any("without an amendment" in p or f"{f3}: accepted" in p
               for p in problems) and by_id(reg.load()["runs"])[bad_q], problems)
        binary = root / "criteria" / "binary.md"
        binary.write_bytes(b"\xff\xfe criteria")
        commit("binary criteria")
        xid, xpath = run_start(reg, "exploratory", "bytes", ["sim"], criteria=str(binary), slug="bytes")
        expect("criteria are compared as bytes", json.loads(xpath.read_text())["criteria"]["frozen_before_run"] is True)
        run_finish(reg, xid, "aborted")
        trap = root / "notes" / "trap.txt"
        trap.write_text("real\n")
        place = reg.store / sha256_file(trap) / "trap.txt"
        place.parent.mkdir(parents=True)
        place.write_text("planted\n")
        refused("a planted store copy is not trusted", lambda: source_add(reg, trap, "other", "t", "o", None), "another file")
        place.unlink()
        home = "/Us" + "ers/someone/secret"
        refused("no home path in a committed run", lambda: run_start(reg, "exploratory", "q", ["sim", home + "/deck.cir"]), "home-directory")
        refused("nor in a finding", lambda: finding_add(reg, f"read from {home}", "documented", ["S1"]), "home-directory")
        raw = json.loads(reg.path.read_text())
        raw["findings"][0]["statement"] += " " + home
        before = reg.path.read_text()
        reg.path.write_text(json.dumps(raw))
        expect("an existing home path is a problem", any("home-directory path" in p for p in check(reg)[0]))
        reg.path.write_text(before)
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--register", str(reg.path), "finding", "add", "--class", "documented", "--basis", "S1", "--statement", "z"])
        expect("the author is never the account name", reg.load()["findings"][-1]["by"] == "agent")

        # Completion: what a qualification declared must still be so when it ends.
        (root / "cfg.txt").write_text("config")
        commit("config")
        fresh = root / "notes" / "fresh.csv"

        def started():
            fresh.write_text("fresh evidence")
            commit("before")
            return qual(qualifies=[f3], held_out=[str(fresh)], configs=[str(root / "cfg.txt")], amendment=str(note_), slug="drift")

        def ended(label: str, want: str, rid_: str, outputs=()) -> dict:
            run_finish(reg, rid_, "completed", "pass", "it ran", list(outputs))
            m = json.loads((reg.runs / f"{rid_}.json").read_text())
            expect(f"completion: {label}", m["integrity"]["status"] == want and (m["result"]["verdict"], m["result"].get("reported")) ==
                   (("pass", None) if want == "intact" else ("inconclusive", "pass")) and m["status"] == "completed", m.get("integrity"))
            return m
        made = root / "q.out"
        rid_, _ = started()
        commit("the run's own records")
        ended("only records were committed", "intact", rid_)
        rid_, rpath = started()
        begun = json.loads(rpath.read_text())
        made.write_text("output")
        m = ended("nothing changed, outputs declared", "intact", rid_, [made])
        expect("a valid qualification stands", not any(rid_ in p for p in check(reg)[0]), check(reg)[0])
        made.unlink()
        (root / "q.out").write_text("output")
        commit("output")
        for label, reason, act, undo in (
                ("held-out evidence changed", "held-out evidence notes/fresh.csv changed", lambda: fresh.write_text("other"), lambda: fresh.write_text("fresh evidence")),
                ("held-out evidence missing", "held-out evidence notes/fresh.csv is missing", lambda: fresh.unlink(), lambda: fresh.write_text("fresh evidence")),
                ("criteria changed", "the criteria criteria/band.md changed", lambda: crit.write_text("anything passes\n"), lambda: sh(root, "checkout", "-q", "--", "criteria/band.md")),
                ("the amendment record changed", "the amendment record criteria/amendment-1.md changed", lambda: note_.write_text("other"), lambda: sh(root, "checkout", "-q", "--", "criteria/amendment-1.md")),
                ("configuration changed", "configuration cfg.txt changed", lambda: (root / "cfg.txt").write_text("other"), lambda: sh(root, "checkout", "-q", "--", "cfg.txt")),
                ("an undeclared file appeared", "the checkout changed: new.py", lambda: (root / "new.py").write_text("x"), lambda: (root / "new.py").unlink()),
                ("the source revision moved", "the source revision moved", lambda: ((root / "src.py").write_text(now()), commit("moved")), lambda: None)):
            rid_, rpath = started()
            begun = json.loads(rpath.read_text())
            act()
            made_ = root / "drift.out"
            made_.write_text("kept")
            m = ended(label, "drifted", rid_, [made_])
            expect(f"{label}: named", any(p.startswith(reason) for p in m["integrity"]["problems"]), m["integrity"])
            expect(f"{label}: nothing declared was changed, and outputs are kept", all(m[k] == begun[k] for k in STARTED if k in begun) and
                   m["outputs"][0]["path"] == "drift.out" and (root / "drift.out").exists())
            problems, notes, _ = check(reg)
            expect(f"{label}: reported, and no qualification", any(f"run {rid_}: not a valid qualification (drifted)" in n for n in notes) and
                   any(f"{f3}: accepted, but its latest qualification run {rid_}" in p for p in problems), (problems, notes))
            refused(f"{label}: no finding is accepted on it", lambda: finding_add(reg, "q", "measured", [rid_], "accepted"),
                    "not those it declared")
            undo()
            commit("undone")
        hidden = root / "local-criteria" / "held.csv"                  # ignored: git sees no change, the digest does
        hidden.write_text("fresh")
        rid_, _ = qual(qualifies=[f3], held_out=[str(hidden)], amendment=str(note_), slug="hidden")
        hidden.write_text("other")
        m = ended("ignored evidence changed", "drifted", rid_)
        expect("ignored evidence: the only problem", m["integrity"]["problems"] == ["held-out evidence local-criteria/held.csv changed"], m["integrity"])
        commit("hidden")
        rid_, _ = qual(qualifies=[f3], held_out=["S2"], amendment=str(note_), slug="blind")
        ended("a digest-only source cannot be compared", "unverifiable", rid_)
        rid_, rpath = started()
        ended("again intact", "intact", rid_)
        m = json.loads(rpath.read_text())
        before = rpath.read_text()
        rpath.write_text(json.dumps(dict(m, result=dict(m["result"], summary="better"))))
        expect("a manifest edited after its finish shows", any("changed after it was finished" in p for p in check(reg)[0]))
        rpath.write_text(before)
        rid_, rpath = started()
        m = json.loads(rpath.read_text())
        rpath.write_text(json.dumps(dict(m, status="completed", result={"verdict": "pass", "summary": None, "evidence": []},
                                         started=m["created"], ended="2099-01-01T00:00:00Z")))
        expect("a qualification settled by hand is not one", any("not by this tool's finish" in p for p in check(reg)[0]) and
               any(f"run {rid_}: not a valid qualification (no completion check)" in p for p in check(reg)[0]), check(reg)[0])
        rpath.write_text(json.dumps(m))
        run_finish(reg, rid_, "aborted")
        commit("settled")

        # Retention and retirement: a record of what is gone and why that is safe; never a claim that bytes are present.
        (root / "cache.bin").write_bytes(b"cache")
        (root / "diag.bin").write_bytes(b"diag")
        ref, _ = run_start(reg, "exploratory", "reference data", ["gen"], outputs_class="expensive-reproducible", slug="ref")
        run_finish(reg, ref, "completed", "pass", None, [str(root / "cache.bin")])
        dia, _ = run_start(reg, "exploratory", "diagnostics", ["gen"], slug="dia")
        run_finish(reg, dia, "failed", "fail", None, [str(root / "diag.bin")], retention="diagnostic")
        go = lambda *a, **kw: retire(reg, *a, **{"evidence": "e", "authorization": "owner, this session", **kw})  # noqa: E731
        refused("qualification evidence is kept", lambda: go(rid, "out.raw", "accepted-loss"), "not retired on the basis")
        refused("a generator demonstrates nothing", lambda: go(ref, "cache.bin", "demonstrated", evidence=ref), "another completed run")
        refused("nor does a run with other bytes", lambda: go(ref, "cache.bin", "demonstrated", evidence=rid), "another completed run")
        refused("an authorization is stated", lambda: go(dia, "diag.bin", "disposable", authorization=" "), "its authorization")
        refused("no such output", lambda: go(dia, "other.bin", "disposable"), "records no output")
        user, _ = run_start(reg, "exploratory", "uses the cache", ["use"], inputs=[str(root / "cache.bin")], slug="user")
        refused("an unfinished run still needs it", lambda: go(ref, "cache.bin", "accepted-loss"), "unfinished runs")
        run_finish(reg, user, "completed", "pass")
        rest_on = finding_add(reg, "from the cache", "measured", [user], "accepted")
        refused("an accepted finding rests on it", lambda: go(ref, "cache.bin", "accepted-loss"), rest_on)
        redo, _ = run_start(reg, "confirmatory", "regenerate", ["gen"], outputs_class="disposable-cache", slug="redo")
        run_finish(reg, redo, "completed", "pass", None, [str(root / "cache.bin")])
        (root / "cache.bin").unlink()
        _, notes, _ = check(reg)
        expect("a missing reference output is unknown, not fine", any(f"{ref}: reference output cache.bin" in n for n in notes), notes)
        go(ref, "cache.bin", "demonstrated", evidence=redo)
        go(dia, "diag.bin", "disposable")
        _, notes, summary = check(reg)
        expect("retired is reported as not present", any(f"{ref}: output cache.bin is retired (demonstrated), not locally present" in n
               for n in notes) and any("still present" in n for n in notes) and summary["retired_outputs"] == 2, notes)
        expect("retiring deletes nothing", (root / "diag.bin").exists() and (reg.root / by_id(reg.load()["runs"])[dia]["path"]).exists())
        expect("cite does not claim it is present", any("cache.bin retired (demonstrated): not claimed to be present" in x
               for x in cite(reg, rest_on)[1]), cite(reg, rest_on)[1])
        (root / "lost.bin").write_bytes(b"kept")
        ev, _ = run_start(reg, "exploratory", "evidence", ["gen"], slug="ev")
        run_finish(reg, ev, "failed", "fail", None, [str(root / "lost.bin")])
        (root / "lost.bin").unlink()
        expect("a failed run's evidence is checked too", any(f"{ev}: evidence output lost.bin is missing" in p for p in check(reg)[0]))
        (root / "lost.bin").write_bytes(b"kept")
        manifest_q.write_text("{")
        problems, _, _ = check(reg)
        expect("unreadable manifest", any("unreadable" in p for p in problems), problems)
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            expect("command line check exit", main(["--register", str(reg.path), "check"]) == 1)
        expect("command line check output", re.search(r"verdict: [1-9][0-9]* problems", shown.getvalue()), shown.getvalue()[-200:])
        expect("command line refuses dims", parse_dims(["cpu_hours=1:2"], True) == {"cpu_hours": {"low": 1.0, "high": 2.0}})
        refused("unknown dimension", lambda: parse_dims(["gpu=1"], False), "unknown dimension")
        refused("inverted range", lambda: parse_dims(["cpu_hours=2:1"], True), "bad value")
    return failures


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main())
