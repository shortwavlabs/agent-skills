#!/usr/bin/env python3
"""Targeted mutation tests for the release-record protection of scratch removal. Each mutant must make budget.py's self-test fail.

    python3 evals/mutation/release_protection.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. The harness and the gates of phase_4e.py: passing baselines, every attempt logged before it is launched, none past the limit.
`release.py` is not in the copy that is mutated: what it says is in evals/demos/cross_skill.py, against which no mutant is run.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402
import phase_4e  # noqa: E402

B = harness.B
M = [
    (B, "release records are not asked", "released, more, bytes_ = release_records(proj.root, fail)", "released, more, bytes_ = set(), [], set()"),
    (B, "their paths protect nothing", '"release" for x in released}', '"release" for x in ()}'),
    (B, "what a record needs is not followed", 'for key in RELEASES.get(record_["kind"], ()):', "for key in ():"),
    (B, "a changed manifest is the same", "        if sha and hashlib.sha256(raw).hexdigest() != sha:", "        if False:"),
    (B, "a record that is evidence is not followed", "                read(root / where, named=True)\n", "                pass\n"),
    (B, "ignored files are not searched", '("--no-exclude-standard", ["--", "*.json"])', '("--exclude-standard", ["--", "*.json"])'),
    (B, "only JSON names are searched", ', ("-I", [])):', ",):"),
    (B, "what git could not read is nothing", "r.returncode not in (0, 1) or r.stderr else r", "r.returncode not in (0, 1) else r"),
    (B, "anything may lie in ops/releases", "    if unnamed - paths:\n", "    if False:\n"),
    (B, "only the branch that is checked out", "if tips else ():", "if False else ():"),
    (B, "its contents are not looked into", 'if contents and not out and w.get("run_owned")', 'if False and not out and w.get("run_owned")'),
    (B, "a folder's digest is never found", "    for top in tops if digests else ():", "    for top in ():"),
    (B, "asked once", "since = cleanup_blockers(proj, pdata, w) if clear else []", "since = []"),
    (B, "the records' lock is not respected", "        if not free:\n", "        if False:\n"),
]

if __name__ == "__main__":
    harness.M = M
    sys.exit(phase_4e.gated())
