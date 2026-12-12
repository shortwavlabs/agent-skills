#!/usr/bin/env python3
"""The circuits' reference: ngspice on the three decks, checked by a second method.

  golden.py              run ngspice and compare with golden.tsv: exit 1 on a difference above 1e-5 V, 2 without ngspice
  golden.py --check      the same, and the two checks below; writes nothing
  golden.py --write      the two checks, then write golden.tsv if there is none. It never replaces one: a new reference is
                         a decision, so remove the old one first and say why in an amendment
  golden.py --self-test  spoiled simulator output and spoiled references must all be refused. Needs no ngspice

Two checks: halving the time step moves no sample by more than 2e-5 V, and an explicit Runge-Kutta integration of the
same equations, which shares no code with a simulator, agrees within 1e-4 V.

A simulation counts when ngspice ended with 0 and named no error, and when its table has two finite columns and times
that only increase, from 0 to the last moment asked for, without a hole. Between two points the value is interpolated;
there is no value outside them.
"""
import bisect
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import PINS, Invalid, golden, worst                 # noqa: E402  the reader and the comparison of the suite

PIN = PINS["references"]["circuits"]
RATE, FRAMES, NAMES = PIN["rate"], PIN["rows"], PIN["columns"]       # 20 ms on the 48 kHz grid
VT = 1.38064852e-23 * 300.15 / 1.6021766208e-19              # ngspice: 27 degrees, CODATA 2014


def excitation(t):
    s = lambda f: math.sin(2 * math.pi * f * t)
    return 0.7 * s(200) + 0.3 * s(3000), s(50)


def grid(text, step, frames=FRAMES):
    """The voltage on the grid, by linear interpolation between the simulator's own points, which must cover it."""
    stop, rows = frames / RATE, [l.split() for l in text.splitlines()]
    if not rows:
        raise Invalid("no points")
    for n, r in enumerate(rows):
        if len(r) != 2:
            raise Invalid(f"point {n} has {len(r)} columns, not 2")
        try:
            rows[n] = r = [float(v) for v in r]
        except ValueError:
            raise Invalid(f"point {n} is {r}") from None
        if not all(map(math.isfinite, r)):
            raise Invalid(f"point {n} is {r}")
        if n and not 0 < r[0] - rows[n - 1][0] <= 1.01 * step:
            raise Invalid(f"from point {n - 1} to {n} the time goes from {rows[n - 1][0]} to {r[0]} s, with steps of {step} s at most")
    t, v = zip(*rows)
    if t[0] != 0 or abs(t[-1] - stop) > step / 100:
        raise Invalid(f"the points go from {t[0]} to {t[-1]} s, not from 0 to {stop}")
    y = []
    for n in range(frames):
        i = max(bisect.bisect_left(t, n / RATE), 1)          # t[i - 1] <= n / RATE <= t[i], as just established
        y.append(v[i - 1] + (v[i] - v[i - 1]) * (n / RATE - t[i - 1]) / (t[i] - t[i - 1]))
    return y


def spice(name, step, deck=None, tool="ngspice"):
    """The voltage of node `out` on the grid, or Invalid. `step` is the longest one allowed, in nanoseconds."""
    with tempfile.TemporaryDirectory() as d:
        net = (deck or (HERE / f"{name}.cir").read_text()).replace(".end\n", "")
        (pathlib.Path(d) / "deck.cir").write_text(net + f""".options reltol=1e-6 abstol=1e-14 vntol=1e-10 chgtol=1e-18
.control
set wr_singlescale
set numdgt=12
tran 1u {FRAMES / RATE} 0 {step}n
wrdata out.txt v(out)
quit
.endc
.end
""")
        try:
            p = subprocess.run([tool, "-b", "deck.cir"], cwd=d, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            raise Invalid(f"{name}: ngspice did not end in 600 s") from None
        said = [l.strip() for l in (p.stdout + p.stderr).splitlines() if re.search(r"error|abort|singular|too small|fatal", l, re.I)]
        if p.returncode or said:                             # it ends with 0 after most errors
            raise Invalid(f"{name}: ngspice ended with {p.returncode}: {' / '.join(said)[:300] or 'no message'}")
        out = pathlib.Path(d) / "out.txt"
        if not out.is_file():
            raise Invalid(f"{name}: ngspice wrote no table")
        try:
            return grid(out.read_text(), step * 1e-9)
        except Invalid as e:
            raise Invalid(f"{name}: {e}") from None


def slope(name, t, s):
    x, m = excitation(t)
    if name == "rc":
        return [(x - s[0]) / (4700 * 2**-m * 10e-9)]
    if name == "clipper":
        return [((8 * x - s[0]) / 2200 - 2 * 2.52e-9 * math.sinh(s[0] / (1.752 * VT))) / 10e-9]
    r, (c1, b) = 10000 * 2**-m, s                            # sallenkey: voltages of C1 and C2
    return [((x - b - c1) / r - c1 / r) / 100e-9, c1 / r / 10e-9]


def runge_kutta(name, per=800):                              # 26 ns: the diodes make the clipper stiff
    h, s, y = 1 / RATE / per, [0.0, 0.0] if name == "sallenkey" else [0.0], []
    for n in range(FRAMES * per):
        if n % per == 0:
            y.append(s[-1])
        t = n * h
        a = slope(name, t, s)
        b = slope(name, t + h / 2, [v + h / 2 * k for v, k in zip(s, a)])
        c = slope(name, t + h / 2, [v + h / 2 * k for v, k in zip(s, b)])
        d = slope(name, t + h, [v + h * k for v, k in zip(s, c)])
        s = [v + h / 6 * (p + 2 * q + 2 * r + u) for v, p, q, r, u in zip(s, a, b, c, d)]
    return y


def self_test():
    """Each spoiled table, simulator and reference has to be refused, and the good one of each taken."""
    step, frames, wrong = 1e-6, 3, []
    good = [[i * step, 2.0 * i] for i in range(63)] + [[frames / RATE, 125.0]]
    text = lambda rows: "".join(" ".join(map(str, r)) + "\n" for r in rows)
    at = lambda row: text(good[:5] + [row] + good[6:])

    def case(what, f):
        try:
            f()
            taken = True
        except Invalid as e:
            taken = False
            print(f"refused: {what}: {e}")
        if taken != what.startswith("good"):
            wrong.append(what)

    tables = {"good table": text(good), "no points": "", "one column": at([5e-6]), "three columns": at([5e-6, 1, 1]), "a word": at([5e-6, "x"]),
              "NaN": at([5e-6, "nan"]), "infinity": at([5e-6, "-inf"]), "a time that is NaN": at(["nan", 1]), "a time twice": at([4e-6, 1]),
              "a time that goes back": at([3e-6, 1]), "a hole": text(good[:20] + good[30:]), "a late start": text(good[1:]),
              "an early end": text(good[:40]), "one point": text(good[:1])}
    for what, table in tables.items():
        case(what, lambda: grid(table, step, frames))
    if worst([grid(text(good), step, frames)], [[0, 2e6 / RATE, 4e6 / RATE]]) > 1e-9:
        wrong.append("the interpolation")
    with tempfile.TemporaryDirectory() as d:
        tool, table, copy = (pathlib.Path(d) / n for n in ("ngspice", "table", "golden.tsv"))
        table.write_text(text([[FRAMES / RATE * i / 1000, 0.5] for i in range(1001)]))
        for what, script in {"good simulator": f"cp {table} out.txt", "exit status 1 with a whole table": f"cp {table} out.txt; exit 1",
                             "an error with exit status 0 and a whole table": f"cp {table} out.txt; echo 'Error: timestep too small' >&2",
                             "no table and exit status 0": "exit 0", "half a table": f"head -c 900 {table} > out.txt"}.items():
            tool.write_text(f"#!/bin/sh\n{script}\n")
            tool.chmod(0o755)
            case(what, lambda: spice("rc", 20000, tool=tool))
        kept = (HERE / "golden.tsv").read_text()
        lines = kept.splitlines(True)
        for what, new in {"good reference": kept, "an empty reference": "", "another simulator": kept.replace(PIN["made_with"], "ngspice-1", 1),
                          "a row missing": "".join(lines[:-1]), "a row twice": "".join(lines + lines[-1:]),
                          "a column missing": re.sub(r"\t[^\t\n]*$", "", kept, flags=re.M), "columns exchanged": kept.replace("rc\tsallenkey", "sallenkey\trc"),
                          "the last number cut off": kept[:-4], "no last line end": kept[:-1], "NaN in the reference": kept.replace(lines[40].split("\t")[0], "nan", 1),
                          "one digit changed": kept[:-2] + str((int(kept[-2]) + 1) % 10) + "\n"}.items():
            copy.write_text(new)
            case(what, lambda: golden(copy))
        copy.unlink()
        case("no reference", lambda: golden(copy))
    print(f"self-test: {'WRONG: ' + ', '.join(wrong) if wrong else 'the good ones taken, every spoiled one refused'}")
    return int(bool(wrong))


def main():
    if "--self-test" in sys.argv:
        return self_test()
    if not shutil.which("ngspice"):
        print("NOT EVALUATED: ngspice not found")
        return 2
    said = re.search(r"ngspice-\S+", subprocess.run(["ngspice", "--version"], capture_output=True, text=True).stdout)
    if not said or said.group() != PIN["made_with"]:
        raise Invalid(f"{said.group() if said else 'this ngspice'} is not {PIN['made_with']}, which pins.toml names: requalify before changing it")
    file, apart, bad = HERE / "golden.tsv", lambda a, b: worst([a], [b]), False
    if "--write" in sys.argv and file.exists():
        raise Invalid("golden.tsv exists, and is never replaced: see the head of this file")
    got = {k: spice(k, 20) for k in NAMES}
    if "--write" in sys.argv or "--check" in sys.argv:
        for k in NAMES:
            step, other = apart(got[k], spice(k, 40)), apart(got[k], runge_kutta(k))
            print(f"{k}: half the step {step:.2e} V, Runge-Kutta {other:.2e} V")
            bad |= not (step <= 2e-5 and other <= 1e-4)
        clipper = (HERE / "clipper.cir").read_text()
        for what, deck in {"a model that is not there": clipper.replace(".model plain", ".model other"), "no node out": clipper.replace("out", "elsewhere")}.items():
            try:
                spice("clipper", 20, deck)
                print(f"WRONG: {what} went through")
                bad = True
            except Invalid as e:
                print(f"refused, from the simulator itself: {what}: {e}")
    if "--write" in sys.argv:
        if not bad:
            file.write_text(f"# {PIN['made_with']}; node out at n / {RATE} s\n" + "\t".join(NAMES) + "\n"
                            + "".join("\t".join(f"{v:.7f}" for v in r) + "\n" for r in zip(*got.values())))
            print("written. Its sha256 belongs in pins.toml, and the reason in an amendment of criteria.toml")
        return int(bad)
    kept = golden(file)
    for k in NAMES:
        d = apart(got[k], kept[k])
        print(f"{k}: {PIN['made_with']} differs from golden.tsv by {d:.2e} V")
        bad |= not d <= 1e-5
    return int(bad)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Invalid as e:
        sys.exit(f"FAIL: {e}")
