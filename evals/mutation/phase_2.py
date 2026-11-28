#!/usr/bin/env python3
"""Targeted mutation tests for Phase 2's critical behaviour. Each mutant must make its script's self-test fail.

    python3 evals/mutation/phase_2.py [LABEL-FRAGMENT...]      exit 0 only when every selected mutant was caught

Not run in CI. Works on temporary copies of three skills (a few MiB), one at a time, removed afterwards. A caught mutant
shows that some check depends on that line. It does not show that the line is right, or that a missing line is missed.
"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
P, B = "research-provenance/scripts/provenance.py", "resource-budgeting/scripts/budget.py"
A = "workspace-housekeeping/scripts/artifact_ops.py"
R = "research-provenance/scripts/operational_records.py"
M = [
    # authorization: what permits, what only restricts
    (B, "a reference covers its dimension and amount only", 'best = max(best, r.get("covers", {}).get(dim) or 0.0)', 'best = 1e9'),
    (B, "an expired reference covers nothing", "or (expires and expires <= utc()):", "or False:"),
    (B, "an old quotation covers nothing", "or utc() > granted + datetime.timedelta(hours=OWNER_SESSION_HOURS)", "or False"),
    (B, "thresholds are cumulative", "elif threshold is not None and total >= threshold:", "elif threshold is not None and new >= threshold:"),
    (B, "no budget file: threshold unknown", "            if thresholds is None:\n                verdict, why = \"unknown\"", "            if False:\n                verdict, why = \"unknown\""),
    (B, "raising needs the owner", 'if raised and (reference is None or reference["source"] != "owner-session"):', "if False:"),
    (B, "a standing reference raises nothing", 'reference is None or reference["source"] != "owner-session"):\n            raise SystemExit(f"needs-authorization: raising', 'reference is None):\n            raise SystemExit(f"needs-authorization: raising'),
    (B, "relaxing a project limit needs the owner", '[add_reference(pdata, need_owner("changing " + ", ".join(relaxed), reference))] if relaxed else []', "[]"),
    (B, "lowering a minimum is a relaxation", 'TIGHTER_WHEN_LARGER = ("min_free_gib", "safety_margin_gib")', "TIGHTER_WHEN_LARGER = ()"),
    (B, "only the owner resumes", 'if (what == "moratorium") != on:', "if False:"),
    (B, "a moratorium refuses", '            if verdict == "suspended":\n                return refuse', "            if False:\n                return refuse"),
    (B, "a missing project record refuses", "    if name:\n        raise SystemExit(f\"error: this task belongs", "    if False:\n        raise SystemExit(f\"error: this task belongs"),
    (B, "a project record is not reset", "        if proj.exists():\n            raise SystemExit(\"error: this checkout already", "        if False:\n            raise SystemExit(\"error: this checkout already"),
    # unknown and reservations
    (B, "unknown use under a hard limit refuses", "        if blind:\n", "        if False:\n"),
    (B, "unknown is not within", '        if verdict == "within" and unknown and declared:', "        if False:"),
    (B, "a measured value is not overwritten", 'if op.get("labels", {}).get(dim) == "VERIFIED":', "if False:"),
    (B, "a correction needs a reason", "                if not correct:", "                if False:"),
    (B, "running estimates are reserved", '                      if o["status"] in ("planned", "running"))', "                      if False)"),
    (B, "project reservations count", 'return sum(o.get("reserved_bytes", 0) for o in pdata["operations"] if o["status"] == "running")', "return 0"),
    (B, "settle refuses a live holder", 'if state == "live" or (state != "dead" and', 'if (state not in ("dead", "live") and'),
    (B, "settle refuses an unknown holder without the owner", '(state != "dead" and (reference is None or reference["source"] != "owner-session")):', "False:"),
    (B, "a disposable workspace counts as scratch", "to_scratch = scratch or any(", "to_scratch = scratch or False and any("),
    (B, "every CI attempt is read", "&filter=all", ""),
    (B, "an operation already counted is not added", 'if o["status"] in FINISHED and s and not s.get("counted"):', 'if o["status"] in FINISHED and s:'),
    # enforcement
    (B, "a needs-authorization verdict refuses", '        if RANK[verdict] >= RANK["needs-authorization"]:\n            return refuse(out, verdict, reasons)', "        if False:\n            return refuse(out, verdict, reasons)"),
    (B, "an unavailable preflight measurement refuses", "                if limits or workspace:\n                    return refuse", "                if False:\n                    return refuse"),
    (B, "a writable path must be registered", "if not any(p == r or r in p.parents for r in places)]", "if False]"),
    (B, "a storage estimate is required", 'if "storage_gib" not in estimate and "storage_gib" not in none:', "if False:"),
    (B, "headroom below its minimum refuses", 'if "min_free_gib" in limits and have <= floor:', "if False:"),
    (B, "planned growth into the minimum refuses", 'elif "min_free_gib" in limits and have - held - new_bytes < floor:', "elif False:"),
    (B, "occupancy over a limit needs remediation", "        if used > limits[key]:", "        if False:"),
    (B, "headroom stops a run", "                if f <= threshold:", "                if False:"),
    (B, "growth stops a run", "                if grown > 0 and (value > threshold or value >= last):", "                if False:"),
    (B, "the recent rate stops it early", "max(last - rate * (self.interval + STORAGE_GRACE_S), min(", "max(last, min("),
    (B, "a reservation is not stopped inside", "min(start + self.allowance, last))", "0)"),
    (B, "a stopped command keeps its scratch", 'w.update(state="interrupted" if reason else "completed",', 'w.update(state="completed",'),
    (B, "the declared margin applies", 'self.margin = limits.get("safety_margin_gib", 0)', "self.margin = 0"),
    (B, "a fast fall forces a scan", "if force or hit or quick or t - self.last_scan", "if force or hit or t - self.last_scan"),
    (B, "lost monitoring stops a run", '                            reason, code = f"monitoring unavailable: {e}", 125\n                            break', "                            pass"),
    (B, "the whole group is killed", "    if child.poll() is None or group_members(pgid):\n        with contextlib.suppress(ProcessLookupError, PermissionError):\n            os.killpg(pgid, signal.SIGKILL)", "    if child.poll() is None:\n        child.kill()"),
    (B, "an interrupted executor stops its command", "        except (KeyboardInterrupt, Interrupted):", "        except KeyboardInterrupt:"),
    (B, "an unknown end is not zero", 'actual["storage_gib"] = None if s.get("end") is None', 'actual["storage_gib"] = 0.0 if s.get("end") is None'),
    (B, "the overshoot is recorded", "max(0, hit[1] + (end - monitor.current) - hit[2])", "0"),
    # scratch and cleanup
    (B, "cleanup needs the owner's policy", '        if not pdata["storage"].get("scratch_cleanup"):', "        if False:"),
    (B, "only run-owned disposable scratch is removed", '        if not w.get("run_owned") or w["retention"] != "disposable":', "        if False:"),
    (B, "an active workspace is refused", '    if w["state"] not in ("completed", "eligible", "cleanup-failed"):', "    if False:"),
    (B, "a dependency blocks cleanup", '    if w.get("depends_on"):', "    if False:"),
    (B, "a referenced artifact blocks cleanup", "            if os.path.realpath(p) == real or os.path.realpath(p).startswith(real + os.sep):\n                out.append(f\"a provenance", "            if False:\n                out.append(f\"a provenance"),
    (B, "a failed cleanup is a failure", "        if not removed and code == 0:", "        if False:"),
    (B, "the failure is recorded", 'w.update(state="removed" if removed else previous if result["status"] == "refused" else "cleanup-failed", outcome=text)', 'w.update(state="removed", outcome=text)'),
    (A, "removal checks the device and inode", "    if (st.st_dev, st.st_ino) != (dev, ino):", "    if False:"),
    (A, "removal checks the marker", '        if not isinstance(marker, dict) or marker.get("id") != ident:', "        if False:"),
    (A, "removal checks use", "        if not clear:\n            out.append(f\"not established", "        if False:\n            out.append(f\"not established"),
    (A, "removal checks references", "        if q == real or q.startswith(real + os.sep):", "        if False:"),
    (A, "removal stays under its base", "    if os.path.realpath(path) != os.path.join(os.path.realpath(base), path.name) or path.is_symlink():", "    if False:"),
    (A, "a failure stops the removal", "                clear(entry.path)\n                os.rmdir(entry.path)", "                with contextlib.suppress(OSError):\n                    clear(entry.path)\n                    os.rmdir(entry.path)"),
    (A, "hard links count once", "        if (st.st_dev, st.st_ino) in seen:\n            return False", "        if False:\n            return False"),
    (A, "an unreadable directory is unknown", '                raise Unmeasurable(f"{top}: {e.strerror}") from None', "                continue"),
    (A, "absence needs a control", '    if not controls:\n        why.append', "    if False:\n        why.append"),
    (A, "absence needs the control to be found", 'why += [f"control not found: {tok!r} in {f}" for f, tok in sorted(pending)]', "pass"),
    (A, "a compressed file is not inspected", "                if data.startswith(PACKED):", "                if False:"),
    (A, "abbreviated digests match", "return any(target.startswith(t) for t in HEX.findall(text.lower()))", "return target in text.lower()"),
    (A, "an incomplete manifest establishes nothing", "    if declared is not None and declared != len(out):", "    if False:"),
    (A, "an unavailable search is unknown", "    if result != 1:\n        return \"unknown\"", "    if False:\n        return \"unknown\""),
    # qualification, retirement, public records
    (P, "lineage includes run outputs", '            out.update(o["sha256"] for o in run["outputs"])\n', ""),
    (P, "qualification needs held-out evidence", "        if not held_out:", "        if False:"),
    (P, "qualification names its findings", "        if not qualifies:", "        if False:"),
    (P, "qualification refuses a dirty source", '        elif source["dirty"]:', "        elif False:"),
    (P, "qualification refuses unfrozen criteria", '        elif not crit["frozen_before_run"]:', "        elif False:"),
    (P, "independence enforced", '                    if i["sha256"] in used:', "                    if False:"),
    (P, "a manifest edited after its start shows", '        if "start_sha256" in ref and start_digest(manifest) != ref["start_sha256"]:\n            problems', "        if False:\n            problems"),
    (P, "a failed qualification is not accepted", 'if f["status"] == "accepted" and tests and', "if False and"),
    (P, "changed criteria need an amendment", '                        and old["criteria"]["sha256"] != crit["sha256"]:', "                        and False:"),
    (P, "a planted store copy is not trusted", "if target.exists() and (target.is_symlink() or sha256_file(target) != digest_):", "if False:"),
    (P, "a regeneration is demonstrated", 'if again is None or evidence == rid or again["status"] != "completed" or', "if again is None or"),
    (P, "qualification evidence is kept", "        if basis not in RETIRE_BASES[kind]:", "        if False:"),
    (P, "an accepted finding keeps its evidence", '        if relied and basis in ("accepted-loss", "disposable"):', "        if False:"),
    (P, "an unfinished run keeps its input", "        if waiting:", "        if False:"),
    (P, "home paths are refused", "    if private_paths(record):", "    if False:"),
    (P, "the author is not the account", 'fa.add_argument("--by", default="agent"', 'fa.add_argument("--by", default=os.environ.get("USER", "x")'),
    (P, "preserved copy changed", "        elif sha256_file(p) != s[\"sha256\"]:\n            problems.append", "        elif False:\n            problems.append"),
    (P, "a hypothesis is never accepted", 'if f["class"] == "hypothetical" and f["status"] == "accepted":', "if False:"),
    (P, "cite: reuse reads as REPORTED", "reused here: REPORTED until re-verified", "reused here: VERIFIED"),
    (R, "qty is finite", 'not 0 <= value < float("inf"):\n                what', "not 0 <= value:\n                what"),
]


def main() -> int:
    chosen = [m for m in M if not sys.argv[1:] or any(f in m[1] for f in sys.argv[1:])]
    bad, t0 = [], time.monotonic()
    for path, label, old, new in chosen:
        with tempfile.TemporaryDirectory(prefix="mutation-") as tmp:
            for skill in ("research-provenance", "resource-budgeting", "workspace-housekeeping"):
                shutil.copytree(REPO / "skills" / skill, Path(tmp) / skill, ignore=shutil.ignore_patterns("__pycache__"))
            target = Path(tmp) / path
            text = target.read_text()
            if text.count(old) != 1:
                bad.append(label)
                print(f"SETUP ERROR  {label}: {text.count(old)} matches", flush=True)
                continue
            target.write_text(text.replace(old, new))
            try:
                r = subprocess.run([sys.executable, "-B", str(target), "--self-test"], capture_output=True, text=True, timeout=180)
                lines = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith("FAIL") or "Error" in x or "Iteration" in x]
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
