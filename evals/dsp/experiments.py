#!/usr/bin/env python3
"""Run the experiments of the case studies and compare each value with experiments/criteria.toml.

  experiments.py           compile and run every experiment; writes experiment-results.tsv
  experiments.py --check   the same, and exit 1 if a verdict differs from the committed table (timings are not compared)

Each experiment is one C++17 file that prints "name value" lines. Standard library and a C++ compiler (CXX, default
c++). Binaries go to a temporary folder that is removed. Exit status: 0 every limit met (with --check: the
verdicts are the committed ones, a recorded miss included), 1 a limit missed (with --check: a difference), 2 an
experiment could not be built or run.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
EXP = HERE / "experiments"
RESULTS = HERE / "experiment-results.tsv"


def main():
    criteria = tomllib.loads((EXP / "criteria.toml").read_text())
    work = pathlib.Path(tempfile.mkdtemp(prefix="dsp-experiments-"))
    lines, missed = ["experiment\tkey\tvalue\tleast\tmost\tverdict"], 0
    try:
        for src in sorted(EXP.glob("*.cpp")):
            exe = work / src.stem
            build = subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O2", "-I", str(HERE / "checks"), str(src), "-o", str(exe)], capture_output=True, text=True)
            if build.returncode:
                print(build.stderr, file=sys.stderr)
                return 2
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=900)
            if out.returncode:
                print(f"{src.name}: ended with status {out.returncode}\n{out.stderr}", file=sys.stderr)
                return 2
            limits, seen = criteria.get(src.stem, {}), set()
            for l in out.stdout.splitlines():
                key, value = l.split()
                seen.add(key)
                lim = limits.get(key)
                v = "measured" if lim is None else "pass" if float(value) == float(value) and lim[0] <= float(value) <= lim[1] else "fail"
                missed += v == "fail"
                lines.append("\t".join([src.stem, key, value, str(lim[0]) if lim else "", str(lim[1]) if lim else "", v]))
            if set(limits) - seen:
                print(f"{src.name}: criteria.toml names values it does not print: {sorted(set(limits) - seen)}", file=sys.stderr)
                return 2
    finally:
        shutil.rmtree(work)
    text = "\n".join(lines) + "\n"
    print(f"{len(lines) - 1} values, {sum(l.endswith(('pass', 'fail')) for l in lines)} with a limit, {missed} outside it")
    if "--check" in sys.argv:
        def verdicts(t):
            return [(c[0], c[1], c[5]) for c in (l.split("\t") for l in t.splitlines())]
        same = verdicts(RESULTS.read_text()) == verdicts(text)
        print("verdicts are those of experiment-results.tsv" if same else "verdicts DIFFER from experiment-results.tsv")
        return 0 if same else 1
    RESULTS.write_text(text)
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
