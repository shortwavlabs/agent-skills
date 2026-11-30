#!/usr/bin/env python3
"""Release governance: exact candidates, gates, waivers, decisions and publication approval, checked by digest.

    release.py manifest --out FILE --class C --product P --version V --subject NAME=PATH... --build-command TEXT
                        --configuration TEXT --builder TEXT --tool TEXT... [--gates FILE] [--commit SHA --record URL]
                        --repository NAME [--product-version V]     the version customers see, when V is a candidate label
                        [--dependency NAME=PATH]... [--reproduction STATUS] [--compared TEXT] [--evidence PATH|URL]...
    release.py verify MANIFEST                          are the subjects' bytes still the ones described?
    release.py open RELEASE --candidate MANIFEST        a new record: ops/releases/<version>/release.json
    release.py result RELEASE --gate ID --result pass|fail|not-run --label L --summary TEXT --by AGENT
                        [--evidence PATH|URL]... [--fact KEY=TEXT]... [--reason TEXT]
    release.py issue RELEASE --id ID --type defect|limitation --severity blocker|major|minor --status open|resolved
                        --summary TEXT --by AGENT [--evidence PATH|URL]... [--tracker ID]
    release.py check RELEASE                            is this candidate qualified now? prints the decision code
    release.py waive RELEASE --target gate:ID|issue:ID --reason TEXT --expires T --owner-quote TEXT --by OWNER
    release.py decide RELEASE --decision release|do-not-release --by OWNER [--owner-quote TEXT] [--reason TEXT]
    release.py review PLAN                              everything the owner approves, and its approval code; changes nothing
    release.py authorize PLAN --destination ID --observed TEXT --owner-quote TEXT --by OWNER
    release.py outcome RELEASE --destination ID --result published|partial|failed|unknown|withdrawn --observed TEXT --by AGENT
    release.py reconcile RELEASE --destination ID --found published|not-published|withdrawn|partial|unverified|unknown
                        --observed TEXT --by AGENT [--evidence PATH|URL]...     a settled finding needs evidence
    release.py --self-test
Exit: 0 yes; 1 unknown (something could not be established); 2 usage or an invalid record; 3 no, with the reasons.

It never builds, signs, uploads, publishes, withdraws or deletes anything. `authorize` answers whether one step of a
publication or rollback plan may start now, and records that it started, so that it is not started twice. Preparing,
qualifying and deciding never authorize publication: only the owner's confirmation, given to that `authorize` command, with
the approval code of the exact plan and state, does. A confirmation is the owner's whole statement in the fixed form that
`check` and `review` print. It is recorded as history and never counted again; standing references are not counted. A
quotation, an observation and an evidence label are the recorder's: the tool cannot verify them.
PLAN is a publication-plan or a rollback-plan (references/records.md). Release records live in ops/releases/<label>/, under
one lock per checkout. Paths are relative to the repository's root.
Standard library only.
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
import re
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.dont_write_bytecode = True

try:
    import fcntl
except ImportError:                                                 # every release record is written under this lock
    sys.exit(f"error: unsupported and untested on {sys.platform}: no file lock")

HERE = Path(__file__).resolve().parent
FACTS = {"signing": ("identity", "timestamped"), "notarization": ("submission", "stapled"), "installer": ("platform", "environment")}
PRIVATE = re.compile(r"(?:/Users/|/home/|\\Users\\)[^\s/\\\"']+|PRIVATE KEY-----")
RELEASES = "ops/releases"                                   # every release record of a checkout, and the one lock
CONFIRM = re.compile(r"confirm ([a-z]+) ([0-9a-f]{12}) at ([a-z0-9][a-z0-9-]*(?:, [a-z0-9][a-z0-9-]*)*)")
SETTLED = ("published", "not-published", "withdrawn")
UNSETTLED = ("started", "partial", "failed", "unverified", "unknown")
_modules: dict = {}


class Stop(Exception):
    """An answer that is not yes: 1 unknown, 2 invalid, 3 no."""

    def __init__(self, code: int, *reasons: str):
        super().__init__("; ".join(reasons))
        self.code, self.reasons = code, reasons


def records():
    """The shared record checker: the generated copy beside this script, or the repository's own."""
    if "rec" not in _modules:
        path = HERE / "operational_records.py"
        if not path.exists():
            path = HERE.parent.parent.parent / "scripts" / "operational_records.py"
        spec = importlib.util.spec_from_file_location("release_operational_records", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _modules["rec"], _modules["checker"] = module, module.Checker(module.load_formats())
    return _modules["rec"]


def problems_of(record) -> list[str]:
    records()
    return _modules["checker"].check_json(record, str(record.get("kind") if isinstance(record, dict) else record))


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def past(when: str, at: str) -> bool:
    parse = records().parse_timestamp
    if parse(when) is None:
        raise Stop(2, f"{when!r} is not a UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)")
    return parse(when) <= parse(at)


# --- digests ------------------------------------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise OSError(f"{path.name} is not a regular file")
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tree_digest(root: Path) -> str:
    """The whole-tree digest of workspace-housekeeping's procedures, exactly: type, path, permission bits, content."""
    def unreadable(e):
        raise e
    h = hashlib.sha256()
    for top, dirs, files in os.walk(root, followlinks=False, onerror=unreadable):
        dirs.sort()
        for name in sorted(dirs + files):
            p = os.path.join(top, name)
            rel, st = os.path.relpath(p, root), os.lstat(p)
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                h.update(f"L {rel} {mode:o} {os.readlink(p)}\n".encode())
            elif stat.S_ISDIR(st.st_mode):
                h.update(f"D {rel} {mode:o}\n".encode())
            else:
                h.update(f"F {rel} {mode:o} {sha256_file(Path(p))}\n".encode())
    return h.hexdigest()


def dig(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Repo:
    def __init__(self, start: Path):
        start = start.resolve()
        top = next((p for p in (start, *start.parents) if (p / ".git").exists()), None)
        if top is None:
            raise Stop(2, "not in a git repository")
        self.root = top

    @staticmethod
    def run(where: Path, *args: str) -> str | None:
        try:
            r = subprocess.run(["git", "--no-optional-locks", "-C", str(where), *args], capture_output=True, timeout=60,
                               env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.decode("utf-8", "surrogateescape") if r.returncode == 0 else None

    def git(self, *args: str) -> str | None:
        return self.run(self.root, *args)

    def path(self, rel: str) -> Path:
        """A path inside the repository, with no symlink on it."""
        p = Path(os.path.normpath(self.root / rel))
        if self.root not in p.parents or p.resolve() != p:
            raise Stop(2, f"{rel}: not a plain path inside the repository")
        return p

    def rel(self, given: str) -> str:
        p = Path(os.path.normpath(Path.cwd() / given))
        p = p.parent.resolve() / p.name
        if self.root not in p.parents:
            raise Stop(2, f"{given}: outside the repository")
        return p.relative_to(self.root).as_posix()

    def digest(self, rel: str) -> tuple[str, str]:
        p = self.path(rel)
        if p.is_dir():
            return "tree", tree_digest(p)
        return "file", sha256_file(p)

    def state(self, item: dict, key: str = "path") -> str | None:
        """None when the bytes are the described ones; otherwise what is wrong."""
        try:
            kind, found = self.digest(item[key])
        except FileNotFoundError:
            return f"missing: {item[key]}"
        except OSError as e:
            return f"unreadable: {item[key]} ({e.strerror or e})"
        return None if found == item["sha256"] and item.get("type", kind) == kind else f"changed: {item[key]}"

    def load(self, rel: str, *kinds: str) -> tuple[dict, str]:
        """A valid record and the digest of its bytes."""
        path = self.path(rel)
        try:
            raw = path.read_bytes()
            record = records().strict_json(raw.decode("utf-8"))
        except FileNotFoundError:
            raise Stop(1, f"missing: {rel}") from None
        except (OSError, ValueError) as e:
            raise Stop(2, f"{rel}: {e}") from None
        found = problems_of(record)
        if found or record["kind"] not in kinds:
            raise Stop(2, *(found or [f"{rel}: a {record['kind']} record, expected {' or '.join(kinds)}"]))
        return record, hashlib.sha256(raw).hexdigest()

    def save(self, rel: str, record: dict, new: bool = False) -> None:
        found = problems_of(record)
        if found:
            raise Stop(2, *found)
        text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
        if PRIVATE.search(text):
            raise Stop(2, "the record would hold a home-directory path or a private key")
        path = self.path(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        if new:
            try:
                with open(path, "x", encoding="utf-8") as f:
                    f.write(text)
            except FileExistsError:
                raise Stop(3, f"{rel} exists: manifests and records are never overwritten") from None
            return
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    def release(self, rel: str) -> dict:
        """A release record, where release records belong: anywhere else it would be outside the lock and the neighbour check."""
        parts = Path(rel).parts
        if rel != Path(rel).as_posix() or parts[:2] != tuple(RELEASES.split("/")) or len(parts) != 4 or Path(rel).suffix != ".json":
            raise Stop(2, f"{rel}: a release record belongs in {RELEASES}/<label>/")
        return self.load(rel, "release")[0]

    @contextlib.contextmanager
    def lock(self):
        """Exclusive, for every release record of this checkout: on their folder, so there is no lock file to leave behind."""
        fd = os.open(self.path(RELEASES), os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


# --- evaluation ---------------------------------------------------------------------------------------------------

def basis(rel: dict) -> str:
    """Everything a decision rests on. Events are what happened afterwards, so they are not in it."""
    return dig({k: rel[k] for k in ("product", "version_label", "product_version", "candidate", "gates", "results", "issues", "waivers")})


def latest(items: list, key: str, ident: str) -> dict | None:
    return next((i for i in reversed(items) if i[key] == ident), None)


def covered_by(rel: dict, target: str) -> str:
    """The digest of what a waiver of this target would cover now."""
    kind, ident = target.split(":", 1)
    entry = latest(rel["results"], "gate", ident) if kind == "gate" else latest(rel["issues"], "id", ident)
    return dig(entry or {"target": target, "result": "not-run", "candidate": rel["candidate"]["sha256"]})


def waiver_for(rel: dict, target: str, at: str) -> tuple[dict | None, str]:
    """A waiver that covers this target as it stands now, and why the others do not."""
    why = "no waiver"
    for w in rel["waivers"]:
        if w["target"] != target:
            continue
        if w["candidate"] != rel["candidate"]["sha256"]:
            why = "its waiver is for another candidate"
        elif w["covers"] != covered_by(rel, target):
            why = "its waiver covers another result"
        elif past(w["expires"], at):
            why = "its waiver expired"
        else:
            return w, ""
    return None, why


def evaluate(repo: Repo, rel: dict, at: str) -> tuple[list[str], list[str], dict]:
    """(what stops this candidate now, what the owner should know, the manifest)."""
    stops, notes = [], []
    problem = repo.state(rel["candidate"])
    if problem:
        return [f"candidate manifest {problem}"], notes, {}
    man, _ = repo.load(rel["candidate"]["path"], "artifact-manifest")
    if man["class"] != "release-candidate":
        stops.append(f"unqualified: the manifest is a {man['class']} build, not a release candidate")
    if any(man[k] != rel[k] for k in ("product", "version_label", "product_version")):
        stops.append("mismatch: the manifest is for another product or version")
    if man["source"]["dirty"]:
        stops.append("unqualified: built from uncommitted source")
    if man.get("gates") != rel["gates"]:
        stops.append("mismatch: the gates are not the ones pinned by the candidate")
    stops += [f"artifact {p}" for p in map(repo.state, man["subjects"]) if p]
    problem = repo.state(rel["gates"])
    if problem:
        return stops + [f"gates {problem}"], notes, man
    gates, _ = repo.load(rel["gates"]["path"], "release-gates")
    if gates["product"] != rel["product"]:
        stops.append("mismatch: the gates are for another product")
    if not any(g["required"] and g["kind"] == "technical" for g in gates["gates"]):
        stops.append("unqualified: no required technical gate")
    digests = {s["name"]: s["sha256"] for s in man["subjects"]}
    for g in gates["gates"]:
        why, entry = failing(repo, g, latest(rel["results"], "gate", g["id"]), digests)
        if entry and entry["result"] != "fail" and any(r["gate"] == g["id"] and r["result"] == "fail" for r in rel["results"]):
            notes.append(f"gate {g['id']}: {entry['result']} after a recorded failure ({entry.get('reason', 'no reason')})")
        if why and not g["required"]:
            notes.append(f"gate {g['id']} (not required): {why}")
        elif why:
            waiver, no = waiver_for(rel, f"gate:{g['id']}", at)
            if waiver and g["waivable"]:
                notes.append(f"gate {g['id']}: WAIVED until {waiver['expires']}: {why} ({waiver['reason']})")
            else:
                stops.append(f"unqualified: gate {g['id']}: {why}; " + (f"{no} (CONFIRM WAIVE gate:{g['id']} {covered_by(rel, 'gate:' + g['id'])[:12]} UNTIL <expiry>)" if g["waivable"]
                                                                         else "this gate is not waivable"))
    for ident in dict.fromkeys(i["id"] for i in rel["issues"]):
        issue = latest(rel["issues"], "id", ident)
        worst = "blocker" if any(i["id"] == ident and i["severity"] == "blocker" for i in rel["issues"]) else issue["severity"]
        text = f"{issue['type']} {ident} ({worst}): {issue['summary']}"
        if issue["status"] == "resolved":
            changed = [p for p in (repo.state(e, "id") for e in issue["evidence"] if e["type"] == "file") if p]
            (stops if changed else notes).append(f"{'unqualified: ' if changed else 'resolved: '}{text}{''.join('; evidence ' + c for c in changed)}")
            continue
        if worst == "blocker":
            waiver, no = waiver_for(rel, f"issue:{ident}", at)
            if waiver is None:
                stops.append(f"unqualified: {text}; {no} (CONFIRM WAIVE issue:{ident} {covered_by(rel, 'issue:' + ident)[:12]} UNTIL <expiry>)")
                continue
            text += f"; WAIVED until {waiver['expires']} ({waiver['reason']})"
        notes.append(text)
    return stops, notes, man


def failing(repo: Repo, gate: dict, entry: dict | None, digests: dict) -> tuple[str | None, dict | None]:
    """Why this gate does not pass, or None."""
    if entry is None or entry["result"] == "not-run":
        return "not run", entry
    names = gate.get("subjects", list(digests))
    if set(names) - set(digests):
        return "it names a subject the candidate does not have", entry
    if entry["result"] == "fail":
        return f"failed: {entry['summary']}", entry
    if {b["name"]: b["sha256"] for b in entry["subjects"]} != {n: digests[n] for n in names}:
        return "its result is for other bytes", entry
    missing = [k for k in FACTS.get(gate["kind"], ()) if not entry.get("facts", {}).get(k)]
    if missing:
        return f"a {gate['kind']} result without {', '.join(missing)}", entry
    if entry["label"] in ("INFERRED", "UNKNOWN"):
        return f"its pass is {entry['label']}", entry
    files = [e for e in entry["evidence"] if e["type"] == "file"]
    if entry["label"] == "VERIFIED" and not files:
        return "VERIFIED without the saved output of the check", entry
    changed = [p for p in (repo.state(e, "id") for e in files) if p]
    return (f"evidence {changed[0]}" if changed else None), entry


def decision_problem(rel: dict) -> str | None:
    last = rel["decisions"][-1] if rel["decisions"] else None
    if last is None:
        return "no release decision"
    if last["decision"] != "release":
        return f"the last decision is {last['decision']}"
    return None if last["basis"] == basis(rel) else "the release decision was made on other results, issues or waivers"


def destination_state(rel: dict, ident: str) -> str | None:
    e = latest(rel["events"], "destination", ident)
    return e and (e["found"] if e["event"] == "reconciled" else e["event"])


def last_start(rel: dict, ident: str) -> dict | None:
    return next((e for e in reversed(rel["events"]) if e["destination"] == ident and e["event"] == "started"), None)


def moved(rel: dict, plan: dict, dest: dict, where: str = "") -> list[str]:
    """Not the destination recorded under this id: a matching id is not a matching address or store product."""
    start = last_start(rel, dest["id"])
    if start is None or destination_state(rel, dest["id"]) == "not-published":
        return []
    was, is_ = (start["target"], start["store_product_id"]), (dest["target"], plan["store_product_id"])
    return [f"mismatch: {where}{dest['id']} was published at {' / '.join(was)}, not {' / '.join(is_)}"] if was != is_ else []


def loose(target: str) -> str:
    """Addresses that may be the same. Used only to refuse; permission needs the exact recorded address."""
    return target.strip().rstrip("/").casefold()


def refuse(stops: list[str]) -> None:
    """Every reason; unknown (1) only when nothing else is wrong."""
    if stops:
        raise Stop(1 if all(re.search(r"^unknown:|(?:^| )(?:missing|unreadable): ", s) for s in stops) else 3, *stops)


def destinations(rel: dict) -> list[tuple[str, str | None]]:
    return [(d, destination_state(rel, d)) for d in dict.fromkeys(e["destination"] for e in rel["events"])]


def unsettled(rel: dict, recovering: tuple = ()) -> list[str]:
    """What is unresolved in this release. A recovery plan may address its own partial destinations, and nothing else."""
    return [f"unreconciled: {d} is {s}" for d, s in destinations(rel) if s in UNSETTLED and not (s == "partial" and d in recovering)]


def unsettled_elsewhere(rel: dict, plan: dict, others: list) -> list[str]:
    """What other releases left unresolved at this plan's destinations: any product's at the same address, this product's by id."""
    out = []
    for name, o in others:
        for d, s in destinations(o):
            start = last_start(o, d)
            if s in UNSETTLED and any(start is None or loose(start["target"]) == loose(p["target"]) or (o["product"] == rel["product"] and d == p["id"])
                                      for p in plan["destinations"]):
                out.append(f"unreconciled: {d} is {s} in {name}")
    return out


def review(repo: Repo, plan: dict, plan_sha: str, at: str) -> dict:
    """What stops the plan now, and what the owner would be approving. Changes nothing."""
    stops = ["expired: the plan was valid until " + plan["valid_until"]] if past(plan["valid_until"], at) else []
    where = plan["release"]["path"] if plan["kind"] == "publication-plan" else plan["withdraws"]["path"]
    rel = repo.release(where)
    if rel["product"] != plan["product"]:
        stops.append("mismatch: the plan names another product than the release")
    others, unread = neighbours(repo, where)
    more, notes, bound = (publication if plan["kind"] == "publication-plan" else rollback)(repo, plan, plan_sha, rel, others, at)
    notes.append("local records only: what is at the destinations now was not checked")
    recovering = tuple(d["id"] for d in plan["destinations"] if plan["kind"] == "rollback-plan" or d["action"] == "correct")
    setbacks = [e for e in rel["events"] if e["event"] not in ("started", "published")]
    code = dig([plan_sha, basis(rel), rel["decisions"], setbacks, bound, notes])[:12]
    return {"stops": stops + more + unread + unsettled(rel, recovering) + unsettled_elsewhere(rel, plan, others), "notes": notes, "release": rel,
            "path": where, "code": code}


def publication(repo: Repo, plan: dict, plan_sha: str, rel: dict, others: list, at: str) -> tuple[list[str], list[str], list]:
    stops, notes, man = evaluate(repo, rel, at)
    stops += [f"unqualified: {p}" for p in [decision_problem(rel)] if p]
    ref = plan["release"]
    if (plan["product_version"], ref["candidate"], ref["basis"]) != (rel["product_version"], rel["candidate"]["sha256"], basis(rel)):
        stops.append("mismatch: the plan is for another version, candidate or decision")
    stops += [f"mismatch: {name} is another candidate of {rel['product_version']}, and was already published or started" for name, o in others
              if (o["product"], o["product_version"]) == (rel["product"], rel["product_version"]) and any(s != "not-published" for _, s in destinations(o))]
    for d in plan["destinations"]:
        start = last_start(rel, d["id"])
        if d["action"] == "correct" and not (len(plan["destinations"]) == 1 and destination_state(rel, d["id"]) == "partial"
                                             and start and start["plan_kind"] == "publication-plan"):
            stops.append(f"invalid: a correction is a plan of its own, for one destination found partial; {d['id']} is {destination_state(rel, d['id'])}")
    subjects = {s["name"]: s for s in man.get("subjects", [])}
    for a in plan["artifacts"]:
        s = subjects.get(a["name"])
        if s is None or s["sha256"] != a["sha256"]:
            stops.append(f"mismatch: artifact {a['name']} is not the candidate's")
        elif s["type"] != "file":
            stops.append(f"unqualified: artifact {a['name']} is a directory; publish its package")
    stops += [f"plan file {p}" for p in map(repo.state, plan["copy"] + plan["assets"]) if p]
    stops += [p for d in plan["destinations"] for p in moved(rel, plan, d)]
    named = {"artifacts": {a["name"] for a in plan["artifacts"]}, "copy": {c["path"] for c in plan["copy"]}, "assets": {c["path"] for c in plan["assets"]}}
    for key, listed in named.items():
        used = {n for d in plan["destinations"] for n in d[key]}
        stops += [f"mismatch: {key} {n} is used and not approved" for n in sorted(used - listed)]
        stops += [f"mismatch: {key} {n} goes to no destination" for n in sorted(listed - used)]
    return stops, notes + [f"{d['id']}: {d['action']} to {d['target']}; undo: {d['undo']}" for d in plan["destinations"]], []


def neighbours(repo: Repo, path: str) -> tuple[list[tuple[str, dict]], list[str]]:
    """Every other release record of this checkout, and what could not be read among them."""
    found, unread = [], []
    for p in sorted(repo.path(RELEASES).rglob("*.json")):
        name = p.relative_to(repo.root).as_posix()
        try:
            record = records().strict_json(p.read_text(encoding="utf-8"))
            if name != path and isinstance(record, dict) and record.get("kind") == "release":
                found.append((name, repo.load(name, "release")[0]))
        except (Stop, OSError, ValueError) as e:
            unread.append(f"unknown: {name} cannot be read, so another release may be hidden there ({e})")
    return found, unread


def rollback(repo: Repo, plan: dict, plan_sha: str, rel: dict, others: list, at: str) -> tuple[list[str], list[str], list]:
    ref, target, stops, notes, bound = plan["withdraws"], plan["target"], [], [], []
    if (ref["version_label"], ref["candidate"]) != (rel["version_label"], rel["candidate"]["sha256"]):
        stops.append("invalid: the withdrawn release is not the one named")
    state = {d["id"]: destination_state(rel, d["id"]) for d in plan["destinations"]}
    done = [d for d, s in state.items() if s == "withdrawn" and (last_start(rel, d) or {}).get("plan") == plan_sha]
    if len(done) == len(state):
        stops.append("invalid: nothing is left of this plan")
    for d in plan["destinations"]:
        stops += moved(rel, plan, d)
        if d["id"] not in done and state[d["id"]] in (None, "not-published", "withdrawn"):
            stops.append(f"invalid: nothing is published at {d['id']}")
        if d["action"] == "restore" and target is None:
            stops.append(f"invalid: {d['id']} restores nothing: no target")
        since = max((e["at"] for e in rel["events"] if e["destination"] == d["id"] and e["event"] == "started"), default="")
        stops += [f"invalid: {name} was published at {d['id']}'s address later" for name, o in others for other_id, s in destinations(o)
                  if s == "published" and (start := last_start(o, other_id)) and loose(start["target"]) == loose(d["target"]) and start["at"] > since]
    if target is not None:
        other = repo.release(target["path"])
        bound = [basis(other), other["decisions"], other["events"]]         # the approval covers exactly this target, as it is
        if (target["version_label"], target["candidate"]) != (other["version_label"], other["candidate"]["sha256"]):
            stops.append("invalid: the target release is not the one named")
        if other["candidate"]["sha256"] == rel["candidate"]["sha256"]:
            stops.append("invalid: the target is the withdrawn candidate itself")
        if other["product"] != plan["product"]:
            stops.append("invalid: the target is another product")
        stops += [f"ambiguous: {name} is also {other['product_version']}" for name, o in others if name != target["path"] and o["product"] == other["product"] and (
            o["version_label"] == other["version_label"]
            or (o["product_version"] == other["product_version"] and any(s != "not-published" for _, s in destinations(o))))]
        problems, more, _ = evaluate(repo, other, at)
        stops += [f"target {p}" for p in problems + [p for p in [decision_problem(other)] if p] + unsettled(other)]
        notes += [f"target {n}" for n in more]
        for d in plan["destinations"]:
            if d["action"] == "restore":
                stops += moved(other, plan, d, "the target's ")
                if destination_state(other, d["id"]) != "published":
                    stops.append(f"invalid: the target was not published at {d['id']}")
    notes += [f"reason: {plan['reason']}", f"compatibility: {plan['compatibility']}", *(f"CANNOT BE UNDONE: {x}" for x in plan["cannot_undo"]),
              *(f"recovery: {x}" for x in plan["recovery"]), *(f"{d['id']}: {d['action']} at {d['target']}" for d in plan["destinations"])]
    return stops, notes, bound


def said(quote: str | None, by: str | None, scope: str) -> str:
    """The owner's whole statement, with case and spacing set aside. It must be there."""
    if not quote or not quote.strip() or not by:
        raise Stop(3, f"not authorized: {scope} needs the owner's words with this command (--owner-quote, --by)")
    return " ".join(quote.split()).casefold()


def confirmed(quote: str | None, by: str | None, scope: str, form: str) -> None:
    """The whole statement is exactly this confirmation. Nothing is interpreted."""
    if said(quote, by, scope) != " ".join(form.split()).casefold():
        raise Stop(3, f"not authorized: {scope} needs the owner's whole statement to be the confirmation that `check` prints for exactly this")


def confirmed_step(quote: str | None, by: str | None, plan: dict, item: dict, code: str) -> None:
    """The whole statement confirms this step: its verb, the code of this plan and state, and destinations that have that verb."""
    m = CONFIRM.fullmatch(said(quote, by, f"{item['action']} at {item['id']}"))
    if not m:
        raise Stop(3, "not authorized: not a confirmation; the owner's whole statement must be the line that `review` prints")
    verb, given, ids = m.group(1), m.group(2), m.group(3).split(", ")
    if verb != item["action"]:
        raise Stop(3, f"not authorized: the words confirm {verb}, and this step is {item['action']}")
    if given != code:
        raise Stop(3, "not authorized: the words confirm another plan or state than this one")
    if item["id"] not in ids or set(ids) - {d["id"] for d in plan["destinations"] if d["action"] == verb}:
        raise Stop(3, f"not authorized: the words do not confirm {item['id']}, or name a destination this plan does not {verb}")


def reference(quote: str, by: str, scope: str, at: str, expires: str) -> dict:
    ref = {"level": "R2", "scope": scope, "source": "owner-session", "by": by, "ref": f"owner session of {at[:10]}",
           "quote": quote, "granted": at, "expires": expires}
    found: list[str] = []
    records()
    _modules["checker"].check_object(ref, "authorization-reference", "approval", found)
    if found:
        raise Stop(2, *found)
    return ref


# --- commands -----------------------------------------------------------------------------------------------------

def evidence(repo: Repo, given: list[str]) -> list[dict]:
    out = []
    for e in given:
        if e.startswith("https://"):
            out.append({"type": "ci-run" if "/actions/runs/" in e else "url", "id": e})
        else:
            rel = repo.rel(e)
            out.append({"type": "file", "id": rel, "sha256": sha256_file(repo.path(rel))})
    return out


def pair(text: str) -> tuple[str, str]:
    key, sep, value = text.partition("=")
    if not sep or not key or not value:
        raise Stop(2, f"{text!r}: expected NAME=VALUE")
    return key, value


def cmd_manifest(repo: Repo, a, at: str) -> int:
    if a.commit:
        if not a.record or repo.git("cat-file", "-e", a.commit + "^{commit}") is None:
            raise Stop(2, "--commit needs --record (the build's URL) and a commit this repository has")
        source = {"commit": repo.git("rev-parse", a.commit + "^{commit}").strip(), "dirty": False, "basis": "build-record", "record": a.record}
    else:
        head, status = repo.git("rev-parse", "HEAD"), repo.git("status", "--porcelain")
        if head is None or status is None:
            raise Stop(1, "the source revision cannot be established")
        source = {"commit": head.strip(), "dirty": bool(status.strip()), "basis": "checkout"}
    source["repository"] = a.repository
    subjects = []
    for name, given in map(pair, a.subject):
        rel = repo.rel(given)
        kind, sha = repo.digest(rel)
        subjects.append({"name": name, "path": rel, "type": kind, "sha256": sha})
    man = {"kind": "artifact-manifest", "version": 1, "class": a.klass, "product": a.product, "version_label": a.version,
           "product_version": a.product_version or a.version,
           "created": at, "subjects": subjects, "source": source,
           "build": {"builder": a.builder, "command": a.build_command, "configuration": a.configuration, "toolchain": a.tool},
           "dependencies": [{"name": n, "sha256": repo.digest(repo.rel(p))[1]} for n, p in map(pair, a.dependency)],
           "reproduction": {"status": a.reproduction, "evidence": evidence(repo, a.evidence), **({"compared": a.compared} if a.compared else {})}}
    if a.gates:
        rel = repo.rel(a.gates)
        repo.load(rel, "release-gates")
        man["gates"] = {"path": rel, "sha256": sha256_file(repo.path(rel))}
    if a.klass == "release-candidate":
        if source["dirty"]:
            raise Stop(3, "unqualified: a release candidate needs a clean checkout")
        if not a.gates or repo.git("hash-object", "--", str(repo.path(man["gates"]["path"]))) != repo.git("rev-parse", f"{source['commit']}:{man['gates']['path']}"):
            raise Stop(3, "unqualified: the gates must be committed, unchanged, in the candidate's source commit")
    repo.save(repo.rel(a.out), man, new=True)
    print(f"{a.klass} {a.product} {a.version}: {len(subjects)} subjects; manifest sha256 {sha256_file(repo.path(repo.rel(a.out)))}")
    return 0


def cmd_verify(repo: Repo, a, at: str) -> int:
    man, sha = repo.load(repo.rel(a.file), "artifact-manifest")
    stops = [p for p in map(repo.state, man["subjects"]) if p]
    if stops:
        raise Stop(3 if any(p.startswith("changed") for p in stops) else 1, *stops)
    print(f"{len(man['subjects'])} of {len(man['subjects'])} subjects match manifest {sha}")
    return 0


def cmd_open(repo: Repo, a, at: str) -> int:
    man, sha = repo.load(repo.rel(a.candidate), "artifact-manifest")
    if man["class"] != "release-candidate":
        raise Stop(3, f"unqualified: a {man['class']} build cannot become a release; make a release candidate")
    rel = repo.rel(a.file)
    if Path(rel).parent.as_posix() != f"{RELEASES}/{man['version_label']}":
        raise Stop(2, f"the record of {man['version_label']} belongs in {RELEASES}/{man['version_label']}/")
    repo.save(rel, {"kind": "release", "version": 1, "product": man["product"], "version_label": man["version_label"], "product_version": man["product_version"],
                    "candidate": {"path": repo.rel(a.candidate), "sha256": sha}, "gates": man["gates"], "results": [], "issues": [],
                    "waivers": [], "decisions": [], "events": []}, new=True)
    return 0


def change(repo: Repo, a, fn) -> int:
    """Append to a release record, under its lock."""
    name = repo.rel(a.file)
    with repo.lock():
        rel = repo.release(name)
        code = fn(rel)
        repo.save(name, rel)
    return code or 0


def cmd_result(repo: Repo, a, at: str) -> int:
    def go(rel):
        _, _, man = evaluate(repo, rel, at)
        gates, sha = repo.load(rel["gates"]["path"], "release-gates")
        gate = next((g for g in gates["gates"] if g["id"] == a.gate), None)
        if sha != rel["gates"]["sha256"] or gate is None or not man:
            raise Stop(3, f"changed or unknown: gate {a.gate} is not one the candidate pinned")
        names = gate.get("subjects", [s["name"] for s in man["subjects"]])
        tested = [s for s in man["subjects"] if s["name"] in names]
        problems = [p for p in map(repo.state, tested) if p]
        if problems and a.result != "not-run":
            raise Stop(3, *(f"artifact {p}: a result is recorded only for the candidate's bytes" for p in problems))
        before = [r["result"] for r in rel["results"] if r["gate"] == a.gate]
        if a.result == "not-run" and {"pass", "fail"} & set(before):
            raise Stop(3, "the gate was run; its result stays")
        if a.result == "pass" and "fail" in before and not a.reason:
            raise Stop(3, "a pass after a failure on the same bytes needs --reason; the failure stays in the record")
        entry = {"gate": a.gate, "result": a.result, "subjects": [{"name": s["name"], "sha256": s["sha256"]} for s in tested],
                 "at": at, "by": a.by, "label": a.label, "summary": a.summary, "evidence": evidence(repo, a.evidence)}
        if a.fact:
            entry["facts"] = dict(map(pair, a.fact))
        if a.reason:
            entry["reason"] = a.reason
        why, _ = failing(repo, gate, entry, {s["name"]: s["sha256"] for s in man["subjects"]})
        if a.result == "pass" and why:
            raise Stop(3, f"not a pass: {why}")
        rel["results"].append(entry)
        print(f"gate {a.gate}: {a.result} ({a.label}) on {len(tested)} subjects")
    return change(repo, a, go)


def cmd_issue(repo: Repo, a, at: str) -> int:
    def go(rel):
        rel["issues"].append({"id": a.id, "type": a.type, "severity": a.severity, "status": a.status, "summary": a.summary, "at": at,
                              "by": a.by, "evidence": evidence(repo, a.evidence), **({"tracker": a.tracker} if a.tracker else {})})
    return change(repo, a, go)


def cmd_check(repo: Repo, a, at: str) -> int:
    rel = repo.release(repo.rel(a.file))
    stops, notes, _ = evaluate(repo, rel, at)
    for n in notes:
        print("note:", n)
    for d, s in destinations(rel):
        print(f"destination {d}: {s}, by this checkout's records")
    print("decision:", decision_problem(rel) or "release, on exactly this state")
    refuse(stops)
    print(f"qualified {rel['product']} {rel['version_label']}. This authorizes no publication. The owner's decision, if it is one:")
    print(" ", release_form(rel))
    return 0


def release_form(rel: dict) -> str:
    """Earlier decisions are in the code, so words given before a stop do not decide again."""
    return f"CONFIRM RELEASE {rel['product_version']} {dig([basis(rel), rel['decisions']])[:12]}"


def cmd_waive(repo: Repo, a, at: str) -> int:
    def go(rel):
        kind, _, ident = a.target.partition(":")
        gates, _ = repo.load(rel["gates"]["path"], "release-gates")
        gate = next((g for g in gates["gates"] if g["id"] == ident), None) if kind == "gate" else None
        if kind == "gate" and (gate is None or not gate["waivable"]):
            raise Stop(3, f"{a.target} is unknown or not waivable")
        if kind == "issue" and latest(rel["issues"], "id", ident) is None:
            raise Stop(3, f"{a.target} is unknown")
        if past(a.expires, at):
            raise Stop(3, "expired: a waiver ends in the future")
        confirmed(a.owner_quote, a.by, f"waiving {a.target}", f"CONFIRM WAIVE {a.target} {covered_by(rel, a.target)[:12]} UNTIL {a.expires}")
        rel["waivers"].append({"target": a.target, "covers": covered_by(rel, a.target), "candidate": rel["candidate"]["sha256"], "reason": a.reason, "at": at,
                               "expires": a.expires, "approval": reference(a.owner_quote, a.by, f"waive {a.target}", at, a.expires),
                               **({"tracker": a.tracker} if a.tracker else {})})
    return change(repo, a, go)


def cmd_decide(repo: Repo, a, at: str) -> int:
    def go(rel):
        entry = {"decision": a.decision, "basis": basis(rel), "at": at, "by": a.by}
        if a.decision == "release":
            stops, _, _ = evaluate(repo, rel, at)
            refuse(stops)
            confirmed(a.owner_quote, a.by, "a release decision", release_form(rel))
            entry["approval"] = reference(a.owner_quote, a.by, f"release {rel['product']} {rel['version_label']}", at, "until revoked")
        if a.reason:
            entry["reason"] = a.reason
        rel["decisions"].append(entry)
        print(f"decided: {a.decision}. This authorizes no publication")
    return change(repo, a, go)


def cmd_review(repo: Repo, a, at: str) -> int:
    plan, sha = repo.load(repo.rel(a.file), "publication-plan", "rollback-plan")
    found = review(repo, plan, sha, at)
    print(json.dumps({k: v for k, v in plan.items() if k not in ("kind", "version")}, indent=2, ensure_ascii=False))
    for n in found["notes"]:
        print("note:", n)
    refuse(found["stops"])
    print("A review authorizes nothing. The owner's confirmations, if they are given (destinations may be left out):")
    for verb in dict.fromkeys(d["action"] for d in plan["destinations"]):
        print(f"  CONFIRM {verb.upper()} {found['code']} AT {', '.join(d['id'] for d in plan['destinations'] if d['action'] == verb)}")
    return 0


def cmd_authorize(repo: Repo, a, at: str) -> int:
    with repo.lock():                                                # every record is read once, under the lock
        plan, sha = repo.load(repo.rel(a.file), "publication-plan", "rollback-plan")
        found = review(repo, plan, sha, at)
        rel, ids = found["release"], [d["id"] for d in plan["destinations"]]
        refuse(found["stops"])
        if a.destination not in ids:
            raise Stop(3, f"mismatch: {a.destination} is not a destination of this plan")
        done, there = {"publication-plan": "published", "rollback-plan": "withdrawn"}[plan["kind"]], destination_state(rel, a.destination)
        item = next(d for d in plan["destinations"] if d["id"] == a.destination)
        if there == "published" and plan["kind"] == "publication-plan":
            if item["action"] != "update" or (last_start(rel, a.destination) or {}).get("plan") == sha:
                raise Stop(3, f"already published at {a.destination}: not started again")
        elif there == "withdrawn":
            raise Stop(3, f"withdrawn at {a.destination}: publish it again only as a new candidate")
        waiting = [d for d in ids[:ids.index(a.destination)] if destination_state(rel, d) != done
                   or not any(e["destination"] == d and e["event"] == "started" and e["plan"] == sha for e in rel["events"])]
        if waiting:
            raise Stop(3, f"out of order: {', '.join(waiting)} comes first")
        confirmed_step(a.owner_quote, a.by, plan, item, found["code"])
        event = {"destination": a.destination, "event": "started", "at": at, "by": a.by, "observed": a.observed, "plan": sha, "plan_kind": plan["kind"], "code": found["code"],
                 "target": item["target"], "store_product_id": plan["store_product_id"]}
        if plan["kind"] == "publication-plan":
            event["approval"] = reference(a.owner_quote, a.by, f"publish {rel['product']} {rel['version_label']} at {a.destination}", at, plan["valid_until"])
        else:                                       # R3 is confirmed every time and never recorded as a transferable reference
            event["confirmation"] = {"by": a.by, "quote": a.owner_quote, "given": at, "code": found["code"]}
        rel["events"].append(event)
        repo.save(found["path"], rel)
    print(f"authorized once, now: {item['action']} at {a.destination} ({item['target']}). Record its outcome before anything else")
    return 0


def cmd_outcome(repo: Repo, a, at: str) -> int:
    def go(rel):
        e = latest(rel["events"], "destination", a.destination)
        if e is None or e["event"] != "started":
            raise Stop(3, f"{a.destination} was not started, or its outcome is recorded; reconcile instead")
        if a.result in ("published", "withdrawn") and (a.result == "withdrawn") != (e["plan_kind"] == "rollback-plan"):
            raise Stop(3, f"a {e['plan_kind']} step does not end as {a.result}")
        rel["events"].append({"destination": a.destination, "event": a.result, "at": at, "by": a.by, "observed": a.observed, "plan": e["plan"],
                              "plan_kind": e["plan_kind"], "evidence": evidence(repo, a.evidence)})
    change(repo, a, go)
    if a.result in UNSETTLED:
        raise Stop(3, f"stopped: {a.destination} is {a.result}. Nothing else may start, nothing is retried, repaired or rolled back; look, reconcile, ask the owner")
    return 0


def cmd_reconcile(repo: Repo, a, at: str) -> int:
    def go(rel):
        if destination_state(rel, a.destination) not in UNSETTLED:
            raise Stop(3, f"{a.destination} has nothing to reconcile")
        rel["events"].append({"destination": a.destination, "event": "reconciled", "found": a.found, "at": at, "by": a.by, "observed": a.observed,
                              "evidence": evidence(repo, a.evidence)})
        print("recorded; the approval code has changed, so the owner is asked again before anything starts")
    change(repo, a, go)
    if a.found in UNSETTLED:
        raise Stop(3, f"recorded, and not resolved: {a.destination} is {a.found}. Nothing else may start")
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name: str, *required: str, optional=(), many=(), choices=None, file=True):
        p = sub.add_parser(name)
        if file:
            p.add_argument("file")
        for n in required:
            p.add_argument("--" + n, required=True, choices=(choices or {}).get(n), dest="klass" if n == "class" else None)
        for n in optional:
            p.add_argument("--" + n, choices=(choices or {}).get(n))
        for n in many:
            p.add_argument("--" + n, action="append", default=[])
        return p
    m = add("manifest", "out", "class", "product", "version", "builder", "build-command", "configuration", "repository", file=False,
            optional=("gates", "commit", "record", "compared", "product-version"), many=("dependency", "evidence"),
            choices={"class": ("development", "audition", "release-candidate")})
    m.add_argument("--subject", action="append", required=True)
    m.add_argument("--tool", action="append", required=True)
    m.add_argument("--reproduction", choices=("none", "documented", "demonstrated"), default="none")
    add("verify")
    add("open", "candidate")
    add("result", "gate", "result", "label", "summary", "by", optional=("reason",), many=("evidence", "fact"), choices={"result": ("pass", "fail", "not-run")})
    add("issue", "id", "type", "severity", "status", "summary", "by", optional=("tracker",), many=("evidence",),
        choices={"type": ("defect", "limitation"), "severity": ("blocker", "major", "minor"), "status": ("open", "resolved")})
    add("check")
    add("waive", "target", "reason", "expires", optional=("owner-quote", "by", "tracker"))
    add("decide", "decision", "by", optional=("owner-quote", "reason"), choices={"decision": ("release", "do-not-release")})
    add("review")
    add("authorize", "destination", "observed", optional=("owner-quote", "by"))
    add("outcome", "destination", "result", "observed", "by", many=("evidence",), choices={"result": ("published", "partial", "failed", "unknown", "withdrawn")})
    add("reconcile", "destination", "found", "observed", "by", many=("evidence",), choices={"found": (*SETTLED, "partial", "unverified", "unknown")})
    return ap


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("release self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    a = parser().parse_args(argv)
    try:
        return globals()["cmd_" + a.cmd](Repo(Path.cwd()), a, now())
    except Stop as e:
        for r in e.reasons:
            print({1: "unknown", 2: "error"}.get(e.code, "no") + ":", r)
        return e.code
    except OSError as e:
        print(f"unknown: {e}")
        return 1


# --- self-test ----------------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    """Synthetic products in a temporary repository. The clock is replaced in this process only; no option can do it."""
    failures: list[str] = []
    here, clock = Path.cwd(), globals()["now"]
    T0, T1, LATER = "2030-01-01T10:00:00Z", "2030-01-02T10:00:00Z", "2030-02-01T10:00:00Z"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def expect(label: str, condition: bool, detail="") -> None:
        if not condition:
            failures.append(f"{label}: {detail}" if detail else label)

    def at(when: str) -> None:
        globals()["now"] = lambda: when

    def run(*argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = main(list(argv))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def yes(label: str, *argv: str) -> str:
        code, out = run(*argv)
        expect(label, code == 0, f"exit {code}: {out.strip()}")
        return out

    def no(label: str, reason: str, *argv: str, code: int = 3) -> None:
        got, out = run(*argv)
        expect(label, got == code and reason in out, f"exit {got}, expected {code} and {reason!r}: {out.strip()}")

    def write(name: str, value) -> None:
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

    def read(name: str):
        return json.loads(Path(name).read_text(encoding="utf-8"))

    def git(*args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args], check=True,
                       capture_output=True, env=env)

    def candidate(version: str, content: str, *more: str) -> str:
        d = f"ops/releases/{version}"
        for name in ("mac", "win"):
            write(f"dist/{version}/{name}.pkg", f"{content} {name}")
        yes(f"manifest {version}", "manifest", "--out", f"{d}/manifest.json", "--class", "release-candidate", "--product", "synth", "--version", version,
            "--subject", f"mac=dist/{version}/mac.pkg", "--subject", f"win=dist/{version}/win.pkg", "--gates", "ops/gates.json", "--builder", "ci:example",
            "--build-command", "make dist", "--configuration", "Release", "--repository", "example", "--tool", "cc 1.0", "--reproduction", "documented",
            "--evidence", "evidence.txt", *more)
        yes(f"open {version}", "open", f"{d}/release.json", "--candidate", f"{d}/manifest.json")
        return f"{d}/release.json"

    def passes(rel: str, gate: str, *more: str) -> tuple:
        return ("result", rel, "--gate", gate, "--result", "pass", "--label", "OBSERVED", "--summary", "ok", "--by", "agent", "--evidence", "evidence.txt", *more)

    SIGN = ("--fact", "identity=Example Cert", "--fact", "timestamped=yes")
    OWNER = ("--by", "github:example-owner")
    STEP = "(?:PUBLISH|UPDATE|SEND|CORRECT|WITHDRAW|RESTORE)"

    def code_of(out: str, what: str) -> str:
        m = re.search(rf"CONFIRM {what}.* ([0-9a-f]{{12}})", out)
        return m.group(1) if m else "0" * 12

    def waive(rel: str, target: str, reason: str = "known") -> tuple:
        """The owner's words for exactly what stops the candidate now."""
        m = re.search(rf"CONFIRM WAIVE {target} ([0-9a-f]{{12}})", run("check", rel)[1])
        return ("waive", rel, "--target", target, "--reason", reason, "--expires", T1, *OWNER, "--owner-quote",
                f"confirm waive {target} {m.group(1) if m else '0' * 12} until {T1}")

    def release_words(rel: str) -> tuple:
        return ("decide", rel, "--decision", "release", *OWNER, "--owner-quote", re.search("CONFIRM RELEASE.*|$", run("check", rel)[1]).group(0))

    def decide(rel: str) -> None:
        yes("decide " + rel, *release_words(rel))

    def plan_for(rel: str, version: str, **changes) -> str:
        r, name = read(rel), f"ops/releases/{version}/plan.json"
        subjects = read(r["candidate"]["path"])["subjects"]
        write(name, {"kind": "publication-plan", "version": 1, "product": "synth", "store_product_id": "ID-1", "product_version": r["product_version"],
                     "price": {"amount": "29.00", "currency": "USD"}, "release": {"path": rel, "candidate": r["candidate"]["sha256"], "basis": basis(r)},
                     "artifacts": [{"name": s["name"], "sha256": s["sha256"]} for s in subjects],
                     "copy": [{"path": "copy.md", "sha256": sha256_file(Path("copy.md"))}], "assets": [{"path": "cover.png", "sha256": sha256_file(Path("cover.png"))}],
                     "destinations": [{"id": "store", "kind": "store", "target": "https://store.example/synth", "action": "publish", "artifacts": ["mac", "win"],
                                       "copy": ["copy.md"], "assets": ["cover.png"], "undo": "unpublish; buyers keep their files"},
                                      {"id": "website", "kind": "website", "target": "https://example.invalid/synth", "action": "publish", "artifacts": [],
                                       "copy": ["copy.md"], "assets": [], "undo": "redeploy the previous page"},
                                      {"id": "newsletter", "kind": "newsletter", "target": "list", "action": "send", "artifacts": [], "copy": ["copy.md"],
                                       "assets": [], "undo": "impossible once sent"}],
                     "valid_until": LATER, **changes})
        return name

    def go(plan: str, dest: str, quote: str) -> tuple:
        return ("authorize", plan, "--destination", dest, "--observed", "not there yet", *OWNER, "--owner-quote", quote)

    def ends(rel: str, dest: str, result: str) -> tuple:
        return ("outcome", rel, "--destination", dest, "--result", result, "--observed", "seen", "--by", "agent")

    def publish(rel: str, plan: str, *dests: str) -> None:
        for d in dests:
            out = yes("review", "review", plan)
            verb = next(x["action"] for x in read(plan)["destinations"] if x["id"] == d).upper()
            yes("start " + d, *go(plan, d, f"CONFIRM {verb} {code_of(out, verb)} AT {d}"))
            yes("published " + d, *ends(rel, d, "published"))

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        try:
            os.chdir(base)
            at(T0)
            (base / "seed").mkdir()
            os.chdir(base / "seed")
            git("init", "-q", "-b", "main")
            gate = {"required": True, "waivable": True, "criterion": "as written"}
            write(".gitignore", "dist/\nops/releases/\n")
            write("evidence.txt", "log")
            write("copy.md", "Words")
            write("cover.png", "image")
            write("ops/gates.json", {"kind": "release-gates", "version": 1, "product": "synth", "gates": [
                {"id": "tests", "kind": "technical", **gate, "waivable": False}, {"id": "listening", "kind": "technical", **gate},
                {"id": "mac-signing", "kind": "signing", **gate, "subjects": ["mac"]}, {"id": "docs", "kind": "documentation", **gate, "required": False}]})
            git("add", "-A")
            git("commit", "-qm", "seed")

            # Digests: housekeeping's recipe, pinned, and what it must notice
            write("t/a", "x")
            os.chmod("t", 0o755)
            os.chmod("t/a", 0o644)
            os.symlink("a", "t/l")
            mode = f"{stat.S_IMODE(os.lstat('t/l').st_mode):o}"
            text = f"F a 644 {hashlib.sha256(b'x').hexdigest()}\nL l {mode} a\n"
            before = tree_digest(Path("t"))
            expect("tree digest: housekeeping's recipe", before == hashlib.sha256(text.encode()).hexdigest())
            os.chmod("t/a", 0o755)
            expect("tree digest: permission bits", tree_digest(Path("t")) != before)
            os.remove("t/l")
            os.remove("t/a")
            os.rmdir("t")

            # Manifests and build classes
            rel = candidate("1.0", "one")
            man = "ops/releases/1.0/manifest.json"
            yes("verify", "verify", man)
            no("a manifest is never overwritten", "never overwritten", "manifest", "--out", man, "--class", "audition", "--product", "synth", "--version", "1.0",
               "--subject", "mac=dist/1.0/mac.pkg", "--builder", "b", "--build-command", "c", "--configuration", "d", "--repository", "e", "--tool", "t")
            common = ("--product", "synth", "--version", "9", "--subject", "mac=dist/1.0/mac.pkg", "--builder", "b", "--build-command", "c", "--configuration", "d",
                      "--repository", "e", "--tool", "t")
            yes("an audition build", "manifest", "--out", "ops/releases/9/audition.json", "--class", "audition", *common)
            no("an audition never becomes a release", "unqualified", "open", "ops/releases/9/release.json", "--candidate", "ops/releases/9/audition.json")
            rc = ("manifest", "--out", "ops/releases/9/m.json", "--class", "release-candidate", *common)
            no("a candidate needs committed gates", "gates must be committed", *rc)
            write("ops/gates2.json", read("ops/gates.json"))
            no("a candidate needs a clean checkout", "clean checkout", *rc, "--gates", "ops/gates2.json")
            os.remove("ops/gates2.json")
            no("a build record needs its URL", "--record", *rc, "--gates", "ops/gates.json", "--commit", "HEAD", code=2)
            pinned = read("ops/gates.json")
            write("ops/gates.json", {**pinned, "gates": pinned["gates"][:1]})
            no("gates edited after the candidate's commit", "gates must be committed, unchanged", *rc, "--gates", "ops/gates.json", "--commit", "HEAD", "--record",
               "https://example.invalid/run/1")
            git("checkout", "-q", "ops/gates.json")
            yes("a candidate from a build record", *rc, "--gates", "ops/gates.json", "--commit", "HEAD", "--record", "https://example.invalid/run/1")
            no("demonstrated reproduction needs a comparison", "compared", "manifest", "--out", "ops/releases/9/r.json", "--class", "development", *common,
               "--reproduction", "demonstrated", "--evidence", "evidence.txt", code=2)
            no("home paths are refused", "home-directory", "manifest", "--out", "ops/releases/9/h.json", "--class", "development",
               *common[:-2], "--tool", "/Users/" + "someone/cc", code=2)
            os.symlink(base / "seed/dist/1.0/mac.pkg", "dist/link.pkg")
            no("a symlink is not an artifact", "plain path", "manifest", "--out", "ops/releases/9/s.json", "--class", "development", "--product", "p", "--version",
               "9", "--subject", "mac=dist/link.pkg", *common[6:], code=2)
            os.remove("dist/link.pkg")
            os.mkdir("dist/fifo")
            os.mkfifo("dist/fifo/pipe")
            got, _ = run("manifest", "--out", "ops/releases/9/f.json", "--class", "development", "--product", "p", "--version", "9", "--subject", "mac=dist/fifo", *common[6:])
            expect("a special file is unknown, not hashed", got == 1, got)
            os.remove("dist/fifo/pipe")
            os.rmdir("dist/fifo")
            no("the record belongs in its version's folder", "belongs in ops/releases/1.0/", "open", "ops/releases/8/release.json", "--candidate", man, code=2)

            # An unqualified candidate
            no("nothing run", "gate tests: not run", "check", rel)
            no("an unqualified candidate is not released", "gate tests: not run", "decide", rel, "--decision", "release", *OWNER, "--owner-quote", "Release it")
            no("a signing pass needs its facts", "without identity, timestamped", *passes(rel, "mac-signing"))
            no("an inferred pass is not a pass", "INFERRED", *[x if x != "OBSERVED" else "INFERRED" for x in passes(rel, "tests")])
            no("VERIFIED needs saved output", "saved output", "result", rel, "--gate", "tests", "--result", "pass", "--label", "VERIFIED", "--summary", "s", "--by", "a",
               "--evidence", "https://example.invalid/log")
            no("a pass needs evidence", "must not be empty", "result", rel, "--gate", "tests", "--result", "pass", "--label", "OBSERVED", "--summary", "s", "--by", "a", code=2)
            no("an unknown gate", "not one the candidate pinned", *passes(rel, "other"))
            for step in (passes(rel, "tests"), passes(rel, "listening"), passes(rel, "mac-signing", *SIGN)):
                yes("pass " + step[3], *step)
            expect("a signing result binds only its subject", [b["name"] for b in read(rel)["results"][-1]["subjects"]] == ["mac"])
            out = yes("qualified", "check", rel)
            expect("qualified authorizes nothing, and says so", "authorizes no publication" in out and "docs (not required): not run" in out, out)
            shutil_copy(base / "seed", base / "qualified")

            # Waivers: a failed gate, and what does not cover it
            def world(name: str, source: str = "qualified") -> None:
                shutil_copy(base / source, base / name)
                os.chdir(base / name)
            world("waivers")
            fails = ("result", rel, "--gate", "listening", "--result", "fail", "--label", "OBSERVED", "--summary", "harsh", "--by", "agent")
            yes("a failure is recorded", *fails)
            no("a failed gate", "listening: failed: harsh; no waiver", "check", rel)
            this = waive(rel, "gate:listening")
            no("a waiver needs the owner's words", "owner's words", *this[:-1], " ")
            other = this[-1].replace(T1, LATER)
            for label, quote in (("naming nothing", "Waive it"), ("naming no result", "Waive gate:listening"), ("a refusal", "Do not " + this[-1]), ("another end", other),
                                 ("a question", this[-1] + "?"), ("a condition", this[-1] + " if it is documented"), ("another gate", this[-1].replace("listening", "tests")),
                                 ("a release decision", this[-1].replace("waive gate:listening", "release 1.0")), ("part of a sentence", "You asked me to " + this[-1])):
                no(f"a waiver is not {label}", "whole statement", *this[:-1], quote)
            no("a longer waiver than the words", "whole statement", *this[:7], LATER, *this[8:])
            no("tests are not waivable", "not waivable", "waive", rel, "--target", "gate:tests", *this[4:])
            no("an unknown issue is not waived", "unknown", "waive", rel, "--target", "issue:none", *this[4:])
            no("a waiver ends at a moment", "not a UTC timestamp", *this[:7], "2030-01-31", *this[8:], code=2)
            no("a waiver ends in the future", "expired", *this[:7], T0, *this[8:])
            yes("a waiver", *this)
            expect("the waiver covers this failure", "WAIVED until" in yes("waived", "check", rel))
            decide(rel)
            yes("the same gate fails again", *[x if x != "harsh" else "harsher" for x in fails])
            no("a waiver does not cover a later failure", "covers another result", "check", rel)
            no("the decision does not cover it either", "other results", "review", plan_for(rel, "1.0"))
            no("the first waiver's words are not repeated for the later failure", "whole statement", *this)
            yes("a waiver of the later failure", *waive(rel, "gate:listening"))
            yes("waived again", "check", rel)
            at(T1)
            no("an expired waiver", "its waiver expired", "check", rel)
            at(T0)
            no("a run gate is not unrun", "its result stays", *[x if x != "fail" else "not-run" for x in fails])
            no("a pass after a failure needs a reason", "--reason", *passes(rel, "listening"))
            yes("with a reason", *passes(rel, "listening", "--reason", "the fix of the test rig"))
            expect("the failure stays visible", "pass after a recorded failure (the fix of the test rig)" in yes("passed", "check", rel))
            r = read(rel)
            r["results"] = [x for x in r["results"] if x["result"] != "pass" or x["gate"] != "listening"]
            r["waivers"] = [{**r["waivers"][-1], "candidate": "0" * 64}]
            write(rel, r)
            no("a waiver of another candidate", "another candidate", "check", rel)
            r["results"] = [x for x in r["results"] if x["gate"] != "listening"]
            r["waivers"] = [{**r["waivers"][-1], "candidate": r["candidate"]["sha256"]}]
            write(rel, r)
            no("a waiver of a failure does not cover a gate that was not run", "covers another result", "check", rel)
            r["waivers"] = []
            write(rel, r)
            yes("a gate not run can be waived", *waive(rel, "gate:listening"))
            yes("not run, waived", "check", rel)
            issue = ("issue", rel, "--id", "crash-on-load", "--type", "defect", "--severity", "blocker", "--status", "open", "--summary", "crashes", "--by", "a")
            yes("a blocker", *issue)
            no("a blocker stops", "crash-on-load (blocker)", "check", rel)
            yes("a waived blocker", *waive(rel, "issue:crash-on-load"))
            yes("waived blocker", "check", rel)
            named = [x if x != "crash-on-load" else "no-offline-stop" for x in issue]
            yes("a blocker whose name says no", *named)
            this = waive(rel, "issue:no-offline-stop")
            no("an addition to it", "whole statement", *this[:-1], this[-1] + ", but not yet")
            yes("its name is not a refusal", *this)
            yes("it changes", *issue[:-3], "crashes more often", *issue[-2:])
            no("and the waiver no longer covers it", "covers another result", "check", rel)
            yes("called minor", *issue[:7], "minor", *issue[8:])
            no("a blocker does not become minor by saying so", "crash-on-load (blocker)", "check", rel)
            resolved = (*issue[:9], "resolved", *issue[10:])
            no("nor resolved without evidence", "must not be empty", *resolved, code=2)
            write("other.txt", "not these bytes")
            yes("resolved", *resolved, "--evidence", "other.txt")
            yes("a limitation", *issue[:3], "offline", "--type", "limitation", "--severity", "minor", *issue[8:])
            out = yes("limitation", "check", rel)
            expect("what was resolved and what is limited are shown", "resolved: defect crash-on-load (blocker)" in out and "limitation offline" in out, out)
            write("other.txt", "edited")
            no("a resolution whose evidence changed", "evidence changed: other.txt", "check", rel)

            # What the owner is shown is part of the approval, even where nothing was recorded since
            world("two-waivers")
            yes("a failure", *fails)
            this = waive(rel, "gate:listening")
            yes("until one date", *this)
            yes("and until a later one", *this[:7], LATER, *this[8:-1], this[-1].replace(T1, LATER))
            decide(rel)
            plan = plan_for(rel, "1.0", valid_until="2030-03-01T00:00:00Z")
            c = code_of(yes("shown with one", "review", plan), STEP)
            at(T1)
            expect("shown with the other", code_of(yes("still qualified", "review", plan), STEP) not in (c, "0" * 12))
            at(T0)

            # Evidence, gates and candidate that change after a result
            world("changes")
            write("evidence.txt", "another log")
            no("changed evidence is not evidence", "evidence changed", "check", rel)
            write("evidence.txt", "log")
            yes("restored evidence", "check", rel)
            g = read("ops/gates.json")
            write("ops/gates.json", {**g, "gates": g["gates"][:1]})
            no("gates are pinned", "gates changed", "check", rel)
            git("checkout", "-q", "ops/gates.json")
            r = read(rel)
            r["results"][0]["subjects"][0]["sha256"] = "1" * 64
            write(rel, r)
            no("a result for other bytes", "other bytes", "check", rel)
            world("changes2")
            Path("dist/1.0/mac.pkg").write_text("stapled")
            no("changed bytes are another candidate", "changed: dist/1.0/mac.pkg", "check", rel)
            no("no pass for other bytes", "changed: dist/1.0/mac.pkg", *passes(rel, "tests"))
            no("no failure either", "changed: dist/1.0/mac.pkg", "result", rel, "--gate", "listening", "--result", "fail", "--label", "OBSERVED", "--summary", "s", "--by", "a")
            no("verify notices", "changed", "verify", man)
            os.remove("dist/1.0/mac.pkg")
            no("a missing artifact is unknown", "missing: dist/1.0/mac.pkg", "check", rel, code=1)
            no("and verify says so", "missing", "verify", man, code=1)

            # Decisions, preparation, and publication approval
            world("decided")
            this = release_words(rel)
            for label, quote in (("another state", "CONFIRM RELEASE 1.0 0123456789ab"), ("another version", this[-1].replace("1.0", "1.1")), ("an acknowledgment", "I saw " + this[-1]),
                                 ("a question", this[-1] + "?"), ("a condition", this[-1] + " once the manual is done"), ("a hypothetical", "Suppose I say " + this[-1]),
                                 ("a publication", this[-1].replace("RELEASE 1.0", "PUBLISH") + " AT store")):
                no(f"a release decision is not {label}", "whole statement", *this[:-1], quote)
            no("do-not-release needs a reason", "reason", "decide", rel, "--decision", "do-not-release", *OWNER, code=2)
            unchanged = Path(rel).read_bytes()
            yes("a new limitation", "issue", rel, "--id", "late", "--type", "limitation", "--severity", "minor", "--status", "open", "--summary", "s", "--by", "a")
            no("a release decision is not for a state that changed", "whole statement", *this)
            Path(rel).write_bytes(unchanged)
            yes("do-not-release is free", "decide", rel, "--decision", "do-not-release", *OWNER, "--reason", "not today")
            no("a release decision is not the words given before a stop", "whole statement", *this)
            no("it stops publication", "do-not-release", "review", plan_for(rel, "1.0"))
            decide(rel)
            plan = plan_for(rel, "1.0")
            saved = Path(rel).read_bytes()
            code = code_of(yes("a plan can be reviewed", "review", plan), STEP)
            expect("a review changes nothing", Path(rel).read_bytes() == saved)
            yes("the owner stops", "decide", rel, "--decision", "do-not-release", *OWNER, "--reason", "stop")
            decide(rel)
            expect("words given before a stop do not count after a new decision", code_of(yes("again", "review", plan), STEP) not in (code, "no-code"))
            Path(rel).write_bytes(saved)
            shutil_copy(base / "decided", base / "approved")
            os.chdir(base / "approved")
            no("preparation is not publication: no words", "needs the owner's words", "authorize", plan, "--destination", "store", "--observed", "o")
            line = f"CONFIRM PUBLISH {code} AT store"
            for label, quote in (("the decision's words", read(rel)["decisions"][-1]["approval"]["quote"]), ("go ahead", "Go ahead and publish everything"), ("the code alone", code),
                                 ("a review acknowledgment", f"I reviewed {code} for store"), ("an acknowledgment of the line", "Seen: " + line), ("a question", line + "?"),
                                 ("a question around it", f"Should I answer {line}"), ("a hypothetical", "If I say " + line + " then publish"), ("a condition", "If the tests pass, " + line),
                                 ("a later condition", line + " unless the page is broken"), ("a refusal", "Do not " + line), ("a plain instruction", f"Publish {code} at store"),
                                 ("two lines", line + " " + line), ("another separator", f"CONFIRM PUBLISH {code} AT store and website"), ("a quotation", f'"{line}"')):
                no(f"preparation is not publication: {label}", "not a confirmation", *go(plan, "store", quote))
            no("a mismatched destination", "do not confirm store", *go(plan, "store", f"CONFIRM PUBLISH {code} AT website"))
            no("a longer word is not the destination", "do not confirm store", *go(plan, "store", f"CONFIRM PUBLISH {code} AT store-eu"))
            no("an unknown destination beside it", "name a destination", *go(plan, "store", f"CONFIRM PUBLISH {code} AT store, elsewhere"))
            no("a destination with another verb beside it", "name a destination", *go(plan, "store", f"CONFIRM PUBLISH {code} AT store, newsletter"))
            for verb in ("UPDATE", "SEND", "CORRECT", "WITHDRAW", "RESTORE", "RELEASE"):
                no(f"{verb} is not PUBLISH", "this step is publish", *go(plan, "store", f"CONFIRM {verb} {code} AT store"))
            no("another code", "another plan or state", *go(plan, "store", "CONFIRM PUBLISH 0123456789ab AT store"))
            no("an unknown destination", "not a destination", *go(plan, "elsewhere", f"CONFIRM PUBLISH {code} AT elsewhere"))
            no("out of order", "store comes first", *go(plan, "website", f"CONFIRM PUBLISH {code} AT website"))
            expect("refusals record nothing", Path(rel).read_bytes() == saved)
            good = go(plan, "store", f"CONFIRM PUBLISH {code} AT store, website")

            def twin(label: str, reason: str, *argv: str) -> None:
                """Refused as it is now; the caller restores, and the same words are accepted at the end."""
                no(label, reason, *argv)
                expect(label + ": recorded nothing", Path(rel).read_bytes() == saved)
            for name in ("dist/1.0/win.pkg", "copy.md", "cover.png"):
                old = Path(name).read_text()
                write(name, old + "!")
                twin(f"changed after approval: {name}", f"changed: {name}", *good)
                write(name, old)
            original = read(plan)
            for key, value in (("price", {"amount": "19.00", "currency": "USD"}), ("store_product_id", "ID-2"), ("valid_until", T1)):
                write(plan, {**original, key: value})
                twin(f"the approved plan's {key} changed", "another plan or state", *good)
            for key, value in (("product", "other"), ("product_version", "1.1"), ("artifacts", [{**x, "sha256": "2" * 64} for x in original["artifacts"]]),
                               ("release", {**original["release"], "basis": "3" * 64}), ("assets", [])):
                write(plan, {**original, key: value})
                twin(f"a plan whose {key} is not the release's", "mismatch", *good)
            write(plan, {**original, "destinations": [{**d, "target": "https://elsewhere.invalid"} for d in original["destinations"]]})
            twin("a changed target", "another plan or state", *good)
            write(plan, {**original, "copy": [*original["copy"], {"path": "evidence.txt", "sha256": sha256_file(Path("evidence.txt"))}]})
            twin("an approved file that goes nowhere", "goes to no destination", *good)
            write(plan, {**original, "price": {"amount": "29", "currency": "USD"}})
            no("a price is exact", "price", *good, code=2)
            write(plan, json.dumps(original, indent=1))
            no("the same plan in other bytes is another plan", "another plan or state", *good)
            write(plan, original)
            at(LATER)
            twin("an expired plan", "expired", *good)
            at("2030-02-01T09:59:59Z")
            yes("the same words, one second earlier, with everything restored", *good)
            at(T0)
            event = read(rel)["events"][-1]
            expect("the start is recorded, with the words as history", event["event"] == "started" and event["approval"]["quote"] == good[-1] and event["code"] == code)
            no("a started destination is not started twice", "unreconciled", *good)
            no("nor anything else", "unreconciled", *go(plan, "website", good[-1]))

            # Partial failure
            no("a publication does not end as withdrawn", "does not end as", *ends(rel, "store", "withdrawn"))
            yes("published", *ends(rel, "store", "published"))
            no("an outcome is recorded once", "not started", *ends(rel, "store", "published"))
            no("a published destination is not published again", "already published", *good)
            yes("the same words cover the next destination they name", *go(plan, "website", good[-1]))
            no("a failure stops", "stopped: website is failed", *ends(rel, "website", "failed"))
            no("the rest is refused", "unreconciled: website is failed", *go(plan, "newsletter", f"CONFIRM PUBLISH {code} AT newsletter"))
            no("so is a retry", "unreconciled: website is failed", *go(plan, "website", good[-1]))
            rec = ("reconcile", rel, "--destination", "website", "--found", "not-published", "--observed", "404", "--by", "agent", "--evidence", "evidence.txt")
            no("nothing to reconcile elsewhere", "nothing to reconcile", *[x if x != "website" else "store" for x in rec])
            yes("reconciled", *rec)
            half = read(plan)
            write(plan, {**half, "destinations": [half["destinations"][0], {**half["destinations"][1], "target": "https://example.invalid/new"}, half["destinations"][2]]})
            yes("what was never published may go elsewhere", "review", plan)
            write(plan, half)
            no("words given before the failure do not count", "another plan or state", *go(plan, "website", good[-1]))
            again = code_of(yes("reviewed again", "review", plan), STEP)
            expect("the code changed", again != code)
            yes("asked again, started again", *go(plan, "website", f"CONFIRM PUBLISH {again} AT website"))
            no("an unknown outcome stops too", "stopped: website is unknown", *ends(rel, "website", "unknown"))
            yes("found published", *[x if x != "not-published" else "published" for x in rec])
            no("what was found published is not published again", "already published", *go(plan, "website", f"CONFIRM PUBLISH {code_of(run('review', plan)[1], STEP)} AT website"))
            publish(rel, plan, "newsletter")
            write(plan, {**read(plan), "price": {"amount": "25.00", "currency": "USD"}, "destinations": [{**d, "action": "update"} for d in original["destinations"][:2]]})
            paid = read(plan)
            write(plan, {**paid, "destinations": [{**d, "target": "https://elsewhere.invalid"} for d in paid["destinations"]]})
            no("an update somewhere else", "was published at", "review", plan)
            write(plan, paid)
            new = code_of(yes("a price change is a new plan", "review", plan), STEP)
            no("not covered by any earlier approval", "another plan or state", *go(plan, "store", f"CONFIRM UPDATE {again} AT store"))
            no("updates in order too", "store comes first", *go(plan, "website", f"CONFIRM UPDATE {new} AT website"))
            yes("an approved update", *go(plan, "store", f"CONFIRM UPDATE {new} AT store"))
            yes("updated", *ends(rel, "store", "published"))
            no("an update is not started twice", "already published", *go(plan, "store", f"CONFIRM UPDATE {new} AT store"))
            yes("an update of what reconciliation found published", *go(plan, "website", f"CONFIRM UPDATE {new} AT website"))
            yes("updated there", *ends(rel, "website", "published"))

            # Partial publication: a public page without its files
            world("partial", "decided")
            plan = plan_for(rel, "1.0")
            first = code_of(yes("review", "review", plan), STEP)
            yes("started", *go(plan, "store", f"CONFIRM PUBLISH {first} AT store, website"))
            no("a partial outcome stops", "stopped: store is partial", *ends(rel, "store", "partial"))
            kept = read(rel)["events"]

            def found(what: str, *more: str) -> tuple:
                return ("reconcile", rel, "--destination", "store", "--found", what, "--observed", "page public, win.pkg missing", "--by", "agent", *more)
            for what in ("unverified", "unknown", "partial"):
                no(f"{what} is recorded and resolves nothing", f"not resolved: store is {what}", *found(what))
                no(f"{what} blocks the rest", f"unreconciled: store is {what}", *go(plan, "website", f"CONFIRM PUBLISH {first} AT store, website"))
                no(f"{what} blocks a retry", f"unreconciled: store is {what}", *go(plan, "store", f"CONFIRM PUBLISH {first} AT store, website"))
            for what in ("published", "not-published", "withdrawn"):
                no(f"{what} needs evidence", "must not be empty", *found(what), code=2)
            expect("every observation is kept", read(rel)["events"][:len(kept)] == kept and [e.get("found") for e in read(rel)["events"]] ==
                   [None, None, "unverified", "unknown", "partial"], read(rel)["events"])
            shutil_copy(base / "partial", base / "partial-later")
            fix, store = "ops/releases/1.0/correction.json", {**read(plan)["destinations"][0], "action": "correct"}
            write(fix, {**read(plan), "destinations": [store, read(plan)["destinations"][1]]})
            no("a correction does nothing else", "a plan of its own", "review", fix)
            write(fix, {**read(plan), "destinations": [store, {**read(plan)["destinations"][1], "action": "correct"}]})
            no("not two corrections", "a plan of its own", "review", fix)
            write(fix, {**read(plan), "assets": [], "destinations": [{**read(plan)["destinations"][1], "artifacts": ["mac", "win"], "action": "correct"}]})
            no("not what was not found partial", "website is None", "review", fix)
            write(fix, {**read(plan), "destinations": [{**store, "target": "https://elsewhere.invalid"}]})
            no("not somewhere else", "was published at", "review", fix)
            write(fix, {**read(plan), "destinations": [store]})
            saved = Path(rel).read_bytes()
            second = code_of(yes("a recovery proposal", "review", fix), "CORRECT")
            no("a proposal is not a decision", "needs the owner's words", "authorize", fix, "--destination", "store", "--observed", "o")
            no("the first approval is not for it", "another plan or state", *go(fix, "store", f"CONFIRM CORRECT {first} AT store"))
            no("nor another verb", "this step is correct", *go(fix, "store", f"CONFIRM PUBLISH {second} AT store"))
            expect("nothing was started", Path(rel).read_bytes() == saved)
            r = read(rel)
            write(rel, {**r, "events": [*r["events"], {**r["events"][0], "destination": "website"}]})
            no("anything else unresolved blocks a correction", "unreconciled: website is started", "review", fix)
            Path(rel).write_bytes(saved)
            next_ = candidate("1.1", "next")
            for step in (passes(next_, "tests"), passes(next_, "listening"), passes(next_, "mac-signing", *SIGN)):
                yes("1.1 " + step[3], *step)
            decide(next_)
            no("another release does not publish over it", "unreconciled: store is partial in ops/releases/1.0", "review", plan_for(next_, "1.1"))
            yes("the owner's own confirmation", *go(fix, "store", f"CONFIRM CORRECT {second} AT store"))
            no("its outcome is not known", "stopped: store is unknown", *ends(rel, "store", "unknown"))
            no("so it is not repeated", "unreconciled: store is unknown", *go(fix, "store", f"CONFIRM CORRECT {second} AT store"))
            no("still being checked", "not resolved", *found("unverified"))
            yes("verified", *found("published", "--evidence", "evidence.txt"))
            no("nothing partial is left to correct", "store is published", "review", fix)
            no("the first approval does not continue", "another plan or state", *go(plan, "website", f"CONFIRM PUBLISH {first} AT store, website"))
            third = code_of(yes("reviewed again", "review", plan), STEP)
            no("the corrected store is not published again", "already published", *go(plan, "store", f"CONFIRM PUBLISH {third} AT store"))
            yes("the plan continues, confirmed again", *go(plan, "website", f"CONFIRM PUBLISH {third} AT website"))
            expect("the whole history is there", [e.get("found", e["event"]) for e in read(rel)["events"]] ==
                   ["started", "partial", "unverified", "unknown", "partial", "started", "unknown", "unverified", "published", "started"])
            os.chdir(base / "partial-later")
            away = {"kind": "rollback-plan", "version": 1, "product": "synth", "store_product_id": "ID-1", "withdraws": {
                "path": rel, "version_label": "1.0", "candidate": read(rel)["candidate"]["sha256"]}, "target": None, "destinations": [
                    {"id": "store", "target": "https://store.example/synth", "action": "withdraw"}], "reason": "r", "compatibility": "c",
                "cannot_undo": ["x"], "recovery": ["y"], "valid_until": LATER}
            write("ops/releases/1.0/away.json", away)
            c = code_of(yes("a partial page can be withdrawn instead", "review", "ops/releases/1.0/away.json"), "WITHDRAW")
            yes("confirmed", *go("ops/releases/1.0/away.json", "store", f"CONFIRM WITHDRAW {c} AT store"))
            no("a partial withdrawal", "stopped: store is partial", *ends(rel, "store", "partial"))
            write(fix, {**read(plan), "destinations": [store]})
            no("is not corrected by publishing", "a plan of its own", "review", fix)
            c = code_of(yes("the withdrawal can be confirmed again", "review", "ops/releases/1.0/away.json"), "WITHDRAW")
            yes("confirmed again", *go("ops/releases/1.0/away.json", "store", f"CONFIRM WITHDRAW {c} AT store"))
            yes("withdrawn", *ends(rel, "store", "withdrawn"))

            # Several sessions at once: each is between its checks and its record when the other comes
            def together(label: str, expected: list, *commands: tuple) -> None:
                barrier, real, codes = threading.Barrier(len(commands), timeout=0.3), globals()["confirmed_step"], []

                def slow(*args) -> None:
                    real(*args)
                    with contextlib.suppress(threading.BrokenBarrierError):
                        barrier.wait()
                globals()["confirmed_step"] = slow
                try:
                    threads = [threading.Thread(target=lambda c=c: codes.append(main(list(c)))) for c in commands]
                    with contextlib.redirect_stdout(io.StringIO()):
                        for x in threads:
                            x.start()
                        for x in threads:
                            x.join()
                finally:
                    globals()["confirmed_step"] = real
                expect(label, sorted(codes) == expected, codes)

            def started(plan_: str) -> tuple:
                return go(plan_, "store", f"CONFIRM PUBLISH {code_of(yes('review', 'review', plan_), STEP)} AT store")

            def rival(version: str, product_version: str, **changes) -> str:
                r = candidate(version, version, "--product-version", product_version)
                for step in (passes(r, "tests"), passes(r, "listening"), passes(r, "mac-signing", *SIGN)):
                    yes(version + step[3], *step)
                decide(r)
                name = plan_for(r, version)
                write(name, {**read(name), "destinations": [{**read(name)["destinations"][0], "artifacts": ["mac", "win"], **changes}]})
                return name
            world("race1", "decided")
            go1 = started(plan_for(rel, "1.0"))
            together("one record, two sessions", [0, 3], go1, go1)
            world("race2", "decided")
            together("two candidates of one product version", [0, 3], started(plan_for(rel, "1.0")), started(rival("1.0-rc.2", "1.0")))
            world("processes", "decided")
            jobs = [subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), *argv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    for argv in 2 * [started(plan_for(rel, "1.0")), started(rival("1.0-rc.2", "1.0"))]]
            codes = sorted((j.communicate()[0], j.returncode)[1] for j in jobs)
            starts = [e for r in (rel, "ops/releases/1.0-rc.2/release.json") for e in read(r)["events"]]
            expect("four processes, two candidates of one product version, one start", codes == [0, 3, 3, 3] and len(starts) == 1, (codes, len(starts)))
            world("race3", "decided")
            together("two versions at one address, under two ids", [0, 3], started(plan_for(rel, "1.0")),
                     [x if x != "store" else "shop" for x in started(rival("1.1", "1.1", id="shop", target="https://store.example/Synth/"))[:4]] +
                     ["--observed", "o", *OWNER, "--owner-quote", f"CONFIRM PUBLISH {code_of(run('review', 'ops/releases/1.1/plan.json')[1], STEP)} AT shop"])
            world("race4", "decided")
            together("two versions at two addresses", [0, 0], started(plan_for(rel, "1.0")),
                     [x if x != "store" else "shop" for x in started(rival("1.1", "1.1", id="shop", target="https://other.example/synth"))[:4]] +
                     ["--observed", "o", *OWNER, "--owner-quote", f"CONFIRM PUBLISH {code_of(run('review', 'ops/releases/1.1/plan.json')[1], STEP)} AT shop"])
            world("race5", "decided")
            publish(rel, plan_for(rel, "1.0"), "store")
            write("ops/releases/1.0/away.json", away)
            c = code_of(yes("review", "review", "ops/releases/1.0/away.json"), "WITHDRAW")
            together("a withdrawal and a publication at one address", [0, 3], go("ops/releases/1.0/away.json", "store", f"CONFIRM WITHDRAW {c} AT store"),
                     started(rival("1.1", "1.1")))

            # The plan names another record when the lock is taken; records outside their structure
            world("swap", "decided")
            plan = plan_for(rel, "1.0")
            other = rival("1.1", "1.1")
            argv, real_lock, before = started(plan), Repo.lock, [Path(x).read_bytes() for x in (rel, "ops/releases/1.1/release.json")]

            @contextlib.contextmanager
            def swapped(self):
                write(plan, Path(other).read_text())
                with real_lock(self):
                    yield
            Repo.lock = swapped
            try:
                no("a plan that names another record by the time of the lock", "another plan or state", *argv)
            finally:
                Repo.lock = real_lock
            expect("neither record was started", before == [Path(x).read_bytes() for x in (rel, "ops/releases/1.1/release.json")])
            for outside in ("elsewhere/1.0/release.json", "ops/releases/release.json", "ops/releases/a/1.0/release.json", "ops/releases/1.0/release.txt", "release.json"):
                write(outside, read(rel))
                no(f"{outside} is not checked", "belongs in ops/releases", "check", outside, code=2)
                write("ops/plan.json", {**read(plan_for(rel, "1.0")), "release": {**read(plan)["release"], "path": outside}})
                no(f"{outside} is not published from", "belongs in ops/releases", *go("ops/plan.json", "store", "CONFIRM PUBLISH 0123456789ab AT store"), code=2)
                write("ops/back.json", {**away, "target": {**away["withdraws"], "path": outside}})
                no(f"{outside} is no rollback target", "belongs in ops/releases", "review", "ops/back.json", code=2)
                os.remove(outside)
            no("nor opened elsewhere", "belongs in ops/releases/1.0/", "open", "elsewhere/1.0/release.json", "--candidate", man, code=2)
            write("ops/releases/old/deep/release.json", {**read(rel), "version_label": "1.0-rc.7", "events": [
                {"destination": "web", "event": "published", "at": T0, "by": "a", "observed": "o"}]})
            no("a record deeper in the folder still counts", "another candidate of 1.0", "review", plan)

            # Rollback and withdrawal
            os.chdir(base / "qualified")
            decide(rel)
            publish(rel, plan_for(rel, "1.0"), "store", "website")
            two = candidate("2.0", "two")
            for step in (passes(two, "tests"), passes(two, "listening"), passes(two, "mac-signing", *SIGN)):
                yes("2.0 " + step[3], *step)
            decide(two)
            publish(two, plan_for(two, "2.0"), "store", "website")
            back, name = {"kind": "rollback-plan", "version": 1, "product": "synth", "store_product_id": "ID-1",
                          "withdraws": {"path": two, "version_label": "2.0", "candidate": read(two)["candidate"]["sha256"]},
                          "target": {"path": rel, "version_label": "1.0", "candidate": read(rel)["candidate"]["sha256"]},
                          "destinations": [{"id": "store", "target": "https://store.example/synth", "action": "restore"}], "reason": "crash",
                          "compatibility": "2.0 presets do not open in 1.0", "cannot_undo": ["downloads already made"], "recovery": ["publish 2.0.1"],
                          "valid_until": LATER}, "ops/releases/2.0/rollback.json"
            write(name, back)
            saved = Path(two).read_bytes()
            out = yes("a valid rollback", "review", name)
            expect("it says what cannot be undone", "CANNOT BE UNDONE: downloads already made" in out)
            c = code_of(out, STEP)

            # The approval covers the target as it is now
            def variant(label: str, *steps: tuple) -> tuple[str, str]:
                """In a copy: the target changes after the review, and is decided again. The old words, and the new."""
                shutil_copy(base / "qualified", base / label)
                os.chdir(base / label)
                for step in steps:
                    yes(f"{label}: {step[0]}", *step)
                decide(rel)
                no(f"{label}: the old confirmation", "another plan or state", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
                shown = yes(f"{label}: still a valid target", "review", name)
                new = code_of(shown, "RESTORE")
                yes(f"{label}: confirmed again", *go(name, "store", f"CONFIRM RESTORE {new} AT store"))
                os.chdir(base / "qualified")
                return shown, new
            variant("decided-again", ("decide", rel, "--decision", "do-not-release", *OWNER, "--reason", "r"))
            shown, _ = variant("new-issue", ("issue", rel, "--id", "noise", "--type", "defect", "--severity", "major", "--status", "open", "--summary", "hiss", "--by", "a"))
            expect("the target's issues are shown", "target defect noise (major): hiss" in shown, shown)
            shown, _ = variant("new-result", passes(rel, "listening", "--reason", "again"))
            shutil_copy(base / "qualified", base / "new-waiver")
            os.chdir(base / "new-waiver")
            yes("the target fails a gate", "result", rel, "--gate", "listening", "--result", "fail", "--label", "OBSERVED", "--summary", "harsh", "--by", "agent")
            no("so it is no target", "target unqualified", "review", name)
            yes("it is waived", *waive(rel, "gate:listening"))
            decide(rel)
            no("the confirmation before the waiver", "another plan or state", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
            waived = yes("the waiver is shown", "review", name)
            expect("the waiver is part of what is approved", "target gate listening: WAIVED until" in waived, waived)
            at(T1)
            no("an expired waiver of the target", "target unqualified", *go(name, "store", f"CONFIRM RESTORE {code_of(waived, 'RESTORE')} AT store"))
            at(T0)
            os.chdir(base / "qualified")
            for key, value in (("target", "https://store.example/other"), ("store_product_id", "ID-9")):
                r = read(rel)
                write(rel, {**r, "events": [{**e, key: value} if e["event"] == "started" else e for e in r["events"]]})
                no(f"the target's store is another: {key}", "the target's store was published at", "review", name)
                write(rel, r)
            shutil_copy(base / "qualified", base / "superseded")
            os.chdir(base / "superseded")
            at("2030-01-01T11:00:00Z")
            newer = rival("3.0", "3.0")
            publish("ops/releases/3.0/release.json", newer, "store")
            no("something newer is at that address", "ops/releases/3.0/release.json was published at store's address later", "review", name)
            at(T0)
            os.chdir(base / "qualified")

            def bad(label: str, reason: str, code: int = 3, **change_) -> None:
                write(name, {**back, **change_})
                no(label, reason, "review", name, code=code)
            bad("a target that is another candidate", "not the one named", target={**back["target"], "candidate": "4" * 64})
            bad("a target with another label", "not the one named", target={**back["target"], "version_label": "0.9"})
            bad("a missing target", "missing", 1, target={**back["target"], "path": "ops/releases/0.9/release.json"})
            bad("the withdrawn release as its own target", "itself", target=back["withdraws"])
            bad("a withdrawn release that is another", "withdrawn release is not", withdraws={**back["withdraws"], "candidate": "5" * 64})
            bad("a restore without a target", "restores nothing", target=None)
            bad("nothing published there", "nothing is published at newsletter", destinations=[{**back["destinations"][0], "id": "newsletter"}])
            bad("the same name, elsewhere", "was published at", destinations=[{**back["destinations"][0], "target": "https://elsewhere.invalid"}])
            bad("the same address, another store product", "was published at", store_product_id="ID-2")
            bad("no statement of what cannot be undone", "cannot_undo", 2, cannot_undo=[])
            bad("no recovery", "recovery", 2, recovery=[])
            bad("an expired rollback", "expired", valid_until=T0)
            write(name, back)
            write("ops/releases/1.0/copy.json", read(rel))
            no("two records of the same version", "ambiguous", "review", name)
            write("ops/releases/1.0/copy.json", "{")
            no("an unreadable neighbour", "may be hidden", "review", name, code=1)
            write("ops/releases/1.0/copy.json", {**read(rel), "version_label": "1.0-rc.9"})
            no("two published records of the same product version", "ambiguous", "review", name)
            write("ops/releases/1.0/copy.json", {**read(rel), "version_label": "1.0-rc.9", "events": []})
            yes("a candidate that was never published is not ambiguous", "review", name)
            write("ops/releases/1.0/copy.json", {**read(rel), "events": []})
            no("another record with the same label is", "ambiguous", "review", name)
            write("ops/releases/1.0/copy.json", {**read(rel), "version_label": "1.0-rc.9", "events": []})
            os.remove("ops/releases/1.0/copy.json")
            old = Path("dist/1.0/mac.pkg").read_text()
            write("dist/1.0/mac.pkg", "rebuilt")
            no("a target whose bytes changed", "target artifact changed", "review", name)
            os.remove("dist/1.0/mac.pkg")
            no("a target whose bytes are gone", "target artifact missing", "review", name, code=1)
            write("dist/1.0/mac.pkg", old)
            target = read(rel)
            for label, reason, altered in (
                    ("a target never published there", "was not published at store", {**target, "events": []}),
                    ("a target that is unsettled there", "unreconciled", {**target, "events": [*target["events"], {**target["events"][0]}]}),
                    ("a target that is unsettled anywhere", "target unreconciled: newsletter",
                     {**target, "events": [*target["events"], {**target["events"][0], "destination": "newsletter", "target": "list"}]}),
                    ("a target decided against", "do-not-release", {**target, "decisions": [{"decision": "do-not-release", "basis": "6" * 64, "at": T0, "by": "o", "reason": "r"}]})):
                write(rel, altered)
                no(label, reason, "review", name)
            write(rel, target)
            no("R3 needs words", "needs the owner's words", "authorize", name, "--destination", "store", "--observed", "o")
            no("the publication's words are not a rollback's", "this step is restore", *go(name, "store", read(two)["events"][0]["approval"]["quote"]))
            expect("no refusal recorded anything", Path(two).read_bytes() == saved)
            yes("a confirmed rollback", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
            event = read(two)["events"][-1]
            expect("R3 is recorded as a confirmation, never as a reference", "approval" not in event and event["confirmation"]["quote"].startswith("CONFIRM RESTORE"))
            no("a rollback does not end as published", "does not end as", *ends(two, "store", "published"))
            no("a failed rollback stops", "stopped", *ends(two, "store", "failed"))
            no("and is not retried", "unreconciled", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
            yes("still published", "reconcile", two, "--destination", "store", "--found", "published", "--observed", "still there", "--by", "agent", "--evidence", "evidence.txt")
            no("with the earlier words", "another plan or state", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
            c = code_of(yes("review", "review", name), STEP)
            yes("confirmed again", *go(name, "store", f"CONFIRM RESTORE {c} AT store"))
            yes("withdrawn", *ends(two, "store", "withdrawn"))
            no("a withdrawn release is not published again", "withdrawn at store",
               *go("ops/releases/2.0/plan.json", "store", f"CONFIRM PUBLISH {code_of(yes('review', 'review', 'ops/releases/2.0/plan.json'), 'approval')} AT store"))
            no("nor withdrawn twice", "nothing is left", "review", name)
            write(name, {**back, "recovery": ["another plan"]})
            no("nor by another plan", "nothing is published at store", "review", name)
            write(name, {**back, "target": None, "destinations": [{"id": "website", "target": "https://example.invalid/synth", "action": "withdraw"}]})
            yes("a withdrawal needs no target", "review", name)
            publish(rel, plan_for(rel, "1.0"), "newsletter")
            both = {**back, "withdraws": back["target"], "target": None, "destinations": [
                {"id": "website", "target": "https://example.invalid/synth", "action": "withdraw"}, {"id": "newsletter", "target": "list", "action": "withdraw"}]}
            write("ops/releases/1.0/rollback.json", both)
            first = code_of(yes("two destinations", "review", "ops/releases/1.0/rollback.json"), STEP)
            no("a rollback in order", "website comes first", *go("ops/releases/1.0/rollback.json", "newsletter", f"CONFIRM WITHDRAW {first} AT newsletter"))
            yes("the first", *go("ops/releases/1.0/rollback.json", "website", f"CONFIRM WITHDRAW {first} AT website, newsletter"))
            yes("withdrawn there", *ends(rel, "website", "withdrawn"))
            no("each withdrawal is confirmed", "another plan or state", *go("ops/releases/1.0/rollback.json", "newsletter", f"CONFIRM WITHDRAW {first} AT website, newsletter"))
            first = code_of(yes("one left", "review", "ops/releases/1.0/rollback.json"), STEP)
            yes("the second", *go("ops/releases/1.0/rollback.json", "newsletter", f"CONFIRM WITHDRAW {first} AT newsletter"))
            yes("withdrawn too", *ends(rel, "newsletter", "withdrawn"))
            no("the first is not withdrawn again", "nothing is left", *go("ops/releases/1.0/rollback.json", "website", f"CONFIRM WITHDRAW {first} AT website"))

            # Two candidates of one product version
            three = candidate("2.0-rc.2", "two again", "--product-version", "2.0")
            for step in (passes(three, "tests"), passes(three, "listening"), passes(three, "mac-signing", *SIGN)):
                yes("2.0-rc.2 " + step[3], *step)
            decide(three)
            no("other bytes under a published version", "another candidate of 2.0", "review", plan_for(three, "2.0-rc.2"))
            hidden = Path(two).read_bytes()
            write(two, {**read(two), "events": []})
            yes("when the other was never published", "review", plan_for(three, "2.0-rc.2"))
            write(two, {**read(two), "product_version": "2.5", "events": [read(rel)["events"][0]]})
            no("a destination another release left unsettled", "unreconciled: store is started in ops/releases/2.0", "review", plan_for(three, "2.0-rc.2"))
            write("ops/releases/2.0/tests.json", {"results": [1, 2]})
            write("ops/releases/2.0/list.json", [])
            write(two, {**read(two), "events": []})
            yes("other JSON beside the records is ignored", "review", plan_for(three, "2.0-rc.2"))
            Path(two).write_bytes(hidden)

            # Records
            write("ops/releases/1.0/bad.json", '{"kind": "release", "kind": "release"}')
            no("a duplicate key", "duplicate key", "check", "ops/releases/1.0/bad.json", code=2)
            no("the wrong kind", "expected release", "check", "ops/releases/1.0/manifest.json", code=2)
            os.symlink("1.0", "ops/releases/link")
            for alias, reason in (("ops/releases/link/release.json", "plain path"), ("ops/releases/1.0/../1.0/release.json", "belongs in"),
                                  ("ops/releases/1.0/./release.json", "belongs in"), (str(base / "qualified" / rel), "belongs in")):
                write("ops/plan.json", {**read(plan_for(rel, "1.0")), "release": {**read("ops/releases/1.0/plan.json")["release"], "path": alias}})
                no(f"a record by another name: {alias.replace(str(base), '')}", reason, "review", "ops/plan.json", code=2)
            os.remove("ops/releases/link")
            no("outside the repository", "outside", "check", "../x.json", code=2)
        finally:
            globals()["now"] = clock
            os.chdir(here)
    return failures


def shutil_copy(source: Path, target: Path) -> None:
    import shutil
    shutil.copytree(source, target, symlinks=True)


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main())
