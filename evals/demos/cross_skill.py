#!/usr/bin/env python3
"""Cross-skill scenarios (RFC 0001, Phase 4f): the operational skills' own command lines together, in synthetic temporary checkouts.

    python3 evals/demos/cross_skill.py --self-test        exit 0 when every step held

Refusals have a twin. It shows composition, not what unit tests show; nothing real is read, and its "owner" is a fixture. Run by validate_skills.py.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = {p.stem: p for p in Path(__file__).resolve().parents[2].glob("skills/*/scripts/*.py") if (p.parents[1] / "references/operational-core.md").exists()}
PY = [sys.executable, "-B", *["-O"] * min(1, sys.flags.optimize)]      # the commands run under -O when this does
LIBRARIES = {"process_identity", "authorization", "github_facts"}
OWNER = ["--owner-quote", "a fixture, not an owner's words", "--by", "github:example-owner"]
done: list[tuple[bool, str, str]] = []
part = ""


def step(what: str, ok, detail="") -> None:
    done.append((bool(ok), f"{what}: {re.sub(r'[0-9a-f]{32,}', '<hex withheld>', str(detail))[-300:]}", part))   # no credential in output


class Checkout:
    def __init__(self, tmp: Path, name: str):
        self.root = tmp / name
        (self.root / "out").mkdir(parents=True)
        (self.root / "README").write_text("x\n")
        (self.root / ".gitignore").write_text(".agent-state/\nout/\n")
        self.git("init", "-q")
        self.commit()
        for a in (("init", "--name", name), ("registers", "--none"), ("root", "."), ("limit", "retained_gib=0.25")):
            self.call("budget", "project", *a)

    def git(self, *a):
        subprocess.run(["git", "-c", "user.email=a@example.invalid", "-c", "user.name=a", *a], cwd=self.root, capture_output=True, stdin=subprocess.DEVNULL)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def call(self, tool: str, *a) -> tuple[int, str]:
        r = subprocess.run([*PY, str(TOOL[tool]), *map(str, a)], cwd=self.root, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def run(self, op: str, code: str = "pass", *a, task="t"):
        return self.call("budget", "--task", task, "run", "--op", op, "--estimate", "storage_gib=0:0.004", "--basis", "p", *(a or ("--write", "out")), "--", sys.executable, "-c", code)

    def scratch(self, op="s") -> dict:
        self.run(op, "import os, pathlib; pathlib.Path(os.environ['BUDGET_SCRATCH'], 'made').write_text('x')", "--scratch")
        return self.project()["workspaces"][-1]

    def project(self) -> dict:
        return json.loads((self.root / ".agent-state/budget/project.json").read_text())

    def entry(self, rel: str, *a) -> dict:
        out = json.loads(self.call("inventory", ".", *a)[1])
        return next((e for e in out["inventory"][0]["entries"] if e["path"] == str(self.root / rel)), {"reuse": {}})

    def says(self, w: dict) -> str:
        return next((x for x in self.call("budget", "--task", "t", "status")[1].splitlines() if w["id"] in x and "workspace" in x), "")

    def handoff(self) -> str:
        return self.call("budget", "--task", "t", "status", "--handoff")[1]


def scenarios(tmp: Path) -> None:
    step("the commands run optimized exactly when this does", subprocess.run([*PY, "-c", "import sys; print(sys.flags.optimize)"], capture_output=True, text=True).stdout.strip() == str(min(1, sys.flags.optimize)))
    c = Checkout(tmp, "reuse")                                      # housekeeping: existing is not compatible, unknown is isolated
    (c.root / "build").mkdir()
    (c.root / "build/CMakeCache.txt").write_text(f"CMAKE_HOME_DIRECTORY:INTERNAL={c.root}\nCMAKE_GENERATOR:INTERNAL=Ninja\n")
    (c.root / "build/a.pkg").write_text("x")
    before = sorted(map(str, c.root.rglob("*")))
    e, x = (c.entry("build", "--need", f"build-tree.generator={g}") for g in ("Ninja", "Xcode"))
    step("reuse: the tree is found; unknown rows are listed, and it is not compatible", e["reuse"].get("state") == "unknown" and "compiler" in e["reuse"]["missing"], e)
    step("reuse: a known difference is incompatible; nothing was made", x["reuse"].get("state") == "incompatible" and sorted(map(str, c.root.rglob("*"))) == before, x)
    step("release: the twin, named by no record, is of an unknown class", e.get("proposed_class") == 8, e)
    (c.root / "ops/releases/1.0").mkdir(parents=True)
    r = c.call("release", "manifest", "--out", "ops/releases/1.0/candidate.json", "--subject", "pkg=build/a.pkg", "--class", "audition", "--product", "demo", "--version", "1.0",
               "--build-command", "make", "--configuration", "r", "--builder", "agent", "--tool", "cc=1", "--repository", "github.com/example/demo")
    step("release: what a candidate names is class 3 for housekeeping", r[0] == 0 and c.entry("build").get("proposed_class") == 3, r)

    c, store = Checkout(tmp, "shared"), tmp / "store"               # budgeting, housekeeping's rule, handoff and coordination
    store.mkdir()
    step("shared: registering needs the owner", c.call("budget", "project", "shared", store)[0] == 3 and "shared" not in c.project()["storage"])
    step("shared: the twin", c.call("budget", "project", "shared", store, *OWNER)[0] == 0)
    r = c.run("grow", f"import os; f = open({str(store / 'x')!r}, 'wb'); f.write(os.urandom(2 * 2**20)); f.flush(); os.fsync(f.fileno())", "--write", store)
    step("shared: charged, and in no private total", r[0] == 0 and c.project()["storage"]["shared"][0]["charged"] >= 2**21 > c.project()["storage"]["observed"]["retained"], r)
    step("shared: the handoff has the charge, the unknown cause, and no authority", all(x in c.handoff() for x in ("budget charge 0.00", "causal contribution unknown", "grants no capacity and no deletion")), c.handoff())
    claim = ("acquire", "--scope", "resource=store", "--intent", "x", "--ttl", "5", "--holder-pid", os.getpid())   # this script is seconds old: a holder found automatically must be older
    step("shared: a claim by name excludes another session of this checkout", c.call("coordination", *claim)[0] == 0 and c.call("coordination", *claim)[0] == 1)
    step("shared: and none of another checkout", Checkout(tmp, "other").call("coordination", *claim)[0] == 0)

    c = Checkout(tmp, "scratch")                                    # budgeting's one removal, housekeeping's in-use check, provenance
    w = c.scratch()
    r = c.call("budget", "workspace", "cleanup", w["id"])
    step("scratch: eligible is not authorized", "eligible for cleanup review (eligibility is not authorization)" in c.says(w) and r[0] == 1 and "owner's words" in r[1] and Path(w["path"]).exists(), r)
    (c.root / "research").mkdir()
    (c.root / "data.txt").write_text("measured\n")
    c.call("provenance", "source", "add", "data.txt", "--type", "measurement", "--title", "t", "--origin", "o")
    r = c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    step("evidence: an undeclared register protects everything", r[0] == 1 and "undeclared provenance register" in r[1], r)
    c.call("budget", "project", "registers", "research/provenance.json")
    c.commit()
    step("evidence: the twin, declared and naming nothing of it", "not eligible" not in c.says(w), c.says(w))
    rid = (c.call("provenance", "run", "start", "--purpose", "exploratory", "--question", "q", "--", "true")[1].split() + [""] * 2)[1]
    c.call("provenance", "run", "finish", rid, "--status", "failed", "--summary", "s", "--output", os.path.relpath(Path(w["path"]) / "work/made", c.root))
    r = c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    step("evidence: a failed run's output is protected, from the owner's words too", "a provenance record references" in c.says(w) and r[0] == 1 and Path(w["path"]).exists(), r)
    c = Checkout(tmp, "removal")
    w = c.scratch()
    r = c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    gone = not Path(w["path"]).exists()
    step("scratch: the twin: removed with the words, or refused where not every process can be seen", r[0] == 0 if gone else r[0] == 1 and "UNKNOWN" in r[1], r)
    print(f"NOTE: scratch removal on {sys.platform}: " + ("removed" if gone else "refused, not every process can be seen"))

    c = Checkout(tmp, "house-16")                                   # HOUSE-16: a candidate's only bytes in a run's scratch; release-governance, budgeting, housekeeping
    (c.root / "ops").mkdir()
    (c.root / "ops/gates.json").write_text(json.dumps({"kind": "release-gates", "version": 1, "product": "demo", "gates": [{"id": "tests", "kind": "technical", "criterion": "c", "required": True, "waivable": False}]}))
    c.commit()
    w, other = c.scratch(), c.scratch("other")
    made = os.path.relpath(Path(w["path"]) / "work/made", c.root)
    said = ("--product", "demo", "--version", "1.0", "--build-command", "make", "--configuration", "r", "--builder", "agent", "--tool", "cc=1", "--repository", "github.com/example/demo")
    at = "ops/releases/1.0/manifest.json"
    r = c.call("release", "manifest", "--out", at, "--class", "release-candidate", "--gates", "ops/gates.json", "--subject", f"pkg={made}", *said), c.call("release", "open", "ops/releases/1.0/release.json", "--candidate", at)
    step("HOUSE-16: the candidate is recorded, and class 3 for housekeeping", [x[0] for x in r] == [0, 0] and c.entry(os.path.relpath(w["path"], c.root)).get("proposed_class") == 3, r)
    step("HOUSE-16: it is in no listing of candidates, and the unrelated scratch is", "a release record references made" in c.says(w) and "not eligible" not in c.says(other) and
         w["id"] not in c.call("budget", "workspace", "candidates")[1] and other["id"] in c.call("budget", "workspace", "candidates")[1], c.says(w))
    r = c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    step("HOUSE-16: the owner's words for a cleanup do not remove it, and it still verifies", r[0] == 1 and "a release record references made" in r[1] and c.call("release", "verify", at)[0] == 0, r)
    r = c.call("budget", "workspace", "cleanup", other["id"], *OWNER)
    step("HOUSE-16: the twin: the unrelated one, or a host where not every process can be seen", r[0] == 0 if not Path(other["path"]).exists() else r[0] == 1 and "UNKNOWN" in r[1], r)
    kept = c.call("release", "manifest", "--out", "ops/releases/1.0/sdk.json", "--class", "audition", "--subject", "pkg=README", "--dependency", f"sdk={os.path.relpath(Path(w['path']) / 'work', c.root)}", *said)
    (c.root / at).unlink()
    (c.root / "ops/releases/1.0/release.json").unlink()
    step("HOUSE-16: a folder that release-governance knows by its digest only", kept[0] == 0 and "folder kept by digest only" in c.says(w), (kept, c.says(w)))

    c = Checkout(tmp, "listing")                                    # criterion 4: whatever was registered, the listing offers nothing that the inventory calls class 1 to 4
    names = ("committed", "staged", "named", "kept", "plain")
    for n in names:
        (c.root / "out" / n).mkdir()
        (c.root / "out" / n / "f").write_text("x")
        c.call("budget", "workspace", "add", c.root / "out" / n, "--purpose", n, "--retention", "qualification" if n == "kept" else "disposable",
               *(("--storage-class", "5-intermediate") if n == "plain" else ()))
    for x in c.project()["workspaces"]:
        c.call("budget", "workspace", "state", x["id"], "completed")
    w = c.scratch()
    c.git("add", "-f", "out/committed/f", os.path.relpath(w["path"], c.root) + "/work/made")
    c.git("commit", "-qm", "y")
    c.git("add", "-f", "out/staged/f")
    (c.root / ".agent-state/handoffs").mkdir()
    (c.root / ".agent-state/handoffs/h.md").write_text(f"the only take is in {c.root}/out/named/f\n")
    classes, offered = {n: c.entry(f"out/{n}").get("proposed_class") for n in names}, c.call("budget", "workspace", "candidates")[1]
    step("listing: the inventory finds classes 1, 1, 2, 2 and unknown", list(classes.values()) == [1, 1, 2, 2, 8], classes)
    said = c.call("budget", "--task", "t", "status")[1]
    step("listing: none is offered, whatever was declared, and each is still shown with its reason", "no workspace is eligible" in offered and all(f"] {n}: not eligible: " in said for n in names) and
         "class is not established" in next(x for x in said.splitlines() if "] plain:" in x), (offered, said))
    r = c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    step("listing: the owner's words for a cleanup do not remove a scratch that git tracks", r[0] == 1 and "git tracks files in it" in r[1] and (Path(w["path"]) / "work/made").exists(), r)
    c.git("rm", "-q", "-r", "--cached", "-f", "out", ".agent-state")
    c.git("commit", "-qm", "z")
    (c.root / ".agent-state/handoffs/h.md").unlink()
    offered = c.call("budget", "workspace", "candidates")[1]
    step("listing: the twin: only a run's own scratch, class 7, when nothing protects anything", offered.count("\n") == 1 and w["id"] in offered and c.entry(os.path.relpath(w["path"], c.root)).get("proposed_class") == 7, offered)
    other = c.scratch("other")
    subprocess.run(["git", "init", "-q", "dep"], cwd=Path(w["path"]) / "work", capture_output=True)
    offered, r = c.call("budget", "workspace", "candidates")[1], c.call("budget", "workspace", "cleanup", w["id"], *OWNER)
    step("listing: a scratch with a repository in it is not offered or removed, an unrelated one is offered", w["id"] not in offered and other["id"] in offered and r[0] == 1 and "it holds a repository" in r[1] and
         (Path(w["path"]) / "work/made").exists(), (offered, r))

    c = Checkout(tmp, "suspended")                                  # a suspension is the project's, whoever asks
    step("suspended: the twin runs", c.run("ok")[0] == 0)
    c.call("budget", "project", "suspend", "--reason", "the owner paused it", "--by", "github:example-owner")
    r = c.run("no"), c.run("no", task="u"), c.call("budget", "project", "resume")
    step("suspended: no task starts, none resumes it, and the handoff says so", [x[0] for x in r] == [4, 4, 3] and "suspended" in c.handoff(), r)
    step("suspended: the owner does", c.call("budget", "project", "resume", *OWNER)[0] == 0 and c.run("again")[0] == 0)


class Session:
    """A long-lived agent session: the commands it runs are its children, so it is their holder (`--holder-pid`)."""
    LOOP = ("import json, os, subprocess, sys\nfor line in sys.stdin:\n    a = [x.replace('{pid}', str(os.getpid())) for x in json.loads(line)]\n"
            "    r = subprocess.run(a, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)\n    print(json.dumps([r.returncode, r.stdout + r.stderr]), flush=True)\n")

    def __init__(self, cwd: Path, root: Path, seen: list):
        self.p, self.root, self.seen = subprocess.Popen([*PY, "-c", self.LOOP], cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True), root, seen

    def __call__(self, tool: str, *a) -> tuple[int, str]:
        extra = ("--holder-pid", "{pid}") if tool == "coordination" and a[0] not in ("migrate", "status") else ()
        self.p.stdin.write(json.dumps([*PY, str(TOOL[tool]), a[0], "--repo", str(self.root), *extra, *map(str, a[1:])]) + "\n")   # before any `--`
        self.p.stdin.flush()
        code, out = json.loads(self.p.stdout.readline())
        self.seen.append(out)
        return code, out


def handover(tmp: Path) -> None:
    """PR 1 of the skills.sh review: claim credentials stay inside the tools. Two sessions hand a claim over through both CLIs; a live legacy claim and record are migrated."""
    c, seen, secrets = Checkout(tmp, "handover"), [], ["5e55" * 8, "0ffe" * 8]        # synthetic: an earlier revision's session and transfer tokens
    a, b, x, d = Session(tmp, c.root, seen), Session(tmp, c.root, seen), Session(tmp, c.root, seen), Session(tmp, c.root, seen)
    cred = lambda i: c.root / f".agent-state/credentials/{i}.transfer"
    record = lambda: next(c.root.glob(".agent-state/handoffs/*.md"))
    try:
        r = a("coordination", "acquire", "--scope", "checkout", "--intent", "refactor", "--ttl", "30")
        cid = json.loads(r[1][r[1].index("{"):r[1].rindex("}") + 1])["claim"]["id"] if r[0] == 0 else "none"
        step("handover: acquire gives a public claim ID and nothing else", r[0] == 0 and '"session"' not in r[1], r)
        marker = tmp / "ran"
        r = a("coordination", "check", "--claim", cid), a("coordination", "guard", "--claim", cid, "--disruptive", "--", sys.executable, "-c", "pass")
        unseen = all(x[0] == 2 and "process visibility: partial" in x[1] and "verdict: busy" not in x[1] for x in r)
        step("handover: the holder's check and guard pass by identity (unknown, never busy, where not every process "
             "can be seen)", [x[0] for x in r] == [0, 0] or unseen, r)
        step("handover: the claim ID alone is no authority for another session", [b("coordination", *x)[0] for x in (("check", "--claim", cid), ("renew", "--id", cid), ("release", "--id", cid), ("transfer", "--id", cid), ("accept", "--id", cid), ("adopt", "--id", cid))] == [1, 2, 2, 2, 2, 2])
        r = b("coordination", "guard", "--claim", cid, "--", sys.executable, "-c", f"open({str(marker)!r}, 'w')")
        step("handover: nor for guard, which never starts the command", r[0] == 1 and not marker.exists(), r)
        step("handover: the holder renews and offers; the secret stays private", a("coordination", "renew", "--id", cid, "--ttl", "60")[0] == 0 and a("coordination", "transfer", "--id", cid)[0] == 0 and cred(cid).stat().st_mode & 0o777 == 0o600)
        secrets.append(cred(cid).read_text().strip())
        r = a("handoff", "new", "--title", "Refactor", "--claim", cid)
        text = record().read_text()
        step("handover: the record names the claim and the offer, never a credential", r[0] == 0 and f"Claim: {cid}" in text and "Transfer: offered, lapses " in text and secrets[-1] not in text)
        r = b("handoff", "check")
        step("handover: the successor's check tells it to accept by ID", f"accept --id {cid}`" in r[1], r)
        step("handover: the summary has neither the claim nor a transfer", (lambda s: s[0] == 0 and cid not in s[1] and "Transfer" not in s[1])(b("handoff", "summary")))
        req = lambda r: json.loads(r[1][r[1].index("{"):r[1].rindex("}") + 1]).get("request", "none") if r[0] == 1 else "none"
        rb, rx = req(b("coordination", "accept", "--id", cid, "--agent", "successor")), req(x("coordination", "accept", "--id", cid, "--agent", "successor"))
        step("handover: two sessions that know the ID, with one label, only request an unaddressed offer", rb != "none" and rx != "none" and rb != rx and cred(cid).exists(), (rb, rx))
        step("handover: only the holder addresses the offer", x("coordination", "transfer", "--id", cid, "--to", rb)[0] == 2 and a("coordination", "transfer", "--id", cid, "--to", rb)[0] == 0)
        secrets.append(cred(cid).read_text().strip())
        step("handover: the other session cannot take an offer addressed to the successor", x("coordination", "accept", "--id", cid, "--agent", "successor")[0] == 2)
        step("handover: the addressed successor accepts; the secret is consumed", b("coordination", "accept", "--id", cid, "--agent", "successor")[0] == 0 and not cred(cid).exists() and b("coordination", "accept", "--id", cid)[0] == 2)
        step("handover: the former holder no longer can, the new one can", a("coordination", "renew", "--id", cid)[0] == 2 and b("coordination", "renew", "--id", cid)[0] == 0 and b("coordination", "release", "--id", cid)[0] == 0)
        step("handover: retired credential flags fail without repeating the value", [x(*y)[0] for x, y in ((a, ("coordination", "renew", "--id", cid, "--session", secrets[0])), (b, ("coordination", "accept", "--id", cid, f"--transfer-token={secrets[1]}")), (b, ("handoff", "new", "--title", "x", "--transfer-token", secrets[1])))] == [2, 2, 2])

        r = a("coordination", "acquire", "--scope", "checkout", "--intent", "legacy", "--ttl", "30")   # a live claim and a record as the earlier revision wrote them
        cid = json.loads(r[1][r[1].index("{"):r[1].rindex("}") + 1])["claim"]["id"] if r[0] == 0 else "none"
        f = c.root / f".agent-state/claims/{cid}.json"
        old = json.loads(f.read_text())
        old["version"], old["holder"]["session"] = 1, secrets[0]
        old["transfer"] = {"token_sha256": hashlib.sha256(secrets[1].encode()).hexdigest(), "offered": old["created"], "expires": old["expires"]}
        f.write_text(json.dumps(old))
        a("handoff", "new", "--title", "Legacy", "--claim", cid, "--supersede")
        record().write_text("\n".join(f"Transfer: {secrets[1]}" if x.startswith("Transfer:") else x for x in record().read_text().splitlines()) + f"\nRenew with --session {secrets[0]}.\n")
        r = b("handoff", "check")
        step("legacy: the record's credentials are reported, not repeated", r[0] == 1 and "earlier revision's transfer token" in r[1] and "credential(s)" in r[1], r)
        step("legacy: an offer made by the earlier revision is never accepted", b("coordination", "accept", "--id", cid)[0] == 2)
        step("legacy: handoff migrate withdraws them, keeping the original privately", a("handoff", "migrate")[0] == 0 and not any(s in record().read_text() for s in secrets[:2]) and all(h.stat().st_mode & 0o777 == 0o600 for h in c.root.glob(".agent-state/handoffs/history/*.md")))
        r = a("coordination", "migrate")
        step("legacy: coordination migrate upgrades the live claim and names the offer it cannot honour", r[0] == 0 and cid in r[1] and "offers_not_acceptable" in r[1] and '"session"' not in f.read_text() and json.loads(f.read_text())["version"] == 2, r)
        step("legacy: the holder keeps its claim by identity, and offers it again", a("coordination", "renew", "--id", cid)[0] == 0 and a("coordination", "transfer", "--id", cid)[0] == 0)
        secrets.append(cred(cid).read_text().strip())
        rx, rb = req(x("coordination", "accept", "--id", cid)), req(b("coordination", "accept", "--id", cid))
        step("handover: re-addressing moves the offer; the earlier recipient loses it", a("coordination", "transfer", "--id", cid, "--to", rb)[0] == 0 and a("coordination", "transfer", "--id", cid, "--to", rx)[0] == 0 and b("coordination", "accept", "--id", cid)[0] == 2, (rb, rx))
        secrets.append(cred(cid).read_text().strip())
        step("trust boundary: the offer binds to one successor's process; the claim ID and the request ID are no authority", x("coordination", "accept", "--id", cid)[0] == 0 and b("coordination", "accept", "--id", cid)[0] == 2 and x("coordination", "release", "--id", cid)[0] == 0)
        r = d("coordination", "acquire", "--scope", "checkout", "--intent", "cold resume", "--ttl", "30")   # cold resume: the holder ends
        cid = json.loads(r[1][r[1].index("{"):r[1].rindex("}") + 1])["claim"]["id"] if r[0] == 0 else "none"
        step("cold resume: a holder offers and is asked, then ends without addressing", d("coordination", "transfer", "--id", cid)[0] == 0 and req(x("coordination", "accept", "--id", cid)) != "none")
        secrets.append(cred(cid).read_text().strip())
        (c.root / "left.txt").write_text("unfinished\n")
        d.p.kill()
        d.p.wait()
        r = b("coordination", "accept", "--id", cid)
        step("cold resume: accept says that nobody can, and to adopt", r[0] == 2 and f"adopt --id {cid}" in r[1], r)
        r, kept_claim = b("coordination", "adopt", "--id", cid), lambda: json.loads((c.root / f".agent-state/claims/{cid}.json").read_text())
        step("cold resume: adopt recovers it at once, ends the offer and its credential, and records what was left", r[0] == 0 and not cred(cid).exists() and "transfer" not in kept_claim() and "left.txt" in kept_claim().get("preexisting", []), r)
        step("cold resume: the session that requested the ended offer cannot accept it", x("coordination", "accept", "--id", cid)[0] == 2 and b("coordination", "release", "--id", cid)[0] == 0)
        (c.root / "left.txt").unlink()
        d = Session(tmp, c.root, seen)
        r = d("coordination", "acquire", "--scope", "checkout", "--intent", "cold resume, addressed", "--ttl", "30")
        cid = json.loads(r[1][r[1].index("{"):r[1].rindex("}") + 1])["claim"]["id"] if r[0] == 0 else "none"
        rb = req(b("coordination", "accept", "--id", cid)) if d("coordination", "transfer", "--id", cid)[0] == 0 else "none"
        step("cold resume: a holder addresses its offer, then ends", d("coordination", "transfer", "--id", cid, "--to", rb)[0] == 0, rb)
        secrets.append(cred(cid).read_text().strip())
        d.p.kill()
        d.p.wait()
        step("cold resume: the addressed offer stays reserved: no adopt, and only the recipient accepts", x("coordination", "adopt", "--id", cid)[0] == 2 and x("coordination", "accept", "--id", cid)[0] == 2 and b("coordination", "accept", "--id", cid)[0] == 0 and b("coordination", "release", "--id", cid)[0] == 0)
        step("handover: no output carried a credential or a session field", not any(s in o for o in seen for s in secrets) and not any('"session"' in o for o in seen), len(seen))
        state = [p for p in (c.root / ".agent-state").rglob("*") if p.is_file() and "credentials" not in p.parts]
        kept = [p for p in state if "history" not in p.parts]        # history keeps the earlier revision's record as it was, privately
        step("handover: no file holds an offer's secret; outside history/, none holds an earlier token", not any(s in p.read_text(errors="replace") for p in state for s in secrets[2:]) and not any(s in p.read_text(errors="replace") for p in kept for s in secrets[:2]), len(state))
    finally:
        for s in (a, b, x, d):
            s.p.kill()
            s.p.wait()


def platforms(tmp: Path) -> None:
    """Document 08, section 10 A: only the platform's name and the file lock are replaced: this shows the notice, and nothing about another platform."""
    code = "import sys, runpy, argparse, ctypes, shutil, socket, subprocess, tempfile, urllib.request, uuid\nif sys.platform != sys.argv[1]: sys.modules['fcntl'] = None\nsys.platform = sys.argv[1]\nsys.argv = sys.argv[2:]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    for name in sorted(set(TOOL) - LIBRARIES):
        said = [subprocess.run([*PY, "-c", code, p, str(TOOL[name]), "--help"], cwd=tmp, capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr for p in ("win32", sys.platform)]
        step(f"platform: {name} says where it is unsupported", "unsupported and untested on win32" in said[0] and "unsupported" not in said[1], said)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="cross-skill-") as t:
        for fn, part in ((scenarios, "integration"), (handover, "claim handover"), (platforms, "platform notices")):
            try:
                fn(Path(os.path.realpath(t)))
            except (Exception, SystemExit) as e:  # noqa: BLE001
                step(f"EXCEPTION in {fn.__name__}", False, repr(e))
    bad = [text for ok, text, _ in done if not ok]
    print("\n".join(["FAIL: " + x for x in bad] + [f"cross-skill ({sys.platform}): {sum(ok for ok, _, p in done if p == x)} of {sum(p == x for _, _, p in done)} {x}" for x in ("integration", "claim handover", "platform notices")]))
    sys.exit(1 if bad else 0)
