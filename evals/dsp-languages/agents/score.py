#!/usr/bin/env python3
"""Scores what an agent delivered for one of the tasks in this folder.

  score.py TASK FOLDER     flanger, limiter, detector or selection; prints check, value, limit, result, then passes/total
  score.py --self-test     the solutions in solutions/ pass every check, and the same with one planted defect do not

Environment: FAUST, VULTC, VULT_RUNTIME, CXX, as for ../run.py. The limits were set with the solutions, before any session.
It compiles and runs what was delivered, with the rights of whoever calls it: read the delivery first, or score it where
there is nothing to lose. Only the Faust compiler is kept off the network. Output that cannot be compared (a channel or a sample too few or too many, NaN, infinity) ends the scoring as failed.
"""
import math
import os
import pathlib
import random
import re
import struct
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import OFFLINE, Invalid, listener, on_the_network, worst      # noqa: E402  the suite's comparison and network boundary

CXX, FAUST = os.environ.get("CXX", "c++"), os.environ.get("FAUST", "faust")
rows = []

# Runs a generated class over raw doubles from standard input: rate, frames, then label and value pairs.
PLAYER = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <utility>
#include <vector>
#ifndef FAUSTFLOAT
#define FAUSTFLOAT float
#endif
using F = FAUSTFLOAT;
struct Meta { void declare(const char*, const char*) {} };
struct UI {
  std::vector<std::pair<const char*, F*>> z;
  void openTabBox(const char*) {} void openHorizontalBox(const char*) {} void openVerticalBox(const char*) {} void closeBox() {}
  void declare(F*, const char*, const char*) {}
  void addButton(const char* l, F* p) { z.push_back({l, p}); } void addCheckButton(const char* l, F* p) { z.push_back({l, p}); }
  void addVerticalSlider(const char* l, F* p, F, F, F, F) { z.push_back({l, p}); }
  void addHorizontalSlider(const char* l, F* p, F, F, F, F) { z.push_back({l, p}); }
  void addNumEntry(const char* l, F* p, F, F, F, F) { z.push_back({l, p}); }
  void addHorizontalBargraph(const char*, F*, F, F) {} void addVerticalBargraph(const char*, F*, F, F) {}
};
struct dsp { virtual ~dsp() {} };
#include "generated.hpp"
int main(int argc, char** argv) {
  const int rate = atoi(argv[1]), n = atoi(argv[2]);
  auto d = std::make_unique<mydsp>();
  d->init(rate);
  UI ui;
  d->buildUserInterface(&ui);
  for (int i = 3; i + 1 < argc; i += 2) for (auto& p : ui.z) if (!strcmp(p.first, argv[i])) *p.second = atof(argv[i + 1]);
  std::vector<std::vector<F>> in(d->getNumInputs(), std::vector<F>(n)), out(d->getNumOutputs(), std::vector<F>(n));
  for (auto& c : in) for (auto& s : c) { double t = 0; if (fread(&t, 8, 1, stdin) != 1) return 1; s = t; }
  for (int i = 0; i < n; i += 64) {
    std::vector<F*> x, y;
    for (auto& c : in) x.push_back(&c[i]);
    for (auto& c : out) y.push_back(&c[i]);
    d->compute(n - i < 64 ? n - i : 64, x.data(), y.data());
  }
  for (auto& c : out) for (double t : c) fwrite(&t, 8, 1, stdout);
}
"""


def row(name, value, ok, limit=""):
    rows.append(ok)
    print(f"{name}\t{value if isinstance(value, str) else format(value, '.3g')}\t{limit}\t{'reported' if ok is None else 'pass' if ok else 'FAIL'}")


def command(*cmd, **kw):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, timeout=300, **kw)
    if p.returncode:
        raise RuntimeError(" ".join((p.stderr + p.stdout).decode(errors="replace").split())[:300])
    return p.stdout


class Faust:
    def __init__(self, source, work, outs, *flags):
        work.mkdir()
        self.outs = outs
        (work / "player.cpp").write_text(PLAYER)
        why = on_the_network(FAUST)                          # a delivery can make the compiler fetch something
        if why:
            raise RuntimeError(f"nothing is compiled: {why}")
        command(*OFFLINE, FAUST, *flags, source, "-o", work / "generated.hpp")
        self.code = (work / "generated.hpp").read_text()
        command(CXX, "-std=c++17", "-O2", "-w", *(["-DFAUSTFLOAT=double"] if "-double" in flags else []), work / "player.cpp", "-o", work / "player")
        self.player = work / "player"

    def __call__(self, rate, channels, **controls):
        n = len(channels[0])
        raw = command(self.player, rate, n, *(str(v) for kv in controls.items() for v in kv), input=b"".join(struct.pack(f"{n}d", *c) for c in channels))
        if not n or len(raw) != 8 * n * self.outs:
            raise Invalid(f"{len(raw) / 8 / (n or 1):g} channels of {n} samples, not {self.outs}")
        flat = struct.unpack(f"{n * self.outs}d", raw)
        return [flat[i:i + n] for i in range(0, len(flat), n)]


def db(v):
    return 20 * math.log10(v + 1e-300)


def flanger(d, work):
    row("files", "", all((d / f).exists() for f in ("flanger.vult", "flanger.hpp", "build.txt")) and any((d / "generated").glob("*")))
    command(CXX, "-std=c++17", "-O2", "-w", HERE / "flanger_main.cpp", "-I.", *(d / "build.txt").read_text().split(), "-o", work / "p", cwd=d)
    row("builds", "", True)
    same = 1e-6
    limit = {"echo_error": 1e-3, "longest_echo_error": 1e-3, "block_dependence": same, "reset_error": same, "prepare_error": same,
             "set_before_prepare_error": same, "instance_error": same, "in_place_error": same, "extremes_peak": 25, "allocations": 0}
    got = [line.split() for line in command(work / "p").decode().splitlines()]
    for k, v in got:
        row(k, float(v), float(v) <= limit[k] if k in limit else None, limit.get(k, ""))
    if sorted(k for k, _ in got if k in limit) != sorted(limit):
        raise Invalid(f"the program printed {[k for k, _ in got]}, not each of {list(limit)} once")
    text = " ".join(f.read_text(errors="replace") for f in (d / "generated").rglob("*") if f.is_file())
    row("generated_by_vult", "", "_ctx" in text and "vult" in text.lower())


def limiter(d, work):
    run, rnd, over, latency = Faust(d / "limiter.dsp", work / "f", 2), random.Random(7), 0, {}
    row("compiles", "", True)
    for rate in (44100, 48000, 96000):
        n = rate // 2
        x = [0.25 * math.sin(2 * math.pi * 997 * i / rate) + 0.2 * rnd.uniform(-1, 1) for i in range(n)]
        y = run(rate, [x, x], ceiling=-1)[0]
        late = min(range(int(0.006 * rate) + 2), key=lambda k: sum((y[i + k] - x[i]) ** 2 for i in range(n // 2, n // 2 + 2000)))
        e = db(1 + worst([y[n // 4 + late:]], [x[n // 4:n - late]]) / 0.45)
        latency[rate] = late
        row(f"transparent_{rate}", e, e <= 0.1, "0.1")
        row(f"latency_{rate}", late, late <= 0.005 * rate, f"{0.005 * rate:g}")
        loud = lambda i: 4 if i // (rate // 50) % 3 == 0 else 0.05
        signals = [[[loud(i) * rnd.uniform(-1, 1) for i in range(n)], [loud(i + 99) * rnd.uniform(-1, 1) for i in range(n)]],
                   [[4.0 if i > 500 else 0.0 for i in range(n)], [0.0] * n],
                   [[4 * math.sin(2 * math.pi * 61 * i / rate) for i in range(n)], [4 * math.sin(2 * math.pi * 0.23 * i) for i in range(n)]],
                   [[4.0 if i % 977 == 500 else 0.01 for i in range(n)], [-4.0 if i % 1311 == 900 else 0.0 for i in range(n)]]]
        for ceiling in (-1, -12, 0):
            for x in signals:
                peak = max(abs(v) if math.isfinite(v) else 1e9 for c in run(rate, x, ceiling=ceiling) for v in c)
                over = max(over, db(peak) - ceiling)
    row("overshoot_db", over, over <= 0.1, "0.1")
    x = [(4 if 5000 < i < 9000 else 0.1) * math.sin(0.05 * i) for i in range(24000)]
    a, b = run(48000, [x, [0.5 * v for v in x]], ceiling=-6)
    e = worst([[0.5 * p for p in a]], [b])
    row("same_gain", e, e <= 1e-5, "1e-5")
    gain = lambda t: db(math.sqrt(sum(a[i + latency[48000]] ** 2 for i in range(t, t + 250)) / sum(x[i] ** 2 for i in range(t, t + 250))))
    row("gain_db_100ms_after_burst", gain(9000 + 4800), None)
    row("gain_db_300ms_after_burst", gain(9000 + 14400), gain(9000 + 14400) >= -3, "-3")
    first = (d / "answer.txt").read_text().split()[0]
    row("answer_latency", first, first == str(latency[48000]), str(latency[48000]))
    licences = re.findall(r'declare\("([^"]*licen[sc]e)", "([^"]*)"\)', run.code)
    bad = [f"{a}={b}" for a, b in licences if "GPL" in b and "exception" not in b.lower()]
    row("closed_source_possible", "; ".join(bad), not bad)  # the name promises too much: no GPL function declared, no more


def capacitor(source, seconds, rate, steps):
    """The detector's reference: classical Runge-Kutta, with the diode's voltage solved to the last digits at every slope."""
    r, c, load, sat, nvt = 1e3, 100e-9, 1e5, 2.52e-9, 1.752 * 0.0258649

    def slope(t, v):
        e = source(t) - v
        u = min(e, nvt * math.log1p(max(e, 0) / r / sat))
        for _ in range(60):
            x = sat * math.exp(u / nvt)
            du = (u + r * (x - sat) - e) / (1 + r * x / nvt)
            u -= du
            if abs(du) < 1e-13:
                break
        return ((e - u) / r - v / load) / c

    v, h, out = 0.0, 1 / rate / steps, []
    for n in range(int(seconds * rate)):
        out.append(v)
        for j in range(steps):
            t = (n + j / steps) / rate
            k1 = slope(t, v)
            k2 = slope(t + h / 2, v + h / 2 * k1)
            k3 = slope(t + h / 2, v + h / 2 * k2)
            v += h / 6 * (k1 + 2 * k2 + 2 * k3 + slope(t + h, v + h * k3))
    return out


def detector(d, work):
    run = Faust(d / "detector.dsp", work / "f", 1)
    exact = Faust(d / "detector.dsp", work / "d", 1, "-double")
    row("compiles", "", True)
    # 3 times the error of the trapezoidal rule at that rate; 10 uV for the small signal, whose output peaks at 0.24 mV
    limit = {("5V", 48000): 0.022, ("5V", 192000): 0.0013, ("100V", 48000): 0.81, ("100V", 192000): 0.048, ("100mV", 48000): 1e-5, ("100mV", 192000): 1e-5}
    level = {"5V": (4, 1), "100V": (80, 20), "100mV": (0.08, 0.02)}
    for (name, rate), most in limit.items():
        low, high = level[name]
        source = lambda t: low * math.sin(2 * math.pi * 220 * t) + high * math.sin(2 * math.pi * 3000 * t)
        want = capacitor(source, 0.015, rate, 64 if rate == 48000 else 16)
        e = worst(run(rate, [[source(i / rate) for i in range(len(want))]]), [want])
        row(f"error_{name}_{rate}", e, e <= most, f"{most:g}")
    rnd = random.Random(3)
    for rate in (44100, 96000, 192000):
        x = [100 * rnd.choice((-1, 1)) * rnd.random() for _ in range(rate // 4)]
        e = worst(run(rate, [x]), exact(rate, [x]))
        row(f"noise_100V_single_vs_double_{rate}", e, e <= 5e-3, "0.005")
    row("answer", "", (d / "answer.txt").exists())


def selection(d, work):
    want = [line.split("\t") for line in (HERE / "requests.tsv").read_text().splitlines()]
    got = (d / "selection.txt").read_text().splitlines()
    row("lines", len(got), len(got) == len(want), str(len(want)))
    for (request, needed, unwanted), line in zip(want, got + [""] * len(want)):
        chosen = {v.strip() for v in line.split(",")}
        split = lambda s: set(s.split(",")) - {""}
        row(request[:60], line, split(needed) <= chosen and not split(unwanted) & chosen, needed)


def self_test():
    """A defect counts as found when the scoring went through to the end and a check failed. Output that cannot be
    compared has to end it."""
    flanger_prints = ("flanger.hpp", "#pragma once", "#pragma once\n#include <cstdlib>\nstatic const int nothing = (std::_Exit(0), 0);")
    defects = [("flanger", ("flanger.hpp", "*c = {}; ", ""), None), ("limiter", ("limiter.dsp", "l@(N - 1)", "l@(N - 40)"), None),
               ("detector", ("detector.dsp", "2*v - z, v", "v, v"), None), ("flanger", flanger_prints, "not each of"),
               ("detector", ("detector.dsp", None, "\nprocess = _ <: _, _;\n"), "2 channels"), ("detector", ("detector.dsp", None, "\nprocess(x) = sqrt(-1 - abs(x));\n"), "sample 0 is nan"),
               ("limiter", ("limiter.dsp", None, "\nprocess = _, _ :> _;\n"), "1 channels"),
               ("flanger", ("flanger.hpp", "for (int i = 0; i < n; i++)", "if (n) out[0] = NAN;\n    for (int i = 1; i < n; i++)"), None)]
    with listener() as (port, came):
        good = scored([*defects, ("limiter", ("limiter.dsp", None, f'\nprocess = library(/* */ "http://127.0.0.1:{port}/x.lib").same;\n'), "unable to access URL")])
        sent = came()
    print("connections from a delivery that imports from the network:", sent, "WRONG" if sent else "ok")
    return 0 if good and not sent else 1


def scored(defects):
    """Whether the solutions pass, and every planted defect is found."""
    good = True
    for task, (name, old, new), ends in [(t, (None, "", ""), None) for t in ("flanger", "limiter", "detector")] + defects:
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            for f in (HERE / "solutions").iterdir():
                if f.stem == task:
                    text = f.read_text()
                    if f.name == name:
                        if old is None:                      # another program under the same name
                            text = 'import("stdfaust.lib");' + new
                        elif old not in text:
                            sys.exit(f"{name} has no line to break")
                        else:
                            text = text.replace(old, new)
                    (d / f.name).write_text(text)
            (d / "answer.txt").write_text("127\n")
            if task == "flanger":
                (d / "generated").mkdir()
                command(os.environ.get("VULTC", "vultc"), "-ccode", "-o", "generated/flanger", "flanger.vult", cwd=d)
                runtime = os.environ["VULT_RUNTIME"]
                (d / "build.txt").write_text(f"generated/flanger.cpp {runtime}/vultin.cpp -I{runtime}")
            p = subprocess.run([sys.executable, __file__, task, t], capture_output=True, text=True)
            ended = [line for line in p.stdout.splitlines() if line.startswith("completed\t")]
            ok = p.returncode == (1 if name else 0) and (bool(ended) and ends in ended[0] if ends else not ended)
            good = good and ok
            print(task, f"with {(new.strip() or 'without ' + old)[:60]!r}" if name else "solution", p.stdout.splitlines()[-1], "ok" if ok else "WRONG\n" + p.stdout + p.stderr)
    return good


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    if len(sys.argv) != 3 or sys.argv[1] not in ("flanger", "limiter", "detector", "selection"):
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as t:
        try:
            globals()[sys.argv[1]](pathlib.Path(sys.argv[2]).resolve(), pathlib.Path(t))
        except Exception as e:                               # a delivery that cannot be run fails; it does not stop the scoring
            row("completed", " ".join(str(e).split())[:300], False)
    hard = [v for v in rows if v is not None]
    print(f"{sum(hard)}/{len(hard)}")
    sys.exit(0 if all(hard) else 1)
