#!/usr/bin/env python3
"""Targeted mutation tests: only a run's own established scratch is a candidate, and none that holds a repository. Each mutant must make budget.py's self-test fail.

    python3 evals/mutation/classification.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. The harness and the gates of phase_4e.py: passing baselines, every attempt logged before it is launched, none past the limit.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402
import phase_4e  # noqa: E402

B = harness.B
M = [
    (B, "a registration establishes a class", '        out.append("its class is not established', '        str("its class is not established'),
    (B, "a declared class establishes one", '    else:\n        out.append("its class is not established', '    elif w.get("storage_class") not in CLASSES[5:]:\n        out.append("its class is not established'),
    (B, "ownership is taken at the record's word", "        out += ops.scratch_problems(", "        [] and ops.scratch_problems("),
    (B, "an interrupted removal is not one", 'resuming=w["state"] == "cleanup-failed")', "resuming=False)"),
    (B, "a repository protects nothing", "if here & REPOSITORY or {", "if {"),
    (B, "a bare repository is a folder", ' or {"head", "objects", "refs"} <= here:', ":"),
    (B, "a repository at its top is asked", "for top in Path(path).parents:", "for top in (Path(path), *Path(path).parents):"),
]

if __name__ == "__main__":
    harness.M = M
    sys.exit(phase_4e.gated())
