#!/usr/bin/env python3
"""Targeted mutation tests for release-governance. Each mutant must make release.py's self-test fail.

    python3 evals/mutation/phase_3a.py [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was caught

Not run in CI. Works on a temporary copy of one skill, one mutant at a time, removed afterwards. A caught mutant shows
that some check depends on that line. It does not show that the line is right, or that a missing line is missed.
"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent.parent / "skills/release-governance"
M = [
    # bytes
    ("changed bytes are noticed", 'return None if found == item["sha256"] and', "return None if"),
    ("a tree digest covers permission bits", '{mode:o} {sha256_file(Path(p))}', "{sha256_file(Path(p))}"),
    ("a special file is refused", "if not stat.S_ISREG(os.stat(path).st_mode):", "if False:"),
    ("a symlink is refused", "if self.root not in p.parents or p.resolve() != p:", "if self.root not in p.parents:"),
    ("records are not overwritten", 'with open(path, "x", encoding="utf-8")', 'with open(path, "w", encoding="utf-8")'),
    ("private paths are refused", "if PRIVATE.search(text):", "if False:"),
    # an unqualified candidate
    ("only a release candidate is opened", '    if man["class"] != "release-candidate":\n        raise', "    if False:\n        raise"),
    ("a candidate needs a clean checkout", '        if source["dirty"]:', "        if False:"),
    ("gates are committed", "        if not a.gates or repo.git(", "        if not a.gates or False and repo.git("),
    ("a build record needs its URL", "if not a.record or repo.git", "if repo.git"),
    ("gates are pinned", '    problem = repo.state(rel["gates"])\n    if problem:', '    problem = repo.state(rel["gates"])\n    if False:'),
    ("not run is not a pass", '    if entry is None or entry["result"] == "not-run":\n        return "not run", entry', '    if entry is None or entry["result"] == "not-run":\n        return None, entry'),
    ("a failure is not a pass", '    if entry["result"] == "fail":\n        return', "    if False:\n        return"),
    ("a result is for its bytes", '!= {n: digests[n] for n in names}:', "!= {n: digests[n] for n in names} and False:"),
    ("signing facts are required", "    if missing:\n        return", "    if False:\n        return"),
    ("an inferred pass is not a pass", 'if entry["label"] in ("INFERRED", "UNKNOWN"):', "if False:"),
    ("VERIFIED needs output", 'if entry["label"] == "VERIFIED" and not files:', "if False:"),
    ("changed evidence is not evidence", 'return (f"evidence {changed[0]}" if changed else None), entry', "return None, entry"),
    ("a pass after a failure needs a reason", 'if a.result == "pass" and "fail" in before and not a.reason:', "if False:"),
    ("a run gate is not unrun", 'if a.result == "not-run" and {"pass", "fail"} & set(before):', "if False:"),
    ("a pass is for the candidate's bytes", '        if problems and a.result != "not-run":', "        if False:"),
    ("a blocker stops", '        if worst == "blocker":', "        if False:"),
    ("a blocker stays one", 'worst = "blocker" if any(', 'worst = "blocker" if False and any('),
    ("a resolution's evidence", '(stops if changed else notes).append', "notes.append"),
    ("a decision needs a qualified candidate", "            refuse(stops)\n            words", "            words"),
    ("a decision's words name the state", 'words(a.owner_quote, a.by, "a release decision", basis(rel)[:12])', 'words(a.owner_quote, a.by, "a release decision")'),
    # waivers
    ("a waiver is for its candidate", '        if w["candidate"] != rel["candidate"]["sha256"]:', "        if False:"),
    ("a waiver is for its result", '        elif w["covers"] != covered_by(rel, target):', "        elif False:"),
    ("a waiver expires", '        elif past(w["expires"], at):', "        elif False:"),
    ("not waivable", '        if kind == "gate" and (gate is None or not gate["waivable"]):', "        if False:"),
    ("a waiver needs words", '        words(a.owner_quote, a.by, f"waiving {a.target}", ident, covered_by(rel, a.target)[:12])\n', ""),
    ("a waiver's words name the result", ', ident, covered_by(rel, a.target)[:12])', ", ident)"),
    ("a waiver's words name the target", ', ident, covered_by(rel, a.target)[:12])', ", covered_by(rel, a.target)[:12])"),
    # publication approval
    ("a decision is needed", 'stops += [f"unqualified: {p}" for p in [decision_problem(rel)] if p]', "pass"),
    ("a decision is for this state", 'return None if last["basis"] == basis(rel) else', "return None if True else"),
    ("do-not-release stops", '    if last["decision"] != "release":', "    if False:"),
    ("the plan expires", 'if past(plan["valid_until"], at) else []', "if False else []"),
    ("words are required", "    if not quote or not quote.strip() or not by:", "    if False:"),
    ("words contain the code", 'found["code"], a.destination)\n        event', 'a.destination)\n        event'),
    ("words contain the destination", 'found["code"], a.destination)\n        event', 'found["code"])\n        event'),
    ("whole words only", r'rf"(?<![\w-]){re.escape(n)}(?![\w-])"', "re.escape(n)"),
    ("a refusal is not an approval", "    if NEGATION.search(rest):", "    if False:"),
    ("an id is not a refusal", "    if NEGATION.search(rest):", "    if NEGATION.search(quote):"),
    ("the code depends on the plan", "return dig([plan_sha, basis(rel), rel", 'return dig(["", basis(rel), rel'),
    ("the code depends on setbacks", 'rel["decisions"], setbacks])', 'rel["decisions"], []])'),
    ("the code depends on decisions", 'basis(rel), rel["decisions"], setbacks', "basis(rel), setbacks"),
    ("artifacts are the candidate's", '        if s is None or s["sha256"] != a["sha256"]:', "        if False:"),
    ("copy and assets match", 'map(repo.state, plan["copy"] + plan["assets"])', "map(repo.state, [])"),
    ("the plan is for this release", '    if (plan["product_version"], ref["candidate"], ref["basis"])', "    if False and (0, 0, 0)"),
    ("the plan is for this product", '    if rel["product"] != plan["product"]:', "    if False:"),
    ("one build per product version", 'if (o["product"], o["product_version"]) == (rel["product"], rel["product_version"]) and exposed(o)]', "if False]"),
    ("another release's unsettled destination", 'if o["product"] == rel["product"] and destination_state(o, d["id"]) in UNSETTLED]', "if False]"),
    ("order counts this plan's starts", ' != done or started_by(rel, d) != sha]', " != done]"),
    ("what was never published may move", 'if destination_state(rel, dest["id"]) in (None, "not-published"):', "if False:"),
    ("only release records count as neighbours", ' and record.get("kind") == "release":', ":"),
    ("an update stays where it was", 'stops += [p for d in plan["destinations"] for p in moved(rel, d)]', "pass"),
    ("in order", "        if waiting:", "        if False:"),
    ("not published twice", '            if item["action"] != "update" or started_by(rel, a.destination) == sha:', "            if False:"),
    ("a withdrawn release stays withdrawn", '        elif there == "withdrawn":', "        elif False:"),
    ("a start is recorded", '        rel["events"].append(event)\n', ""),
    ("starts are serialized", "            fcntl.flock(fd, fcntl.LOCK_EX)\n", ""),
    # partial failure
    ("unsettled destinations stop everything", 'if s in UNSETTLED]', "if False]"),
    ("a started destination is unsettled", 'UNSETTLED = ("started", "failed", "unknown")', 'UNSETTLED = ("failed", "unknown")'),
    ("an unknown outcome is unsettled", 'UNSETTLED = ("started", "failed", "unknown")', 'UNSETTLED = ("started", "failed")'),
    ("an outcome needs a start", '        if e is None or e["event"] != "started":', "        if e is None:"),
    ("a publication is not a withdrawal", '(a.result == "withdrawn") != (e["plan_kind"] == "rollback-plan"):', "False:"),
    # rollback
    ("the withdrawn release is named", '    if (ref["version_label"], ref["candidate"]) != (rel', "    if False and (0, 0) != (rel"),
    ("something is published there", 'in (None, "not-published", "withdrawn"):\n            stops', "in ():\n            stops"),
    ("a rollback goes on after its first step", 'if d["id"] not in done and destination_state', "if destination_state"),
    ("a finished rollback is finished", '    if len(done) == len(plan["destinations"]):', "    if False:"),
    ("each withdrawal is confirmed", 'not in ("started", "published")]', 'not in ("started", "published", "withdrawn")]'),
    ("a restore has a target", '        if d["action"] == "restore" and target is None:', "        if False:"),
    ("the target is named", '        if (target["version_label"], target["candidate"]) != (other', "        if False and (0, 0) != (other"),
    ("the target is another candidate", '        if other["candidate"]["sha256"] == rel["candidate"]["sha256"]:', "        if False:"),
    ("the target is unambiguous", 'ambiguous: {name} is also {other[\'product_version\']}" for name, o in others if', 'ambiguous: {name} is also {other[\'product_version\']}" for name, o in others if False and'),
    ("an unreadable neighbour is unknown", 'unread.append(f"unknown', 'str(f"unknown'),
    ("the target is qualified now", 'for p in evaluate(repo, other, at)[0] + [p for p', 'for p in [p for p'),
    ("the target was decided", '[p for p in [decision_problem(other)] if p] + unsettled(other)', "unsettled(other)"),
    ("the target is settled", '[p for p in [decision_problem(other)] if p] + unsettled(other)', "[p for p in [decision_problem(other)] if p]"),
    ("the target was published there", 'destination_state(other, d["id"]) != "published"]', "False]"),
    ("R3 is not a reference", '        if plan["kind"] == "publication-plan":\n            event["approval"]', '        if True:\n            event["approval"]'),
]


def main() -> int:
    chosen = [m for m in M if not sys.argv[1:] or any(f in m[0] for f in sys.argv[1:])]
    bad, t0 = [], time.monotonic()
    for label, old, new in chosen:
        with tempfile.TemporaryDirectory(prefix="mutation-") as tmp:
            skill = Path(tmp) / SKILL.name
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
            target = skill / "scripts/release.py"
            code, mark, tests = target.read_text().partition("\n# --- self-test")      # only the code is mutated
            if code.count(old) != 1:
                bad.append(label)
                print(f"SETUP ERROR  {label}: {code.count(old)} matches", flush=True)
                continue
            target.write_text(code.replace(old, new) + mark + tests)
            try:
                r = subprocess.run([sys.executable, "-B", str(target), "--self-test"], capture_output=True, text=True, timeout=120)
                lines = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith("FAIL") or "Error" in x]
                caught, why = r.returncode != 0, lines[0][:110] if lines else f"exit {r.returncode}"
            except subprocess.TimeoutExpired:
                caught, why = True, "timed out"
        if not caught:
            bad.append(label)
        print(f"{'caught' if caught else 'SURVIVED'}  {label}  ->  {why if caught else ''}", flush=True)
    print(f"{len(chosen) - len(bad)} of {len(chosen)} caught in {time.monotonic() - t0:.0f} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
