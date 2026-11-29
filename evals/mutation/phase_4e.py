#!/usr/bin/env python3
"""Targeted mutation tests for shared resource accounting (Phase 4e). Each mutant must make budget.py's self-test fail, or that of
artifact_ops.py where it is marked so.

    python3 evals/mutation/phase_4e.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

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
    (B, "an unknown charge permits", '                    if "retained_gib" in limits and charges(pdata)[1]:\n', "                    if False:\n"),
    (B, "the parts are added", "max(now_[k] - self.first[k] for k in now_)", "sum(now_[k] - self.first[k] for k in now_ if k is not None)"),
    (B, "only the growth of all together", "max(now_[k] - self.first[k] for k in now_)", "now_[None] - self.first[None]"),
    (B, "a linked file is counted twice", "m = self.measure(paths, exclude=without, also=also)", "m = self.measure(paths, exclude=without, also=set())"),
    (B, "a size that mixes them is recorded", '    s.update(end=read.get("") if s["end"] is not None else None,', "    s.update("),
    (B, "what was read before the loss is kept", "    read, growth = {} if lost else declared.now,", "    read, growth = declared.now,"),
    (B, "gone is empty", '                    state, why = "absent", f"the directory of this shared', '                    continue\n                    state, why = "absent", f"the directory of this shared'),
    (B, "replaced is the same", '                    if os.lstat(p).st_ino == w["ino"]:', "                    if os.lstat(p):"),
    (B, "its place is not kept with the operation", "x if \"ino\" in x else None, x[\"volume\"]", "None, x[\"volume\"]"),
    (B, "overlap is not marked", "    return at_start + (ids[ids.index(ident) + 1:] if ident in ids else [])", "    return at_start"),
    (B, "growth of it is in a sum", "             and not o[\"storage\"].get(\"shared\")]", "             ]"),
    (B, "a class makes it eligible", "    if w.get(\"storage_class\") in CLASSES[:5]:", "    if False:"),
    (B, "a workspace takes it along", 'lies_in(s["path"], w["path"])]', "False]"),
    (B, "carved out of a shared one unverified", "if x not in shared and x[\"path\"] in inner(pdata, s[\"path\"])]", "if False]"),
]

if __name__ == "__main__":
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
    sys.exit(harness.main(a.labels, before))
