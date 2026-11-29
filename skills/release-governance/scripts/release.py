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
    release.py outcome RELEASE --destination ID --result published|failed|unknown|withdrawn --observed TEXT --by AGENT
    release.py reconcile RELEASE --destination ID --found published|not-published|withdrawn --observed TEXT --by AGENT
    release.py --self-test
Exit: 0 yes; 1 unknown (something could not be established); 2 usage or an invalid record; 3 no, with the reasons.

It never builds, signs, uploads, publishes, withdraws or deletes anything. `authorize` answers whether one step of a
publication or rollback plan may start now, and records that it started, so that it is not started twice. Preparing,
qualifying and deciding never authorize publication: only the owner's words, given to that `authorize` command, with
the approval code of the exact plan and state, do. Words are recorded as history and never counted again; standing
references are not counted. A quotation, an observation and an evidence label are the recorder's: the tool cannot verify them.
PLAN is a publication-plan or a rollback-plan (references/records.md). Paths are relative to the repository's root.
Standard library only.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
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
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
FACTS = {"signing": ("identity", "timestamped"), "notarization": ("submission", "stapled"), "installer": ("platform", "environment")}
PRIVATE = re.compile(r"(?:/Users/|/home/|\\Users\\)[^\s/\\\"']+|PRIVATE KEY-----")
NEGATION = re.compile(r"\b(?:not|never|no|wait|hold|stop|cannot|dont|cant)\b|n[^\w\s]t\b", re.I)
UNSETTLED = ("started", "failed", "unknown")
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
        top = self.run(start, "rev-parse", "--show-toplevel")
        if top is None:
            raise Stop(2, "not in a git repository")
        self.root = Path(top.strip()).resolve()

    @staticmethod
    def run(where: Path, *args: str) -> str | None:
        try:
            r = subprocess.run(["git", "--no-optional-locks", "-C", str(where), *args], capture_output=True, timeout=60)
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

    @contextlib.contextmanager
    def lock(self, rel: str):
        """Exclusive, on the record's own directory: no lock file to leave behind."""
        fd = os.open(self.path(rel).parent, os.O_RDONLY)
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
                stops.append(f"unqualified: gate {g['id']}: {why}; " + (f"{no} (waiver code {covered_by(rel, 'gate:' + g['id'])[:12]})" if g["waivable"]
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
                stops.append(f"unqualified: {text}; {no} (waiver code {covered_by(rel, 'issue:' + ident)[:12]})")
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


def approval_code(plan_sha: str, rel: dict) -> str:
    """What the owner's words must contain: this plan, this state, every decision and every setback so far."""
    setbacks = [e for e in rel["events"] if e["event"] not in ("started", "published")]
    return dig([plan_sha, basis(rel), rel["decisions"], setbacks])[:12]


def moved(rel: dict, dest: dict) -> list[str]:
    """A destination that was published somewhere else under the same name."""
    if destination_state(rel, dest["id"]) in (None, "not-published"):
        return []
    was = [e["target"] for e in rel["events"] if e["destination"] == dest["id"] and e["event"] == "started" and e["plan_kind"] == "publication-plan"]
    return [f"mismatch: {dest['id']} was published at {was[-1]}, not {dest['target']}"] if was and was[-1] != dest["target"] else []


def started_by(rel: dict, ident: str) -> str | None:
    """The plan of this destination's last start."""
    return next((e["plan"] for e in reversed(rel["events"]) if e["destination"] == ident and e["event"] == "started"), None)


def refuse(stops: list[str]) -> None:
    """Every reason; unknown (1) only when nothing else is wrong."""
    if stops:
        raise Stop(1 if all(re.search(r"^unknown:|(?:^| )(?:missing|unreadable): ", s) for s in stops) else 3, *stops)


def unsettled(rel: dict) -> list[str]:
    states = {d: destination_state(rel, d) for d in dict.fromkeys(e["destination"] for e in rel["events"])}
    return [f"unreconciled: {d} is {s}" for d, s in states.items() if s in UNSETTLED]


def review(repo: Repo, plan: dict, plan_sha: str, at: str) -> dict:
    """What stops the plan now, and what the owner would be approving. Changes nothing."""
    stops = ["expired: the plan was valid until " + plan["valid_until"]] if past(plan["valid_until"], at) else []
    where = plan["release"]["path"] if plan["kind"] == "publication-plan" else plan["withdraws"]["path"]
    rel, _ = repo.load(where, "release")
    if rel["product"] != plan["product"]:
        stops.append("mismatch: the plan names another product than the release")
    more, notes = (publication if plan["kind"] == "publication-plan" else rollback)(repo, plan, plan_sha, rel, at)
    return {"stops": stops + more + unsettled(rel), "notes": notes, "release": rel, "path": where, "code": approval_code(plan_sha, rel)}


def publication(repo: Repo, plan: dict, plan_sha: str, rel: dict, at: str) -> tuple[list[str], list[str]]:
    stops, notes, man = evaluate(repo, rel, at)
    stops += [f"unqualified: {p}" for p in [decision_problem(rel)] if p]
    ref = plan["release"]
    if (plan["product_version"], ref["candidate"], ref["basis"]) != (rel["product_version"], rel["candidate"]["sha256"], basis(rel)):
        stops.append("mismatch: the plan is for another version, candidate or decision")
    others, unread = neighbours(repo, ref["path"])
    stops += unread + [f"mismatch: {name} is another candidate of {rel['product_version']}, and was already published or started" for name, o in others
                       if (o["product"], o["product_version"]) == (rel["product"], rel["product_version"]) and exposed(o)]
    stops += [f"unreconciled: {d['id']} is {destination_state(o, d['id'])} in {name}" for name, o in others for d in plan["destinations"]
              if o["product"] == rel["product"] and destination_state(o, d["id"]) in UNSETTLED]
    subjects = {s["name"]: s for s in man.get("subjects", [])}
    for a in plan["artifacts"]:
        s = subjects.get(a["name"])
        if s is None or s["sha256"] != a["sha256"]:
            stops.append(f"mismatch: artifact {a['name']} is not the candidate's")
        elif s["type"] != "file":
            stops.append(f"unqualified: artifact {a['name']} is a directory; publish its package")
    stops += [f"plan file {p}" for p in map(repo.state, plan["copy"] + plan["assets"]) if p]
    stops += [p for d in plan["destinations"] for p in moved(rel, d)]
    named = {"artifacts": {a["name"] for a in plan["artifacts"]}, "copy": {c["path"] for c in plan["copy"]}, "assets": {c["path"] for c in plan["assets"]}}
    for key, listed in named.items():
        used = {n for d in plan["destinations"] for n in d[key]}
        stops += [f"mismatch: {key} {n} is used and not approved" for n in sorted(used - listed)]
        stops += [f"mismatch: {key} {n} goes to no destination" for n in sorted(listed - used)]
    return stops, notes + [f"{d['id']}: {d['action']} to {d['target']}; undo: {d['undo']}" for d in plan["destinations"]]


def exposed(rel: dict) -> list[str]:
    """Destinations where something of this release is, was, or may be."""
    return [d for d in dict.fromkeys(e["destination"] for e in rel["events"]) if destination_state(rel, d) != "not-published"]


def neighbours(repo: Repo, path: str) -> tuple[list[tuple[str, dict]], list[str]]:
    """The other release records of the same folder tree, and what could not be read there."""
    found, unread, base = [], [], repo.path(path).parent.parent
    if base != repo.root and repo.root not in base.parents:
        raise Stop(2, f"{path}: a release record belongs in a folder of its own")
    for p in sorted(base.glob("*/*.json")):
        name = p.relative_to(repo.root).as_posix()
        try:
            record = records().strict_json(p.read_text(encoding="utf-8"))
            if name != path and isinstance(record, dict) and record.get("kind") == "release":
                found.append((name, repo.load(name, "release")[0]))
        except (Stop, OSError, ValueError) as e:
            unread.append(f"unknown: {name} cannot be read, so another release may be hidden there ({e})")
    return found, unread


def rollback(repo: Repo, plan: dict, plan_sha: str, rel: dict, at: str) -> tuple[list[str], list[str]]:
    ref, target, stops = plan["withdraws"], plan["target"], []
    if (ref["version_label"], ref["candidate"]) != (rel["version_label"], rel["candidate"]["sha256"]):
        stops.append("invalid: the withdrawn release is not the one named")
    done = [d["id"] for d in plan["destinations"] if destination_state(rel, d["id"]) == "withdrawn" and started_by(rel, d["id"]) == plan_sha]
    if len(done) == len(plan["destinations"]):
        stops.append("invalid: nothing is left of this plan")
    for d in plan["destinations"]:
        stops += moved(rel, d)
        if d["id"] not in done and destination_state(rel, d["id"]) in (None, "not-published", "withdrawn"):
            stops.append(f"invalid: nothing is published at {d['id']}")
        if d["action"] == "restore" and target is None:
            stops.append(f"invalid: {d['id']} restores nothing: no target")
    if target is not None:
        other, _ = repo.load(target["path"], "release")
        if (target["version_label"], target["candidate"]) != (other["version_label"], other["candidate"]["sha256"]):
            stops.append("invalid: the target release is not the one named")
        if other["candidate"]["sha256"] == rel["candidate"]["sha256"]:
            stops.append("invalid: the target is the withdrawn candidate itself")
        if other["product"] != plan["product"]:
            stops.append("invalid: the target is another product")
        others, unread = neighbours(repo, target["path"])
        stops += unread + [f"ambiguous: {name} is also {other['product_version']}" for name, o in others if o["product"] == other["product"] and (
            o["version_label"] == other["version_label"] or (o["product_version"] == other["product_version"] and exposed(o)))]
        stops += [f"target {p}" for p in evaluate(repo, other, at)[0] + [p for p in [decision_problem(other)] if p] + unsettled(other)]
        stops += [f"invalid: the target was not published at {d['id']}" for d in plan["destinations"]
                  if d["action"] == "restore" and destination_state(other, d["id"]) != "published"]
    notes = [f"reason: {plan['reason']}", f"compatibility: {plan['compatibility']}", *(f"CANNOT BE UNDONE: {x}" for x in plan["cannot_undo"]),
             *(f"recovery: {x}" for x in plan["recovery"]), *(f"{d['id']}: {d['action']} at {d['target']}" for d in plan["destinations"])]
    return stops, notes


def words(quote: str | None, by: str | None, scope: str, *needed: str) -> None:
    """The owner's words of this command: present, unambiguous, and naming exactly what they approve."""
    if not quote or not quote.strip() or not by:
        raise Stop(3, f"not authorized: {scope} needs the owner's words with this command (--owner-quote, --by)")
    rest = quote
    for n in needed:
        rest, found = re.subn(rf"(?<![\w-]){re.escape(n)}(?![\w-])", " ", rest)
        if not found:
            raise Stop(3, f"not authorized: the words do not contain {n}, so they do not approve exactly this")
    if NEGATION.search(rest):                       # in the words themselves, not in the ids and codes they name
        raise Stop(3, "not authorized: the words also say not, never, wait or stop; ask the owner again")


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
    if Path(rel).parent.name != man["version_label"]:
        raise Stop(2, f"the record of {man['version_label']} belongs in a folder of that name")
    repo.save(rel, {"kind": "release", "version": 1, "product": man["product"], "version_label": man["version_label"], "product_version": man["product_version"],
                    "candidate": {"path": repo.rel(a.candidate), "sha256": sha}, "gates": man["gates"], "results": [], "issues": [],
                    "waivers": [], "decisions": [], "events": []}, new=True)
    return 0


def change(repo: Repo, a, fn) -> int:
    """Append to a release record, under its lock."""
    name = repo.rel(a.file)
    with repo.lock(name):
        rel, _ = repo.load(name, "release")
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
    rel, _ = repo.load(repo.rel(a.file), "release")
    stops, notes, _ = evaluate(repo, rel, at)
    for n in notes:
        print("note:", n)
    for d in dict.fromkeys(e["destination"] for e in rel["events"]):
        print(f"destination {d}: {destination_state(rel, d)}")
    print("decision:", decision_problem(rel) or "release, on exactly this state")
    refuse(stops)
    print(f"qualified {rel['product']} {rel['version_label']}; decision code {basis(rel)[:12]}. This authorizes no publication")
    return 0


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
        words(a.owner_quote, a.by, f"waiving {a.target}", ident, covered_by(rel, a.target)[:12])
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
            words(a.owner_quote, a.by, "a release decision", basis(rel)[:12])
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
    print(f"approval code {found['code']}: the owner's words must contain it and each destination's id. A review authorizes nothing")
    return 0


def cmd_authorize(repo: Repo, a, at: str) -> int:
    plan, _ = repo.load(repo.rel(a.file), "publication-plan", "rollback-plan")
    name = plan["release"]["path"] if plan["kind"] == "publication-plan" else plan["withdraws"]["path"]
    with repo.lock(name):
        plan, sha = repo.load(repo.rel(a.file), plan["kind"])          # again, under the lock
        found = review(repo, plan, sha, at)
        rel, ids = found["release"], [d["id"] for d in plan["destinations"]]
        if found["path"] != name:
            raise Stop(3, "changed: the plan names another release record than a moment ago")
        refuse(found["stops"])
        if a.destination not in ids:
            raise Stop(3, f"mismatch: {a.destination} is not a destination of this plan")
        done, there = {"publication-plan": "published", "rollback-plan": "withdrawn"}[plan["kind"]], destination_state(rel, a.destination)
        item = next(d for d in plan["destinations"] if d["id"] == a.destination)
        if there == "published" and plan["kind"] == "publication-plan":
            if item["action"] != "update" or started_by(rel, a.destination) == sha:
                raise Stop(3, f"already published at {a.destination}: not started again")
        elif there == "withdrawn":
            raise Stop(3, f"withdrawn at {a.destination}: publish it again only as a new candidate")
        waiting = [d for d in ids[:ids.index(a.destination)] if destination_state(rel, d) != done or started_by(rel, d) != sha]
        if waiting:
            raise Stop(3, f"out of order: {', '.join(waiting)} comes first")
        words(a.owner_quote, a.by, f"{plan['kind'].split('-')[0]} at {a.destination}", found["code"], a.destination)
        event = {"destination": a.destination, "event": "started", "at": at, "by": a.by, "observed": a.observed, "plan": sha, "plan_kind": plan["kind"], "code": found["code"],
                 "target": item["target"]}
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
        raise Stop(3, f"stopped: {a.destination} is {a.result}. Nothing else may start, nothing is retried or rolled back; reconcile it, then ask the owner")
    return 0


def cmd_reconcile(repo: Repo, a, at: str) -> int:
    def go(rel):
        if destination_state(rel, a.destination) not in UNSETTLED:
            raise Stop(3, f"{a.destination} has nothing to reconcile")
        rel["events"].append({"destination": a.destination, "event": "reconciled", "found": a.found, "at": at, "by": a.by, "observed": a.observed,
                              "evidence": evidence(repo, a.evidence)})
        print("reconciled; the approval code has changed, so the owner is asked again before anything starts")
    return change(repo, a, go)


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
    add("outcome", "destination", "result", "observed", "by", many=("evidence",), choices={"result": ("published", "failed", "unknown", "withdrawn")})
    add("reconcile", "destination", "found", "observed", "by", many=("evidence",), choices={"found": ("published", "not-published", "withdrawn")})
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

    def code_of(out: str, what: str) -> str:
        m = re.search(what + r" code ([0-9a-f]{12})", out)
        return m.group(1) if m else "no-code"

    def waive(rel: str, target: str, reason: str = "known") -> tuple:
        """The owner's words for exactly what stops the candidate now."""
        ident = target.split(":")[1]
        m = re.search(rf"\b{ident}\b.*waiver code ([0-9a-f]{{12}})", run("check", rel)[1])
        return ("waive", rel, "--target", target, "--reason", reason, "--expires", T1, *OWNER, "--owner-quote",
                f"Waive {ident} {m.group(1) if m else 'no-code'} for now")

    def decide(rel: str) -> None:
        c = code_of(yes("check " + rel, "check", rel), "decision")
        yes("decide " + rel, "decide", rel, "--decision", "release", *OWNER, "--owner-quote", f"Release {c}")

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
            c = code_of(yes("review", "review", plan), "approval")
            yes("start " + d, *go(plan, d, f"Publish {c} at {d}"))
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
            no("the record belongs in its version's folder", "folder", "open", "ops/releases/8/release.json", "--candidate", man, code=2)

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
            no("the words name what they waive", "do not contain listening", *this[:-1], "Waive it")
            no("the words name the exact result", "do not contain", *this[:-1], "Waive listening for now")
            no("words that also refuse", "also say not", *this[:-1], "Do not " + this[-1])
            no("tests are not waivable", "not waivable", "waive", rel, "--target", "gate:tests", *this[4:])
            no("an unknown issue is not waived", "unknown", "waive", rel, "--target", "issue:none", *this[4:])
            no("a waiver ends in the future", "expired", *this[:7], T0, *this[8:])
            yes("a waiver", *this)
            expect("the waiver covers this failure", "WAIVED until" in yes("waived", "check", rel))
            decide(rel)
            yes("the same gate fails again", *[x if x != "harsh" else "harsher" for x in fails])
            no("a waiver does not cover a later failure", "covers another result", "check", rel)
            no("the decision does not cover it either", "other results", "review", plan_for(rel, "1.0"))
            no("the first waiver's words are not repeated for the later failure", "do not contain", *this)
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
            no("a refusal of it is still a refusal", "also say not", *this[:-1], this[-1] + ", but not yet")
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
            no("words for another state", "do not contain", "decide", rel, "--decision", "release", *OWNER, "--owner-quote", "Release 0123456789ab")
            no("do-not-release needs a reason", "reason", "decide", rel, "--decision", "do-not-release", *OWNER, code=2)
            yes("do-not-release is free", "decide", rel, "--decision", "do-not-release", *OWNER, "--reason", "not today")
            no("it stops publication", "do-not-release", "review", plan_for(rel, "1.0"))
            decide(rel)
            plan = plan_for(rel, "1.0")
            saved = Path(rel).read_bytes()
            code = code_of(yes("a plan can be reviewed", "review", plan), "approval")
            expect("a review changes nothing", Path(rel).read_bytes() == saved)
            yes("the owner stops", "decide", rel, "--decision", "do-not-release", *OWNER, "--reason", "stop")
            decide(rel)
            expect("words given before a stop do not count after a new decision", code_of(yes("again", "review", plan), "approval") not in (code, "no-code"))
            Path(rel).write_bytes(saved)
            shutil_copy(base / "decided", base / "approved")
            os.chdir(base / "approved")
            no("preparation is not publication: no words", "needs the owner's words", "authorize", plan, "--destination", "store", "--observed", "o")
            no("preparation is not publication: the decision's words", "do not contain " + code, *go(plan, "store", read(rel)["decisions"][-1]["approval"]["quote"] + " at store"))
            no("preparation is not publication: go ahead", "do not contain", *go(plan, "store", "Go ahead and publish everything"))
            no("a mismatched destination", "do not contain store", *go(plan, "store", f"Publish {code} at website"))
            no("a longer word is not the destination", "do not contain store", *go(plan, "store", f"Publish {code} at store-eu"))
            no("a refusal with the code", "also say not", *go(plan, "store", f"Don't publish {code} at store"))
            no("an unknown destination", "not a destination", *go(plan, "elsewhere", f"Publish {code} at elsewhere"))
            no("out of order", "store comes first", *go(plan, "website", f"Publish {code} at website"))
            expect("refusals record nothing", Path(rel).read_bytes() == saved)
            good = go(plan, "store", f"Publish {code} at store and website")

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
                twin(f"the approved plan's {key} changed", "do not contain", *good)
            for key, value in (("product", "other"), ("product_version", "1.1"), ("artifacts", [{**x, "sha256": "2" * 64} for x in original["artifacts"]]),
                               ("release", {**original["release"], "basis": "3" * 64}), ("assets", [])):
                write(plan, {**original, key: value})
                twin(f"a plan whose {key} is not the release's", "mismatch", *good)
            write(plan, {**original, "destinations": [{**d, "target": "https://elsewhere.invalid"} for d in original["destinations"]]})
            twin("a changed target", "do not contain", *good)
            write(plan, {**original, "copy": [*original["copy"], {"path": "evidence.txt", "sha256": sha256_file(Path("evidence.txt"))}]})
            twin("an approved file that goes nowhere", "goes to no destination", *good)
            write(plan, {**original, "price": {"amount": "29", "currency": "USD"}})
            no("a price is exact", "price", *good, code=2)
            write(plan, json.dumps(original, indent=1))
            no("the same plan in other bytes is another plan", "do not contain", *good)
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
            no("the rest is refused", "unreconciled: website is failed", *go(plan, "newsletter", f"Publish {code} at newsletter"))
            no("so is a retry", "unreconciled: website is failed", *go(plan, "website", good[-1]))
            rec = ("reconcile", rel, "--destination", "website", "--found", "not-published", "--observed", "404", "--by", "agent")
            no("nothing to reconcile elsewhere", "nothing to reconcile", *[x if x != "website" else "store" for x in rec])
            yes("reconciled", *rec)
            half = read(plan)
            write(plan, {**half, "destinations": [half["destinations"][0], {**half["destinations"][1], "target": "https://example.invalid/new"}, half["destinations"][2]]})
            yes("what was never published may go elsewhere", "review", plan)
            write(plan, half)
            no("words given before the failure do not count", "do not contain", *go(plan, "website", good[-1]))
            again = code_of(yes("reviewed again", "review", plan), "approval")
            expect("the code changed", again != code)
            yes("asked again, started again", *go(plan, "website", f"Publish {again} at website"))
            no("an unknown outcome stops too", "stopped: website is unknown", *ends(rel, "website", "unknown"))
            yes("found published", *[x if x != "not-published" else "published" for x in rec])
            no("what was found published is not published again", "already published", *go(plan, "website", f"Publish {code_of(run('review', plan)[1], 'approval')} at website"))
            publish(rel, plan, "newsletter")
            write(plan, {**read(plan), "price": {"amount": "25.00", "currency": "USD"}, "destinations": [{**d, "action": "update"} for d in original["destinations"][:2]]})
            paid = read(plan)
            write(plan, {**paid, "destinations": [{**d, "target": "https://elsewhere.invalid"} for d in paid["destinations"]]})
            no("an update somewhere else", "was published at", "review", plan)
            write(plan, paid)
            new = code_of(yes("a price change is a new plan", "review", plan), "approval")
            no("not covered by any earlier approval", "do not contain", *go(plan, "store", f"Publish {again} at store"))
            no("updates in order too", "store comes first", *go(plan, "website", f"Update {new} at website"))
            yes("an approved update", *go(plan, "store", f"Update {new} at store"))
            yes("updated", *ends(rel, "store", "published"))
            no("an update is not started twice", "already published", *go(plan, "store", f"Update {new} at store"))
            yes("an update of what reconciliation found published", *go(plan, "website", f"Update {new} at website"))
            yes("updated there", *ends(rel, "website", "published"))

            # Two sessions at once: exactly one starts
            os.chdir(base / "decided")
            at(clock())
            plan = plan_for(rel, "1.0", valid_until="2999-01-01T00:00:00Z")
            c = code_of(yes("review", "review", plan), "approval")
            argv = [sys.executable, "-B", str(Path(__file__).resolve()), *go(plan, "store", f"Publish {c} at store")]
            jobs = [subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _ in range(4)]
            codes = sorted((j.communicate()[0], j.returncode)[1] for j in jobs)
            expect("one of four concurrent starts", codes == [0, 3, 3, 3] and len(read(rel)["events"]) == 1, codes)
            at(T0)

            # Rollback and withdrawal
            os.chdir(base / "qualified")
            decide(rel)
            publish(rel, plan_for(rel, "1.0"), "store", "website")
            two = candidate("2.0", "two")
            for step in (passes(two, "tests"), passes(two, "listening"), passes(two, "mac-signing", *SIGN)):
                yes("2.0 " + step[3], *step)
            decide(two)
            publish(two, plan_for(two, "2.0"), "store", "website")
            back, name = {"kind": "rollback-plan", "version": 1, "product": "synth",
                          "withdraws": {"path": two, "version_label": "2.0", "candidate": read(two)["candidate"]["sha256"]},
                          "target": {"path": rel, "version_label": "1.0", "candidate": read(rel)["candidate"]["sha256"]},
                          "destinations": [{"id": "store", "target": "https://store.example/synth", "action": "restore"}], "reason": "crash",
                          "compatibility": "2.0 presets do not open in 1.0", "cannot_undo": ["downloads already made"], "recovery": ["publish 2.0.1"],
                          "valid_until": LATER}, "ops/releases/2.0/rollback.json"
            write(name, back)
            saved = Path(two).read_bytes()
            out = yes("a valid rollback", "review", name)
            expect("it says what cannot be undone", "CANNOT BE UNDONE: downloads already made" in out)
            c = code_of(out, "approval")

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
                    ("a target that is unsettled", "unreconciled", {**target, "events": [*target["events"], {**target["events"][0]}]}),
                    ("a target decided against", "do-not-release", {**target, "decisions": [{"decision": "do-not-release", "basis": "6" * 64, "at": T0, "by": "o", "reason": "r"}]})):
                write(rel, altered)
                no(label, reason, "review", name)
            write(rel, target)
            no("R3 needs words", "needs the owner's words", "authorize", name, "--destination", "store", "--observed", "o")
            no("the publication's words are not a rollback's", "do not contain", *go(name, "store", read(two)["events"][0]["approval"]["quote"]))
            expect("no refusal recorded anything", Path(two).read_bytes() == saved)
            yes("a confirmed rollback", *go(name, "store", f"Roll back {c} at store"))
            event = read(two)["events"][-1]
            expect("R3 is recorded as a confirmation, never as a reference", "approval" not in event and event["confirmation"]["quote"].startswith("Roll back"))
            no("a rollback does not end as published", "does not end as", *ends(two, "store", "published"))
            no("a failed rollback stops", "stopped", *ends(two, "store", "failed"))
            no("and is not retried", "unreconciled", *go(name, "store", f"Roll back {c} at store"))
            yes("still published", "reconcile", two, "--destination", "store", "--found", "published", "--observed", "still there", "--by", "agent")
            no("with the earlier words", "do not contain", *go(name, "store", f"Roll back {c} at store"))
            c = code_of(yes("review", "review", name), "approval")
            yes("confirmed again", *go(name, "store", f"Roll back {c} at store"))
            yes("withdrawn", *ends(two, "store", "withdrawn"))
            no("a withdrawn release is not published again", "withdrawn at store",
               *go("ops/releases/2.0/plan.json", "store", f"Publish {code_of(yes('review', 'review', 'ops/releases/2.0/plan.json'), 'approval')} at store"))
            no("nor withdrawn twice", "nothing is left", "review", name)
            write(name, {**back, "recovery": ["another plan"]})
            no("nor by another plan", "nothing is published at store", "review", name)
            write(name, {**back, "target": None, "destinations": [{"id": "website", "target": "https://example.invalid/synth", "action": "withdraw"}]})
            yes("a withdrawal needs no target", "review", name)
            publish(rel, plan_for(rel, "1.0"), "newsletter")
            both = {**back, "withdraws": back["target"], "target": None, "destinations": [
                {"id": "website", "target": "https://example.invalid/synth", "action": "withdraw"}, {"id": "newsletter", "target": "list", "action": "withdraw"}]}
            write("ops/releases/1.0/rollback.json", both)
            first = code_of(yes("two destinations", "review", "ops/releases/1.0/rollback.json"), "approval")
            no("a rollback in order", "website comes first", *go("ops/releases/1.0/rollback.json", "newsletter", f"Withdraw {first} at newsletter"))
            yes("the first", *go("ops/releases/1.0/rollback.json", "website", f"Withdraw {first} at website and newsletter"))
            yes("withdrawn there", *ends(rel, "website", "withdrawn"))
            no("each withdrawal is confirmed", "do not contain", *go("ops/releases/1.0/rollback.json", "newsletter", f"Withdraw {first} at website and newsletter"))
            first = code_of(yes("one left", "review", "ops/releases/1.0/rollback.json"), "approval")
            yes("the second", *go("ops/releases/1.0/rollback.json", "newsletter", f"Withdraw {first} at newsletter"))
            yes("withdrawn too", *ends(rel, "newsletter", "withdrawn"))
            no("the first is not withdrawn again", "nothing is left", *go("ops/releases/1.0/rollback.json", "website", f"Withdraw {first} at website"))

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
            no("outside the repository", "outside", "check", "../x.json", code=2)
        finally:
            globals()["now"] = clock
            os.chdir(here)
    return failures


def shutil_copy(source: Path, target: Path) -> None:
    import shutil
    shutil.copytree(source, target, symlinks=True)


if __name__ == "__main__":
    sys.exit(main())
