#!/usr/bin/env python3
"""Phase 2 exit demonstration: a synthetic operation is stopped by its storage threshold, recorded, inspected and cleaned.

    python3 evals/demos/storage_stop.py        exit 0 when every step held

Only the real command line (budget.py), in a temporary git repository, about 12 MiB at most, removed afterwards. It shows
that these steps work together for one synthetic writer on this machine. It qualifies no real research workload, shows
falling headroom nowhere (that is exercised only by injection in the self-test), and its "owner" is a fixture.
"""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BUDGET = Path(__file__).resolve().parents[2] / "skills" / "resource-budgeting" / "scripts" / "budget.py"
MIB, GIB = 2 ** 20, 2 ** 30
OWNER = ["--owner-quote", "synthetic demonstration fixture, not an owner's words", "--by", "github:example-owner"]
results = []


def step(number: str, what: str, held: bool, detail="") -> None:
    results.append(held)
    print(f"{'held  ' if held else 'FAILED'} {number}. {what}" + (f": {detail}" if detail else ""), flush=True)


def main() -> int:
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="storage-stop-") as tmp:
        root = Path(os.path.realpath(tmp)) / "repo"
        (root / "out").mkdir(parents=True)
        subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "demo"], check=True)

        def budget(*args):
            return subprocess.run([sys.executable, "-B", str(BUDGET), *args], cwd=root, capture_output=True, text=True, timeout=120)

        def project():
            return json.loads((root / ".agent-state/budget/project.json").read_text())

        def operation(op_id):
            ledger = next(p for p in (root / ".agent-state/budget").glob("demo.*.json"))
            return next(o for o in json.loads(ledger.read_text())["operations"] if o["id"] == op_id)
        setup = [budget("project", "init", "--name", "demo"), budget("project", "root", "out"),
                 budget("project", "limit", f"operation_growth_gib={8 * MIB / GIB}", f"retained_gib={64 * MIB / GIB}", "min_free_gib=0.01")]
        assert all(r.returncode == 0 for r in setup), [r.stderr for r in setup]
        unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True)
        bystander = root / "bystander.txt"
        bystander.write_text("untouched")

        case = "import os,time;f=open('out/case%d.bin','wb');f.write(os.urandom(2**19));f.close()"
        r = budget("run", "--op", "pilot", "--write", "out", "--estimate", f"storage_gib=0:{MIB / GIB}", "--basis", "one case, from its array size",
                   "--", sys.executable, "-c", case % 0)
        per_case = (operation("pilot")["storage"]["end"] - operation("pilot")["storage"]["baseline"])
        step("1", "an operation declares a grounded storage estimate", r.returncode == 0 and per_case >= 2 ** 19,
             f"pilot: {per_case} bytes for one case; 12 cases = {12 * per_case / MIB:.1f} MiB")
        high = 12 * per_case / GIB
        writer = ("import os,time,tempfile\nopen(os.path.join(tempfile.mkdtemp(),'t'),'w').write('x')\n"
                  "f=open('out/runaway.bin','wb')\nfor i in range(80):\n f.write(os.urandom(2**18)); f.flush(); os.fsync(f.fileno()); time.sleep(0.04)")
        r = budget("run", "--op", "sweep", "--write", "out", "--scratch", "--estimate", f"storage_gib={high * 0.8}:{high}",
                   "--basis", "pilot x 12 cases", "--", sys.executable, "-c", writer)
        op, w = operation("sweep"), project()["workspaces"][0]
        s = op["storage"]
        step("2", "it registers a scratch workspace, whose use is shown", w["operation"] == "sweep" and w["isolation"] == "demonstrated" and w["temp_entries_seen"] == 1)
        mirror = next(o for o in project()["operations"] if o["id"] == "demo/sweep")
        step("3", "the executor reserved and monitored", mirror["reserved_bytes"] >= 12 * per_case and mirror["status"] == "stopped" and
             s["monitor"]["free_checks"] > 0 and s["monitor"]["scans"] > 0,
             f"reserved {mirror['reserved_bytes']} bytes, settled; {s['monitor']['free_checks']} free-space checks, {s['monitor']['scans']} scans")
        step("4", "the storage threshold stopped the owned operation", r.returncode == 125 and op["stop_reason"] == "operation_growth",
             f"exit {r.returncode}, limit {s['limit']}, threshold {s['stop_threshold']}, overshoot {s['overshoot']}, reaction {s['reaction_s']} s")
        step("5", "the ledger records growth, peak and reason", s["observed_peak"] >= s["baseline"] and s["observed_growth"] > 0 and bool(s["limitations"]),
             f"observed peak {s['observed_peak']}, observed growth {s['observed_growth']} (a lower bound), end {s['end']}")
        part = (root / "out/runaway.bin").stat().st_size
        step("6", "partial evidence remains", 0 < part < 12 * MIB, f"{part} bytes")
        r = budget("workspace", "cleanup", w["id"])
        step("7a", "an interrupted workspace is not eligible", r.returncode == 1 and "interrupted" in r.stdout and Path(w["path"]).exists())
        budget("workspace", "state", w["id"], "eligible")
        undeclared = budget("workspace", "cleanup", w["id"], *OWNER)
        budget("project", "registers", "--none")
        listed = budget("workspace", "candidates")
        r = budget("workspace", "cleanup", w["id"])
        step("7b", "eligible is not authorized, and undeclared dependencies refuse", w["id"] in listed.stdout and r.returncode == 1 and
             "owner's words" in r.stdout and undeclared.returncode == 1 and "not declared" in undeclared.stdout and Path(w["path"]).exists())
        stuck = Path(w["path"]) / "work" / "stuck"
        stuck.mkdir()
        (stuck / "f").write_text("x")
        os.chmod(stuck, 0o500)
        r = budget("workspace", "cleanup", w["id"], *OWNER)
        state = project()["workspaces"][0]
        step("8a", "a cleanup that cannot finish says so", r.returncode == 1 and
             state["state"] == "cleanup-failed" and (stuck / "f").exists(), state.get("outcome", ""))
        os.chmod(stuck, 0o700)
        r = budget("workspace", "cleanup", w["id"], *OWNER)
        state = project()["workspaces"][0]
        step("8b", "resumed, verified and recorded", r.returncode == 0 and state["state"] == "removed" and not Path(w["path"]).exists(), state["outcome"])
        r = budget("status", "--handoff")
        step("9", "a new process can inspect the records", "demo" in r.stdout and "no deletion" in r.stdout and "verdict" in r.stdout)
        step("10", "unrelated process and file unaffected", unrelated.poll() is None and bystander.read_text() == "untouched")
        unrelated.kill()
        unrelated.wait()
        mon = s["monitor"]
        c = resource.getrusage(resource.RUSAGE_CHILDREN)
        print(f"monitor overhead: {mon['cpu_s']} CPU s over {op['actual']['wall_hours'] * 3600:.2f} s wall, {mon['entries']} entries in {mon['scan_s']} s "
              f"of scanning, block I/O {mon['block_in']} in / {mon['block_out']} out")
        print(f"this demonstration: {time.monotonic() - t0:.1f} s, {c.ru_utime + c.ru_stime:.1f} CPU s in children, "
              f"{s['observed_peak'] / MIB:.1f} MiB observed peak; platform {sys.platform}")
    print(f"{sum(results)} of {len(results)} steps held")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
