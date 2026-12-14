#!/usr/bin/env python3
"""Scores what an agent delivered for one of the four qualification tasks.

  score.py TASK FOLDER   dcblock, string, reverb or limiter; prints check, value, least, most, result, then passed/total
  score.py --self-test SOLUTIONS   each reference solution passes every check, and each planted defect fails the checks
                                   named for it. The solutions are not in this repository: solutions.sha256 names them

It compiles the delivered header against a bench and runs the result, with the rights of whoever calls it: read the
delivery first. Binaries go to a temporary folder that is removed. Standard library and a C++17 compiler (CXX, default
c++). Exit status: 0 every check passed (self-test: as expected), 1 not, 2 usage.
"""
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
LIMITS = tomllib.loads((HERE / "limits.toml").read_text())
CXX = os.environ.get("CXX", "c++")
# Each planted defect of solutions/TASK.hpp (a number, chosen with -DDEFECT) or of solutions/NAME/, and the checks it has to fail.
DEFECTS = {
    "dcblock": {1: ["least_level_in_the_millisecond_after_a_5_hz_full_scale_edge"], 2: ["nonzero_outputs_2_s_into_a_constant_input"],
                3: ["cutoff_hz"], 4: ["least_level_in_the_millisecond_after_a_5_hz_full_scale_edge"], "float": ["no_floating_point"]},
    "string": {1: ["worst_difference_in_decay_db_per_s_for_3_cents"], 2: ["worst_pitch_error_cents"], 3: ["worst_pitch_error_cents"],
               4: ["allocations_in_process"], 5: ["worst_pitch_error_cents"]},
    "reverb": {1: ["bytes_of_memory_owned"], 2: ["gaussian_share_200_to_700_ms"], 3: ["decay_time_over_setting_at_0.5_s"],
               4: ["level_db_30_s_after_the_input_stops_at_4_s"], 5: ["allocations_in_process"], 6: ["gaussian_share_200_to_700_ms"]},
    "limiter": {1: ["worst_sample_peak_over_ceiling_db"], 2: ["distortion_percent_of_a_sine_6_db_over"], 3: ["release_time_over_setting_at_200_ms"],
                4: ["largest_change_to_a_signal_6_db_under"], 5: ["allocations_in_process"]},
}


def build_and_run(task, folder, work, flags, name):
    exe = work / name
    cmd = [CXX, "-std=c++17", *flags, "-I", str(HERE.parent / "checks"), "-I", str(HERE / "bench"), "-I", str(folder),
           str(HERE / "bench" / f"bench_{task}.cpp"), "-o", str(exe)]
    b = subprocess.run(cmd, capture_output=True, text=True)
    if b.returncode:
        return None, b.stderr
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=900, cwd=work)
    except subprocess.TimeoutExpired:
        return {}, "timed out"
    return (dict(l.split() for l in r.stdout.splitlines() if len(l.split()) == 2) if r.returncode == 0 else {}), r.stderr


def score(task, folder, extra=(), sanitize=True):
    """Rows of (check, value, least, most, result) for the delivery in `folder`."""
    limits, values, notes = LIMITS[task], {}, []
    header = pathlib.Path(folder) / f"{task}.hpp"
    work = pathlib.Path(tempfile.mkdtemp(prefix="dsp-qualification-"))
    try:
        got, err = build_and_run(task, folder, work, ["-O2", *extra], "bench") if header.is_file() else (None, f"no {task}.hpp")
        values["compiles"] = 0 if got is None else 1
        if got is None:
            notes.append(err.strip()[-600:])
        else:
            values.update(got)
            if not got:
                notes.append("the bench did not finish: " + err.strip()[-300:])
            if sanitize:
                san, err = build_and_run(task, folder, work, ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", *extra], "sanitized")
                values["sanitizers_clean"] = 1 if san and len(san) == len(got) else 0
                if not values["sanitizers_clean"]:
                    notes.append("sanitizers: " + (err or "").strip()[:400])
        if task == "dcblock" and header.is_file():
            text = re.sub(r"//[^\n]*|/\*.*?\*/", " ", header.read_text(errors="replace"), flags=re.S)
            values["no_floating_point"] = 0 if re.search(r"\b(float|double|long\s+double)\b|\b\d+\.\d*(e[-+]?\d+)?f?\b", text) else 1
    finally:
        shutil.rmtree(work)
    rows = []
    for key, (least, most) in limits.items():
        if key == "sanitizers_clean" and not sanitize:
            continue
        v = values.get(key)
        ok = v is not None and float(v) == float(v) and least <= float(v) <= most
        rows.append((key, "none" if v is None else str(v), least, most, "pass" if ok else "fail"))
    rows += [(k, str(v), "", "", "reported") for k, v in values.items() if k not in limits]
    return rows, notes


def self_test(solutions):
    wrong = 0
    for line in (HERE / "solutions.sha256").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((solutions / name).read_bytes()).hexdigest() != digest:
            print(f"{name} is not the file solutions.sha256 names")
            return 1
    for task, defects in DEFECTS.items():
        rows, notes = score(task, solutions)
        failed = [r[0] for r in rows if r[4] == "fail"]
        print(f"{task} solution: {sum(r[4] == 'pass' for r in rows)} of {sum(r[4] != 'reported' for r in rows)} checks pass", "" if not failed else f"WRONG: {failed} {notes}")
        wrong += bool(failed)
        for n, must in defects.items():
            if isinstance(n, str):                                             # a defect that is a file of its own
                rows, _ = score(task, solutions / n, sanitize=False)
            else:
                rows, _ = score(task, solutions, [f"-DDEFECT={n}"], sanitize=False)
            failed = [r[0] for r in rows if r[4] == "fail"]
            ok = all(m in failed for m in must)
            print(f"{task} defect {n}: fails {failed}", "" if ok else f"WRONG: expected {must}")
            wrong += not ok
    print("self-test passed" if not wrong else f"self-test FAILED: {wrong}")
    return 1 if wrong else 0


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        return self_test(pathlib.Path(sys.argv[2]).resolve())
    if len(sys.argv) != 3 or sys.argv[1] not in LIMITS:
        print(__doc__, file=sys.stderr)
        return 2
    rows, notes = score(sys.argv[1], pathlib.Path(sys.argv[2]).resolve())
    print("check\tvalue\tleast\tmost\tresult")
    for r in rows:
        print("\t".join(str(c) for c in r))
    for n in notes:
        print("note: " + n.replace("\n", " | "), file=sys.stderr)
    scored = [r for r in rows if r[4] != "reported"]
    print(f"{sum(r[4] == 'pass' for r in scored)}/{len(scored)}")
    return 0 if all(r[4] == "pass" for r in scored) else 1


if __name__ == "__main__":
    sys.exit(main())
