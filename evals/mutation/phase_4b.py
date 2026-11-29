#!/usr/bin/env python3
"""Targeted mutation tests for external volume safety (Phase 4b). Each mutant must make budget.py's self-test fail, or that of
artifact_ops.py where the mutant names it. "c:" are those of the review corrections; six earlier ones of code that the corrections
replaced went with it (their results stand at abc871d).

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
    (A, "a symlink redirects nothing", "if os.path.realpath(path) != path:", "if False:"),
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
    (B, "occupancy asks first", "    guard = Guard.everything(proj, pdata)\n    guard.check()\n", "    guard = Guard.everything(proj, pdata)\n"),
    (B, "once more before the start", "    lost = guard.problem() if guard else None                       # once more", "    lost = None                       # once more"),
    (B, "at every look", "                    lost = guard.problem() if guard else None\n                    if lost:", "                    lost = None\n                    if lost:"),
    (B, "before the result is judged", "    lost = lost or (guard.problem() if guard else None)\n    if not lost:", "    if not lost:"),
    (B, "lost is never compliant", '[f"{lost}: compliance is not established"] if lost else []', "[]"),
    (B, "without limits too", "    if monitor is None and not task and not lost:", "    if monitor is None and not task:"),
    (B, "the reservation stays", ' or "volume_lost" in op)', ")"),
    (B, "settling needs the volume", '            if lost and (reference is None or reference["source"] != "owner-session"):\n                raise SystemExit(f"refused: {lost}', '            if False:\n                raise SystemExit(f"refused: {lost}'),
    (B, "not mounted is not gone", "        if lost:                                                    # before", "        if False:                                                    # before"),
    (B, "nor eligible", "    if lost:\n        return [str(lost)]", "    if False:\n        return [str(lost)]"),
    (B, "an identity change needs the owner", '        if known or rec["method"] == "marker":', "        if False:"),
    (B, "a marker needs the owner's words", '        need_owner("writing a marker file in this location", reference)', "        pass"),
    (B, "unregistered, nothing mounted", "                    if ops.unmounted_folder(p, os.path.realpath(led.root), led.volumes or ops.VOLUMES):", "                    if False:"),
    (B, "c: free space is read before that check", "        for p in monitor.volumes if monitor else ():\n            with contextlib.suppress(ops.Unmeasurable):\n                last[p] = free(p)\n        lost = guard.problem() if guard else None\n",
     "        lost = guard.problem() if guard else None\n        for p in monitor.volumes if monitor else ():\n            with contextlib.suppress(ops.Unmeasurable):\n                last[p] = free(p)\n"),
    (B, "c: nothing of that sequence is kept", "            m, last = None, {}\n    end", "            pass\n    end"),
    (B, "c: nor its free space alone", "            m, last = None, {}\n    end", "            m = None\n    end"),
    (B, "c: preflight: the last reading", "                                      new_bytes, guard.check)\n                if guard:\n                    guard.check()\n", "                                      new_bytes, guard.check)\n"),
    (B, "c: preflight: before headroom is judged", "                if guard:\n                    guard.check()                                   # after", "                if False:\n                    guard.check()                                   # after"),
    (B, "c: a look: free space", "        self.verify()\n        for p, f in read.items():", "        for p, f in read.items():"),
    (B, "c: a look: sizes", "        self.verify()\n        self.scans", "        self.scans"),
    (B, "c: a look: its cause", "lost = e if isinstance(e, ops.VolumeUnavailable) else guard.problem() if guard else None", "lost = None"),
    (A, "c: nothing is mounted in between", "        if volumes.mount(at) != held:", "        if False:"),
    (A, "c: local is one mount", "    return volumes.mount(a) == volumes.mount(b)", "    return os.lstat(a).st_dev == os.lstat(b).st_dev"),
    (A, "c: which part is mounted", '        if held[2] != rec.get("root", "/"):', "        if False:"),
    (A, "c: the marker is in that mount", "or volumes.mount(rec[\"marker\"]) != held or", "or"),
    (A, "c: a redirection without an identity", '            return ("wrong", "its path now passes through a symlink") if rec else \\', '            return ("wrong", "its path now passes through a symlink") if rec else ("verified", "local") if True else \\'),
    (A, "c: no topology, no registration", "    except (OSError, Unmeasurable) as e:\n        raise VolumeUnavailable(path", "    except OSError as e:\n        raise VolumeUnavailable(path"),
    ("a:" + A, "c: exactly one entry", "    if len(ident) != 1 or len(found) != 1:", "    if not found:"),
    ("a:" + A, "c: removal: over it", "        if not problems and volumes.mount(path) != held:", "        if False:"),
    ("a:" + A, "c: removal: in it", "                if volumes.mount(entry.path) != held:", "                if False:"),
    (B, "c: a redirected location is checked as registered", "if meant[2] and meant != held else []) + [meant]", "if meant[2] and meant != held else [])"),
    (B, "c: and what it leads to", "                entries += ([(p, None, meant[2])] if meant[2] and meant != held else []) + [meant]", "                entries += [meant]"),
    (B, "c: a workspace as registered", '        return cls(proj, [(Path(os.path.abspath(proj.root / w["path"])), w, w.get("volume"))])', '        return cls(proj, [(Path(os.path.realpath(w["path"])), w, w.get("volume"))])'),
    (B, "c: the volumes it began on", '[(Path(x["path"]), None, x["volume"]) for x in began]', '[x for x in locations(proj, proj.load()) if any(str(x[0]) == y["path"] for y in began)]'),
    (B, "c: an earlier one is not guessed", ' if proj and began else \\\n                "the volumes it began on were not recorded with it"', ' if proj and began else \\\n                None'),
    (B, "c: an interrupted one too", 'if "volume_lost" in op or (began and not ended):', 'if "volume_lost" in op:'),
]


def main(labels=None, before=None) -> int:
    """`before(label)` is asked before each attempt; when it says no, nothing more is launched."""
    labels = sys.argv[1:] if labels is None else labels
    chosen = [m for m in M if not labels or any(f in m[1] for f in labels)]
    kinds, bad, t0 = collections.Counter(), [], time.monotonic()
    for name, label, old, new in chosen:
        with tempfile.TemporaryDirectory(prefix="mutation-") as tmp:
            skill = Path(tmp) / SKILL.name
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
            runs = A if name.startswith("a:") else B
            target = skill / "scripts" / name.removeprefix("a:")
            code, mark, tests = target.read_text().partition("\n# --- self-test")
            if code.count(old) != 1:
                bad.append(label)
                kinds["invalid"] += 1
                print(f"SETUP ERROR  {label}: {code.count(old)} matches", flush=True)
                continue
            if before and not before(label):
                print(f"STOPPED before  {label}: the declared attempt limit", flush=True)
                bad += [label, *(m[1] for m in chosen[chosen.index((name, label, old, new)) + 1:])]
                kinds["not launched"] = len(chosen) - chosen.index((name, label, old, new))
                break
            target.write_text(code.replace(old, new) + mark + tests)
            try:
                r = subprocess.run([sys.executable, "-B", str(skill / "scripts" / runs), "--self-test"], capture_output=True, text=True, timeout=120)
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
