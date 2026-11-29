#!/usr/bin/env python3
"""Targeted mutation tests for the static inventory (Phase 4c). Each mutant must make inventory.py's self-test fail.

    python3 evals/mutation/phase_4c.py --log FILE --limit N [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. Uses the harness of phase_4b.py: one mutant at a time on a temporary copy of the skill; detections are counted by kind (an
assertion, an exception, a timeout); a mutant that does not apply is invalid, never a detection. Nothing is mutated unless the unmutated
self-test passes. Every attempt is written to the log before it is launched, and none is launched past the limit: the log is kept across
runs, outside the repository. "c: " are those of the review corrections, "m: " of the measurement corrections. The earlier 17 of 17 stand at the code of 4aa33b4; those of code
that the corrections replaced went with it.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase_4b as harness  # noqa: E402

I, A = "inventory.py", "artifact_ops.py"
harness.SKILL, harness.B = harness.SKILL.parent / "workspace-housekeeping", I
harness.M = [
    (I, "starts a process", "        self.configuration()\n", '        __import__("subprocess").run(["/bin/sh", "-c", ":"], env={})\n        self.configuration()\n'),
    (I, "writes something", "        self.configuration()\n", '        os.makedirs(os.path.join(self.root, ".cache-index"), exist_ok=True)\n        self.configuration()\n'),
    (I, "a registered volume is not asked", "        if held:\n            state =", "        if False:\n            state ="),
    (I, "runs configuration", "        self.secrets = [", '        [exec(open(os.path.join(self.root, p)).read(), {}) for p in self.programs if p.endswith(".py")]\n        self.secrets = ['),
    (I, "opens a secret file", "        for name in VARIABLES:", '        if there(os.path.join(self.root, ".env")) is True:\n            open(os.path.join(self.root, ".env")).close()\n        for name in VARIABLES:'),
    (I, "reads another variable", "        for name in VARIABLES:", '        self.environ.get("AWS_SECRET_ACCESS_KEY")\n        for name in VARIABLES:'),
    (I, "follows a linked folder", "or os.path.realpath(path) != path:\n                raise Unknown(\"not a plain", "or False:\n                raise Unknown(\"not a plain"),
    (I, "shows what looks like a secret", "    return \"/\".join(WITHHELD if SECRET_SHAPE.search(p)", "    return \"/\".join(WITHHELD if False"),
    (I, "takes any text as a path", "or not value.isprintable() or re.search(r\"://|[$`*?<>|\\\"';~]|%\\w\", value) \\\n            or any(SECRET_SHAPE.search(p) for p in value.split(\"/\")):", ":"),
    (I, "a record that names it is ignored", "        elif named:\n", "        elif False:\n"),
    (I, "looks into an unverified folder", ' if self.place(path)[0] == "verified" else None', ""),
    (A, "a measurement without a limit", "max_entries is not None and out[\"entries\"] + out[\"vanished\"] >= max_entries", "False"),
    (I, "c: the index shows what is not in history", "(inside, \"whether HEAD or history", "(inside and self.indexed is None, \"whether HEAD or history"),
    (I, "c: a marker is enough for class 5", "            cls, why = 8, [x for x in (", "            cls, why = 5 if e[\"marker\"] else 8, [x for x in ("),
    (I, "c: what is not there can be compatible", "if not rows or not here else", "if not rows else"),
    (I, "c: a registration shows what holds now", '    if name in REGISTERED and result != "unknown":', "    if False:"),
    (I, "c: the caller replaces the project's pin", "    if observed is not None and caller is not None and caller != observed and observed not in caller.split():", "    if False:"),
    (I, "c: n/a drops a requirement", 'if observed is not None else "not applicable, by the caller"', 'if False else "not applicable, by the caller"'),
    (I, "c: reads through a nested mount", '            raise Unknown(f"its folder is {state}: {why}")', "            pass"),
    (I, "c: reads a file that something is mounted over", "            if not ops().same_volume(path, os.path.dirname(path), volumes):", "            if False:"),
    (I, "c: measures across a mount", ', LIMITS["seconds"], lambda x: self.volumes.mount(x, False) == mount)', ', LIMITS["seconds"])'),
    (I, "c: not asked just before measuring", "            if not self.here(path):\n                return", "            if False:\n                return"),
    (I, "c: not asked just after", "            if not self.here(path) or self.volumes.mount(path) != mount:", "            if False:"),
    (I, "c: a register anywhere", ' or not any(r.startswith(x + "/") for x in roots):', ":"),
    (I, "c: a malformed record is used", 'w["retention"] not in RETENTIONS or ', ""),
    (A, "m: a mounted file is counted", "        allowed(path)\n        out[", "        out["),
    (A, "m: the whole folder is listed first", "                    for entry in it:\n                        bounded()", "                    for entry in list(it):\n                        bounded()"),
    (A, "m: what vanishes is not limited", "out[\"entries\"] + out[\"vanished\"] >= max_entries", "out[\"entries\"] >= max_entries"),
    (A, "m: a guard that cannot ask is a vanished folder", "        except OSError:                                             # never", "        except ValueError:                                             # never"),
    (I, "m: a symlink's target is asked", "self.volumes.mount(x, False) == mount", "self.volumes.mount(x) == mount"),
    (I, "c: the caller's text is repeated", '{None: None, "n/a": "n/a"}.get(caller.get(r), "given")', "caller.get(r)"),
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
    baseline = subprocess.run([sys.executable, "-B", str(harness.SKILL / "scripts" / I), "--self-test"], capture_output=True, text=True)
    if baseline.returncode != 0:
        sys.exit("the unmutated self-test fails: nothing was mutated\n" + baseline.stdout[-500:])
    sys.exit(harness.main(a.labels, before))
