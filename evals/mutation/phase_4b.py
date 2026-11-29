#!/usr/bin/env python3
"""Targeted mutation tests for external volume safety (Phase 4b). Each mutant must make budget.py's self-test fail.

    python3 evals/mutation/phase_4b.py [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was detected

Not run in CI. Detections are counted by kind: an assertion (a FAIL line), an exception, a timeout. Only the first shows that
a behaviour is asserted. Works on a temporary copy of one skill, one mutant at a time, removed afterwards.
"""
import collections
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent.parent / "skills/resource-budgeting"
A, B = "artifact_ops.py", "budget.py"
M = [
    (A, "identity is compared", 'if found == rec["id"] else', "if True else"),
    (A, "a mount boundary is needed", "or not os.path.isdir(mount) or not boundary(mount, volumes):", "or not os.path.isdir(mount):"),
    (A, "a missing mount point is absent", '            return "absent", "its mount point is not there"', '            return "verified", ""'),
    (A, "a nested mount is another volume", "if volumes.device(at) != volumes.device(mount):", "if False:"),
    (A, "a path stays under its mount", 'if not (path == mount or path.startswith(mount.rstrip("/") + "/")):', "if False:"),
    (A, "a symlink redirects nothing", "if os.path.realpath(path) != path:", "if False:"),
    (A, "a device number is not a volume", "volumes.device(a) == volumes.device(b) and ident(a) == ident(b)", "volumes.device(a) == volumes.device(b)"),
    (A, "a local location stays local", '("verified", "local") if same_volume(anchor(path), home, volumes) else', '("verified", "local") if True else'),
    (A, "earlier: on another volume", "if not same_volume(anchor(path), home, volumes):", "if False:"),
    (A, "earlier: nothing mounted", "if unmounted_folder(path, home, volumes):\n                return", "if False:\n                return"),
    (A, "earlier: gone", "if not inside and not os.path.lexists(path):", "if False:"),
    (A, "earlier: another directory", "if not inside and ino is not None and os.lstat(path).st_ino != ino:", "if False:"),
    (A, "a failed query is unverifiable", 'return "unverifiable", str(e)', 'return "verified", str(e)'),
    (A, "an unmounted folder is not registered", "        if unmounted_folder(path, home, volumes):\n            raise", "        if False:\n            raise"),
    (A, "a marker needs approval", "            if not marker:\n", "            if False:\n"),
    (A, "a marker is a plain file there", "if not stat.S_ISREG(st.st_mode) or", "if False and"),
    (B, "nothing before the guard", "            if guard.problem():\n                return refuse", "            if False:\n                return refuse"),
    (B, "named paths keep their volume", "if n != p and meant and meant[2] and meant != held:", "if False:"),
    (B, "occupancy asks first", "    guard = Guard.everything(proj, pdata)\n    guard.check()\n", "    guard = Guard.everything(proj, pdata)\n"),
    (B, "once more before the start", "    lost = guard.problem() if guard else None                       # once more", "    lost = None                       # once more"),
    (B, "at every look", "                    lost = guard.problem() if guard else None\n                    if lost:", "                    lost = None\n                    if lost:"),
    (B, "before the result is judged", "    lost = lost or (guard.problem() if guard else None)\n    if not lost:", "    if not lost:"),
    (B, "after the last measurement", '        lost = guard.problem() if guard else None\n        if lost:\n            s["end"]', '        lost = None\n        if lost:\n            s["end"]'),
    (B, "lost is never compliant", '[f"{lost}: compliance is not established"] if lost else []', "[]"),
    (B, "without limits too", "    if monitor is None and not task and not lost:", "    if monitor is None and not task:"),
    (B, "free space of a lost volume is unknown", "last = None if lost else free(p)", "last = free(p)"),
    (B, "the reservation stays", ' or "volume_lost" in op)', ")"),
    (B, "settling needs the volume", '            if lost and (reference is None or reference["source"] != "owner-session"):\n                raise SystemExit(f"refused: {lost}', '            if False:\n                raise SystemExit(f"refused: {lost}'),
    (B, "not mounted is not gone", "        if lost:                                                    # before", "        if False:                                                    # before"),
    (B, "nor eligible", "    if lost:\n        return [str(lost)]", "    if False:\n        return [str(lost)]"),
    (B, "an identity change needs the owner", '        if known or rec["method"] == "marker":', "        if False:"),
    (B, "a marker needs the owner's words", '        need_owner("writing a marker file in this location", reference)', "        pass"),
    (B, "unregistered, nothing mounted", "                    if ops.unmounted_folder(p, os.path.realpath(led.root), led.volumes or ops.VOLUMES):", "                    if False:"),
]


def main() -> int:
    chosen = [m for m in M if not sys.argv[1:] or any(f in m[1] for f in sys.argv[1:])]
    kinds, bad, t0 = collections.Counter(), [], time.monotonic()
    for name, label, old, new in chosen:
        with tempfile.TemporaryDirectory(prefix="mutation-") as tmp:
            skill = Path(tmp) / SKILL.name
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
            target = skill / "scripts" / name
            code, mark, tests = target.read_text().partition("\n# --- self-test")
            if code.count(old) != 1:
                bad.append(label)
                print(f"SETUP ERROR  {label}: {code.count(old)} matches", flush=True)
                continue
            target.write_text(code.replace(old, new) + mark + tests)
            try:
                r = subprocess.run([sys.executable, "-B", str(skill / "scripts" / B), "--self-test"], capture_output=True, text=True, timeout=120)
                fails = [x for x in r.stdout.splitlines() if x.startswith("FAIL") and "EXCEPTION" not in x]
                kind = "survived" if r.returncode == 0 else "assertion" if fails else "exception"
                why = fails[0][:100] if fails else (r.stderr.strip().splitlines() or [""])[-1][:100]
            except subprocess.TimeoutExpired:
                kind, why = "timeout", ""
        kinds[kind] += 1
        if kind == "survived":
            bad.append(label)
        print(f"{kind}  {label}  ->  {why}", flush=True)
    print(f"{len(chosen) - len(bad)} of {len(chosen)} detected ({dict(kinds)}) in {time.monotonic() - t0:.0f} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
