#!/usr/bin/env python3
"""The circuits' reference: ngspice on the three decks, checked by a second method.

  golden.py            run ngspice and compare with golden.tsv: exit 1 on a difference above 1e-5 V, 2 without ngspice
  golden.py --write    run ngspice, check it, and write golden.tsv

Checks before writing: halving the time step moves no sample by more than 2e-5 V, and an explicit Runge-Kutta
integration of the same equations, which shares no code with a simulator, agrees within 1e-4 V.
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
RATE, FRAMES = 48000, 960                                    # 20 ms on the 48 kHz grid
VT = 1.38064852e-23 * 300.15 / 1.6021766208e-19              # ngspice: 27 degrees, CODATA 2014


def excitation(t):
    s = lambda f: math.sin(2 * math.pi * f * t)
    return 0.7 * s(200) + 0.3 * s(3000), s(50)


def spice(name, step, deck=None):
    """The voltage of node `out` on the grid, by linear interpolation between the simulator's own points."""
    with tempfile.TemporaryDirectory() as d:
        net = (deck or (HERE / f"{name}.cir").read_text()).replace(".end\n", "")
        (pathlib.Path(d) / "deck.cir").write_text(net + f""".options reltol=1e-6 abstol=1e-14 vntol=1e-10 chgtol=1e-18
.control
set wr_singlescale
set numdgt=12
tran 1u {FRAMES / RATE} 0 {step}
wrdata out.txt v(out)
quit
.endc
.end
""")
        p = subprocess.run(["ngspice", "-b", "deck.cir"], cwd=d, capture_output=True, text=True)
        out = pathlib.Path(d) / "out.txt"
        if not out.exists():
            sys.exit(f"ngspice failed on {name}:\n{p.stdout[-1500:]}{p.stderr[-1500:]}")
        t, v = zip(*(map(float, l.split()[:2]) for l in out.read_text().splitlines()))
    y = []
    for n in range(FRAMES):
        i = min(max(bisect.bisect_left(t, n / RATE), 1), len(t) - 1)
        y.append(v[i - 1] + (v[i] - v[i - 1]) * (n / RATE - t[i - 1]) / (t[i] - t[i - 1]))
    return y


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


def main():
    if not shutil.which("ngspice"):
        print("NOT EVALUATED: ngspice not found")
        return 2
    version = re.search(r"ngspice-\S+", subprocess.run(["ngspice", "--version"], capture_output=True, text=True).stdout).group()
    names, apart = ["rc", "sallenkey", "clipper"], lambda a, b: max(abs(p - q) for p, q in zip(a, b))
    got, bad = {k: spice(k, "20n") for k in names}, False
    if "--write" in sys.argv:
        for k in names:
            step, other = apart(got[k], spice(k, "40n")), apart(got[k], runge_kutta(k))
            print(f"{k}: half the step {step:.2e} V, Runge-Kutta {other:.2e} V")
            bad |= step > 2e-5 or other > 1e-4
        if not bad:
            (HERE / "golden.tsv").write_text(f"# {version}; node out at n / {RATE} s\n" + "\t".join(names) + "\n"
                                             + "".join("\t".join(f"{v:.7f}" for v in r) + "\n" for r in zip(*got.values())))
        return int(bad)
    rows = [list(map(float, l.split("\t"))) for l in (HERE / "golden.tsv").read_text().splitlines()[2:]]
    for k, old in zip(names, zip(*rows)):
        d = apart(got[k], old)
        print(f"{k}: {version} differs from golden.tsv by {d:.2e} V")
        bad |= d > 1e-5
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
