#!/usr/bin/env python3
"""Targeted mutation tests for the static inventory (Phase 4c). Each mutant must make inventory.py's self-test fail.

    python3 evals/mutation/phase_4c.py [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. Uses the harness of phase_4b.py: one mutant at a time on a temporary copy of the skill; detections are counted by kind
(an assertion, an exception, a timeout), and a mutant that does not apply is a SETUP ERROR, never a detection. Nothing is mutated unless
the unmutated self-test passes: on a failing baseline every mutant would look detected.
"""
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402

I, A = "inventory.py", "artifact_ops.py"
harness.SKILL, harness.B = harness.SKILL.parent / "workspace-housekeeping", I
harness.M = [
    (I, "starts a process", "        self.records()\n        self.configuration()", '        __import__("subprocess").run(["/bin/sh", "-c", ":"], env={})\n        self.records()\n        self.configuration()'),
    (I, "runs configuration", "        self.secrets = [", '        [exec(open(os.path.join(self.root, p)).read(), {}) for p in self.programs if p.endswith(".py")]\n        self.secrets = ['),
    (I, "opens a secret file", "        for name in VARIABLES:", '        if there(os.path.join(self.root, ".env")) is True:\n            open(os.path.join(self.root, ".env")).close()\n        for name in VARIABLES:'),
    (I, "writes something", "        self.records()\n        self.configuration()", '        os.makedirs(os.path.join(self.root, ".cache-index"), exist_ok=True)\n        self.records()\n        self.configuration()'),
    (I, "reads another variable", "        for name in VARIABLES:", '        self.environ.get("AWS_SECRET_ACCESS_KEY")\n        for name in VARIABLES:'),
    (I, "follows a linked folder", "or os.path.realpath(path) != path:\n                raise Unknown(\"not a plain", "or False:\n                raise Unknown(\"not a plain"),
    (I, "shows what looks like a secret", "    return \"/\".join(WITHHELD if SECRET_SHAPE.search(p)", "    return \"/\".join(WITHHELD if False"),
    (I, "shows a value of any shape", "plain, SHAPES.get(row, WORD), raw[key])", "plain, WORD, raw[key])"),
    (I, "takes any text as a path", "or not value.isprintable() or re.search(r\"://|[$`*?<>|\\\"';~]|%\\w\", value) \\\n            or any(SECRET_SHAPE.search(p) for p in value.split(\"/\")):", ":"),
    (I, "committed is ignored", "        if committed:\n", "        if False:\n"),
    (I, "a record that names it is ignored", "        elif named:\n", "        elif False:\n"),
    (I, "a name is enough for class 5", '((not e["marker"], "no marker file', '((False, "no marker file'),
    (I, "records need not be complete", '(not self.records_complete, "the project', '(False, "the project'),
    (I, "unknown is compatible", '"unknown" if "unknown" in results or "equal" not in results else', '"unknown" if "equal" not in results else'),
    (I, "a registered volume is not asked", "        if held:\n            return", "        if False:\n            return"),
    (I, "looks into an unverified folder", ' if self.place(path)[0] == "verified" else None', ""),
    (A, "a measurement without a limit", "max_entries is not None and out[\"entries\"] > max_entries", "False"),
]

if __name__ == "__main__":
    baseline = subprocess.run([sys.executable, "-B", str(harness.SKILL / "scripts" / I), "--self-test"], capture_output=True, text=True)
    if baseline.returncode != 0:
        sys.exit("the unmutated self-test fails: nothing was mutated\n" + baseline.stdout[-500:])
    sys.exit(harness.main())
