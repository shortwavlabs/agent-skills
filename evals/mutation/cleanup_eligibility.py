#!/usr/bin/env python3
"""Targeted mutation tests for what a registration cannot override: git, paths in records, other registrations, the lock of the release records.

    python3 evals/mutation/cleanup_eligibility.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. The harness and the gates of phase_4e.py: passing baselines, every attempt logged before it is launched, none past the limit.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402
import phase_4e  # noqa: E402

A, B = "a:" + harness.A, harness.B
M = [
    (B, "git is not asked", "        if _in_git(real):\n", "        if False:\n"),
    (B, "a staged deletion is forgotten", '"-z", "--with-tree=HEAD", *spec)', '"-z", *spec)'),
    (B, "the environment says which repository", 'if not k.startswith("GIT_")}', "if True}"),
    (B, "what git could not read is nothing", "            if r is None or r.returncode:\n                raise", "            if r is None or r.returncode:\n                continue\n                raise"),
    (B, "a path in a text is no name", 'ops.names(text, os.path.relpath(real, root), real)', "False"),
    (B, "what contains it does not name it", " or any(ops.names(text, *a, True) for a in around)", ""),
    (B, "evidence in it does not protect", 'rec.get("id") != w["id"] and (lies_in(p, real) or', 'rec.get("id") != w["id"] and (False or'),
    (B, "evidence around it does not protect", "or (lies_in(real, p) and not lies_in(root, p))", "or False"),
    (B, "an error is an absence", "        except OSError as e:\n            raise module(\"artifact_ops\").Unmeasurable(f\"{os.path.relpath(p, root)}: {e.strerror}\") from None", "        except OSError:\n            return None"),
    (B, "a lock that cannot be taken is none", '            why = f"the lock of the release records of this checkout cannot be taken ({e})"', "            why = None"),
    (A, "another case is another path", "re.search(pattern, text, re.IGNORECASE)", "re.search(pattern, text)"),
]

if __name__ == "__main__":
    harness.M = M
    sys.exit(phase_4e.gated())
