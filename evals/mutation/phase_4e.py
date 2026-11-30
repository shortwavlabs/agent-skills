#!/usr/bin/env python3
"""Targeted mutation tests for shared resource accounting (Phase 4e). Each mutant must make budget.py's self-test fail, or that of
artifact_ops.py where it is marked so.

    python3 evals/mutation/phase_4e.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

"c:" are those of the review corrections, run by themselves; four earlier ones of code that the corrections replaced went with it. The results of
the first campaign (35) stand at 8bf153a. "d:" are those of the last boundary corrections, again by themselves; one of "c:" went with the code they
replaced. The results of "c:" (18) stand at bf52143.

Not run in CI. Uses the harness of phase_4b.py, with the gates of phase_4c.py: nothing is mutated unless both unmutated self-tests pass, every
attempt is written to the log before it is launched, and none is launched past the limit. Detections are counted by kind; a mutant that
does not apply is invalid, never a detection. Some mutants of phase_4b.py name code that this phase replaced; their results stand at its revisions.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402

A, B = harness.A, harness.B
harness.M = [
    ("a:" + A, "left out by name only", "in names or (st.st_dev, st.st_ino) in left_out)", "in names)"),
    (B, "one accounting, by name only", "            if os.path.samestat(os.stat(p), os.stat(top)):", "            if False:"),
    (B, "a private one inside", "            raise SystemExit(f\"refused: {path} is in the shared location", "            return SystemExit(f\"refused: {path} is in the shared location"),
    (B, "around a private one", "                if lies_in(p, real):\n", "                if False:\n"),
    (B, "registered without the owner", '    check_reference(need_owner("a shared location, or what it was charged,", reference))\n', ""),
    (B, "a second registration re-bases", "        if s and not rebase:\n", "        if False:\n"),
    (B, "registered under an operation", "            if busy:\n", "            if False:\n"),
    (B, "not carved out of private occupancy", '    without = {"exclude": [s["path"] for s in out]} if out else {}', "    without = {}"),
    (B, "carved out unverified", "    guard.entries += [(Path(s[\"path\"]), s, s[\"volume\"]) for s in out]\n", ""),
    (B, "nested ones are not carved out", '            [(s["path"], [s["path"]], inner(pdata, s["path"])) for s in shared]', '            [(s["path"], [s["path"]], []) for s in shared]'),
    (B, "only the named one is declared", "(s is closest or lies_in(s[\"path\"], p))", "s is closest"),
    (B, "growth between operations is charged", 'else "charged" if others or not begins else "unattributed"', 'else "charged"'),
    (B, "coincident growth is nobody's", 'else "charged" if others or not begins else "unattributed"', 'else "charged" if not begins else "unattributed"'),
    (B, "shrinkage refunds", "        s[kind] += abs(value - last)\n", "        s[kind] += abs(value - last)\n        s[\"charged\"] = max(0, s[\"charged\"] + min(0, value - last))\n"),
    (B, "an interval is charged to each", '    added = 0\n    if value is not None and last is not None:', '    added = 0\n    last = s["baseline"] if ident and not begins else last\n    if value is not None and last is not None:'),
    (B, "unknown is zero", '        s["unknown"].append(ident)\n', "        pass\n"),
    (B, "unknown although covered", "(not others if value is None else", "(True if value is None else"),
    (B, "a later measurement fills it in", '    if value is not None or not others:                             # another', '    if value is not None:                             # another'),
    (B, "an ended one is never at work", 'or (unresolved(o) and o.get("process_group") != "empty"))', ")"),
    (B, "settling knows what it did", "                        observe(pdata, s, None, mirror[\"id\"])\n", "                        pass\n"),
    (B, "the charge is not retained storage", '(("retained_gib", occ["retained"] + charge, True)', '(("retained_gib", occ["retained"], True)'),
    (B, "the parts are added", "max(now_[k] - self.first[k] for k in now_)", "sum(now_[k] - self.first[k] for k in now_ if k is not None)"),
    (B, "only the growth of all together", "max(now_[k] - self.first[k] for k in now_)", "now_[None] - self.first[None]"),
    (B, "gone is empty", '                    state, why = "absent", f"the directory of this shared', '                    continue\n                    state, why = "absent", f"the directory of this shared'),
    (B, "replaced is the same", '                    if os.lstat(p).st_ino == w["ino"]:', "                    if os.lstat(p):"),
    (B, "its place is not kept with the operation", "x if \"ino\" in x else None, x[\"volume\"]", "None, x[\"volume\"]"),
    (B, "overlap is not marked", "    return at_start + (ids[ids.index(ident) + 1:] if ident in ids else [])", "    return at_start"),
    (B, "growth of it is in a sum", "             and not o[\"storage\"].get(\"shared\")]", "             ]"),
    (B, "a class makes it eligible", "    if w.get(\"storage_class\") in CLASSES[:5]:", "    if False:"),
    (B, "a workspace takes it along", 'lies_in(s["path"], w["path"])]', "False]"),
    (B, "carved out of a shared one unverified", "if x not in shared and x[\"path\"] in inner(pdata, s[\"path\"])]", "if False]"),
    (B, "c: the accounting at the end is not asked", "retained = retained_now(proj, pdata, measure) if monitor and not lost else None", "retained = None"),
    (B, "c: only for what declared it", "retained_now(proj, pdata, measure) if monitor and not lost else None", "retained_now(proj, pdata, measure) if monitor and declared and not lost else None"),
    (B, "c: an estimate is a verdict", '        if occ.get("estimated") and occ["retained"] + charge > limit:', "        if False:"),
    (B, "c: measured before it is said to have ended", '            mirror.update(status="stopped", **', '            mirror.update(**'),
    (B, "c: the projection is a verdict", '("retained_gib", monitor.retained, own)', '("retained_gib", monitor.retained, max(own, most))'),
    (B, "c: a charge is counted beside its reservation", 'used = min(left, remaining(o)) ', 'used = 0 '),
    (B, "c: the floor is its own reservation", "new_bytes, guard.check, (lambda: declared.pool) if declared else None)", "new_bytes, guard.check)"),
    (B, "c: what grows there is scratch", '"scratch_gib": m.get("private", grown)}', '"scratch_gib": grown}'),
    (B, "c: a level that is reached hides it", '    if unknown and hard and RANK[verdict] < RANK["needs-authorization"]:', "    if False:"),
    (B, "c: an unknown verdict starts", '                    if verdict == "unknown" or RANK[verdict]', "                    if RANK[verdict]"),
    (B, "c: a reassessment level refuses", 'worse("unknown" if hard else "reassess",', 'worse("unknown",'),
    (B, "c: logical sizes of everything", 'self.logical = self.logical if name else m["logical"]', 'self.logical = (self.logical or 0) + m["logical"]'),
    (B, "c: the highest is the end", 'combined_peak=None if most is None else max(0, most))', 'combined_peak=None if most is None else max(0, growth))'),
    (B, "c: on any mount", "                return volumes.mount(x, False) == held\n", "                return True\n"),
    (B, "c: gone is a mount", "                if not os.path.lexists(x):\n                    return True\n", ""),
    (B, "c: another name is accepted", "                if inside != top and top not in inside.parents and lies_in(inside, top):", "                if False:"),
    (B, "c: what was not observed is not said", '            missed.append(f"not observed', '            str(f"not observed'),
    (B, "d: an estimate stands on nothing", "        occ = occupancy(proj, pdata, measure)                       # an estimate", "        occ = estimated(pdata) or occupancy(proj, pdata, measure, True)  #"),
    (B, "d: only a limit refuses it at once", "if limits or isinstance(e, ops.NotWithin):  #", "if limits:  #"),
    (B, "d: only a limit refuses it", "if limits or workspace or isinstance(e, ops.NotWithin):", "if limits or workspace:"),
    (B, "d: what cannot be read hides it", "failed = e if failed is None or isinstance(e, ops.NotWithin) else failed", "failed = failed or e"),
    (B, "d: not established is merely unread", "raise ops.NotWithin(str(e)) from None", "raise"),
]


def gated() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True, type=Path)
    ap.add_argument("--limit", required=True, type=int)
    ap.add_argument("labels", nargs="*")
    a = ap.parse_args()

    def before(label: str) -> bool:
        done = len(a.log.read_text().splitlines()) if a.log.exists() else 0
        if done >= a.limit:
            return False
        with a.log.open("a") as f:
            f.write(label + "\n")
        return True
    for script in (A, B):
        r = subprocess.run([sys.executable, "-B", str(harness.SKILL / "scripts" / script), "--self-test"], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("an unmutated self-test fails: nothing was mutated\n" + r.stdout[-500:])
    return harness.main(a.labels, before)


if __name__ == "__main__":
    sys.exit(gated())
