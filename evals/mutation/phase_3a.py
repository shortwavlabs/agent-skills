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
U = 'UNSETTLED = ("started", "partial", "failed", "unverified", "unknown")'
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
    ("a decision needs a qualified candidate", "            refuse(stops)\n            confirmed", "            confirmed"),
    # waivers
    ("a malformed date is refused", "    if parse(when) is None:", "    if False:"),
    ("a waiver is for its candidate", '        if w["candidate"] != rel["candidate"]["sha256"]:', "        if False:"),
    ("a waiver is for its result", '        elif w["covers"] != covered_by(rel, target):', "        elif False:"),
    ("a waiver expires", '        elif past(w["expires"], at):', "        elif False:"),
    ("not waivable", '        if kind == "gate" and (gate is None or not gate["waivable"]):', "        if False:"),
    # confirmations: the whole statement, for exactly this
    ("a waiver needs its confirmation", '        confirmed(a.owner_quote, a.by, f"waiving {a.target}", f"CONFIRM WAIVE {a.target} {covered_by(rel, a.target)[:12]} UNTIL {a.expires}")\n', ""),
    ("a waiver's words name its result", "CONFIRM WAIVE {a.target} {covered_by(rel, a.target)[:12]} UNTIL", "CONFIRM WAIVE {a.target} {(str(a.owner_quote).split() + [''] * 9)[3]} UNTIL"),
    ("a waiver's words name its target", 'f"CONFIRM WAIVE {a.target} {covered_by', 'f"CONFIRM WAIVE {(str(a.owner_quote).split() + [''] * 9)[2]} {covered_by'),
    ("a waiver's words name its end", "UNTIL {a.expires}\")", "UNTIL {str(a.owner_quote).split(' ')[-1]}\")"),
    ("the whole statement decides", 'if said(quote, by, scope) != " ".join(form.split()).casefold():', 'if " ".join(form.split()).casefold() not in said(quote, by, scope):'),
    ("the whole statement confirms a step", "CONFIRM.fullmatch(said(", "CONFIRM.search(said("),
    ("not only its beginning", "CONFIRM.fullmatch(said(", "CONFIRM.match(said("),
    ("words are required", "    if not quote or not quote.strip() or not by:", "    if False:"),
    ("the verb is the step's", '    if verb != item["action"]:', "    if False:"),
    ("the code is this one", "    if given != code:", "    if False:"),
    ("the destination is named", 'if item["id"] not in ids or set(ids)', "if set(ids)"),
    ("only this plan's destinations", 'or set(ids) - {d["id"] for d in plan["destinations"] if d["action"] == verb}:', "or False:"),
    ("only those with the verb", '{d["id"] for d in plan["destinations"] if d["action"] == verb}:', '{d["id"] for d in plan["destinations"]}:'),
    ("a decision's words are for this state", "{dig([basis(rel), rel['decisions']])[:12]}", "{dig([rel['product'], rel['decisions']])[:12]}"),
    ("a decision's words are not repeated after a stop", "{dig([basis(rel), rel['decisions']])[:12]}", "{dig([basis(rel)])[:12]}"),
    # publication approval
    ("the code depends on the plan", "code = dig([plan_sha, basis(rel)", 'code = dig(["", basis(rel)'),
    ("the code depends on setbacks", 'rel["decisions"], setbacks, bound, notes]', 'rel["decisions"], bound, notes]'),
    ("the code depends on decisions", 'rel["decisions"], setbacks, bound, notes]', "setbacks, bound, notes]"),
    ("the code depends on the target", 'rel["decisions"], setbacks, bound, notes]', 'rel["decisions"], setbacks, notes]'),
    ("the target's decisions", 'bound = [basis(other), other["decisions"], other["events"]]', 'bound = [basis(other), other["events"]]'),
    ("the code depends on what is shown", "setbacks, bound, notes]", "setbacks, bound]"),
    # one boundary
    ("one lock for all records", "            fcntl.flock(fd, fcntl.LOCK_EX)\n", ""),
    ("records live in one place", 'if rel != Path(rel).as_posix() or parts[:2] != tuple(RELEASES.split("/")) or len(parts) != 4 or Path(rel).suffix != ".json":', "if False:"),
    ("a record has one name", "if rel != Path(rel).as_posix() or parts", "if parts"),
    ("deeper records count", ".rglob(\"*.json\")", ".glob(\"*/*.json\")"),
    ("one build per product version", 'if (o["product"], o["product_version"]) == (rel["product"], rel["product_version"]) and any(s != "not-published" for _, s in destinations(o))]', "if False]"),
    ("another release's unresolved operation", 'if s in UNSETTLED and any(start is None', "if False and any(start is None"),
    ("the same address under another id", 'loose(start["target"]) == loose(p["target"]) or (', "False or ("),
    ("addresses are compared loosely to refuse", 'return target.strip().rstrip("/").casefold()', "return target"),
    ("the neighbours' operations stop a plan", " + unsettled_elsewhere(rel, plan, others)", ""),
    ("order counts this plan's starts", ' != done\n                   or not any(', ' != done\n                   or False and not any('),
    ("what was never published may move", 'if start is None or destination_state(rel, dest["id"]) == "not-published":', "if start is None:"),
    ("not published twice", 'if item["action"] != "update" or (last_start(rel, a.destination) or {}).get("plan") == sha:', "if False:"),
    ("a decision is needed", 'stops += [f"unqualified: {p}" for p in [decision_problem(rel)] if p]', "pass"),
    ("a decision is for this state", 'return None if last["basis"] == basis(rel) else', "return None if True else"),
    ("do-not-release stops", '    if last["decision"] != "release":', "    if False:"),
    ("the plan expires", 'if past(plan["valid_until"], at) else []', "if False else []"),
    ("artifacts are the candidate's", '        if s is None or s["sha256"] != a["sha256"]:', "        if False:"),
    ("copy and assets match", 'map(repo.state, plan["copy"] + plan["assets"])', "map(repo.state, [])"),
    ("the plan is for this release", '    if (plan["product_version"], ref["candidate"], ref["basis"])', "    if False and (0, 0, 0)"),
    ("the plan is for this product", '    if rel["product"] != plan["product"]:', "    if False:"),
    ("only release records count as neighbours", ' and record.get("kind") == "release":', ":"),
    ("an update stays where it was", 'stops += [p for d in plan["destinations"] for p in moved(rel, plan, d)]', "pass"),
    ("in order", "        if waiting:", "        if False:"),
    ("a withdrawn release stays withdrawn", '        elif there == "withdrawn":', "        elif False:"),
    ("a start is recorded", '        rel["events"].append(event)\n', ""),
    # partial publication and recovery
    *((f"unresolved: {x}", U, U.replace(f'"{x}"', '"-"')) for x in ("started", "partial", "failed", "unverified", "unknown")),
    ("unresolved destinations stop everything", 'if s in UNSETTLED and not (s == "partial" and d in recovering)]', "if False]"),
    ("only a partial one is recovered", 'not (s == "partial" and d in recovering)]', "not (d in recovering)]"),
    ("only the recovery's own", 'not (s == "partial" and d in recovering)]', 'not (s == "partial")]'),
    ("a publication does not recover", 'if plan["kind"] == "rollback-plan" or d["action"] == "correct")', "if True)"),
    ("a correction is alone", 'not (len(plan["destinations"]) == 1 and', "not (True and"),
    ("a correction is for a partial destination", 'destination_state(rel, d["id"]) == "partial"\n', "True\n"),
    ("a correction is of a publication", 'and start and start["plan_kind"] == "publication-plan"):', "and start):"),
    ("an unresolved finding is not a yes", '    if a.found in UNSETTLED:\n        raise', "    if False:\n        raise"),
    # partial failure
    ("an outcome needs a start", '        if e is None or e["event"] != "started":', "        if e is None:"),
    ("a publication is not a withdrawal", '(a.result == "withdrawn") != (e["plan_kind"] == "rollback-plan"):', "False:"),
    # rollback
    ("an address is part of the identity", '(start["target"], start["store_product_id"]), (dest["target"], plan["store_product_id"])', '(start["store_product_id"],), (plan["store_product_id"],)'),
    ("the store product is part of it", '(start["target"], start["store_product_id"]), (dest["target"], plan["store_product_id"])', '(start["target"],), (dest["target"],)'),
    ("the target's address is checked", '                stops += moved(other, plan, d, "the target\'s ")\n', ""),
    ("something newer at the address", 'loose(d["target"]) and start["at"] > since]', 'loose(d["target"]) and False]'),
    ("the target's notes are shown", '        notes += [f"target {n}" for n in more]\n', ""),
    ("something is published there", 'state[d["id"]] in (None, "not-published", "withdrawn"):', "state[d[\"id\"]] in ():"),
    ("a rollback goes on after its first step", 'if d["id"] not in done and state', "if state"),
    ("a finished rollback is finished", "    if len(done) == len(state):", "    if False:"),
    ("each withdrawal is confirmed", 'not in ("started", "published")]', 'not in ("started", "published", "withdrawn")]'),
    ("the target is unambiguous", '            o["version_label"] == other["version_label"]\n            or (', '            False\n            or ('),
    ("nor by its product version", '            or (o["product_version"] == other["product_version"] and any(', '            or (False and any('),
    ("the target is qualified now", 'for p in problems + [p for p', 'for p in [p for p'),
    ("the target was decided", '[p for p in [decision_problem(other)] if p] + unsettled(other)', "unsettled(other)"),
    ("the target is settled", '[p for p in [decision_problem(other)] if p] + unsettled(other)', "[p for p in [decision_problem(other)] if p]"),
    ("the target was published there", '                if destination_state(other, d["id"]) != "published":', "                if False:"),
    ("the withdrawn release is named", '    if (ref["version_label"], ref["candidate"]) != (rel', "    if False and (0, 0) != (rel"),
    ("a restore has a target", '        if d["action"] == "restore" and target is None:', "        if False:"),
    ("the target is named", '        if (target["version_label"], target["candidate"]) != (other', "        if False and (0, 0) != (other"),
    ("the target is another candidate", '        if other["candidate"]["sha256"] == rel["candidate"]["sha256"]:', "        if False:"),
    ("an unreadable neighbour is unknown", 'unread.append(f"unknown', 'str(f"unknown'),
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
                r = subprocess.run([sys.executable, "-B", str(target), "--self-test"], capture_output=True, text=True, timeout=30)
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
