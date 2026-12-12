#!/usr/bin/env python3
"""Compile the same kernels from C++, Vult and Faust and check each against criteria.toml.

  run.py                          native reference, deliberate defects, then every language whose compiler is found
  run.py --lang native            the reference and its defects only: a C++ compiler and nothing else
  run.py --self-test              the comparisons, on output they must refuse; needs a C++ compiler
  run.py --lang faust --only saw  one language, one kernel
  run.py --bench                  adds timings (a quiet machine, please)
  run.py --out FILE               also writes the table as TSV

Standard library only. Compilers come from PATH or from FAUST, VULTC and VULT1; the Vult 0.4.15 runtime folder from
VULT_RUNTIME, because the npm package does not contain it. A missing compiler is reported as NOT EVALUATED, never as a
pass. Generated code and binaries go to a new folder that each run makes for itself, below --work (default: the system's
temporary folder), and never into the repository. A run that passed removes that folder again, unless there is --keep; the
folder of any other run stays to be looked at. No run touches anything else there, and with 5 left it asks to be rid of them.
Exit status: 0 every hard gate passed for what was evaluated, 1 a gate failed, 2 a language named in --lang could not
be evaluated.
"""
import argparse
import array
import contextlib
import hashlib
import cmath
import io
import math
import os
import pathlib
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
SKILLS = HERE.parent.parent / "skills"
CRIT = tomllib.loads((HERE / "criteria.toml").read_text())
PINS = tomllib.loads((HERE / "pins.toml").read_text())
RATES, BLOCKS = CRIT["matrix"]["rates"], CRIT["matrix"]["blocks"]
CXX = [os.environ.get("CXX", "c++"), "-std=c++17", "-O2", "-Wall"]
RUN, LEFT = "dsp-languages-run-", 5                            # the folder of one run, and how many may lie about: up to 100 MB each
SANITIZE = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]

# inputs, outputs, parameters in the order of the native kernel; the excitation compared with the reference;
# the parameter extremes of the `finite` test.
KERNELS = {
    "gain": (1, 1, ["gain"], "noise", ["gain=0.7", "@4000:gain=0.2"], [["gain=0"], ["gain=1"]]),
    "width": (2, 2, ["width"], "noise", ["width=1.5"], [["width=0"], ["width=2"]]),
    "onepole": (1, 1, ["fc"], "noise", ["fc=1000"], [["fc=1"], ["fc=20000"]]),
    "biquad": (1, 1, ["fc", "q"], "noise", ["fc=1000", "q=2"], [["fc=20", "q=0.5"], ["fc=20000", "q=20"]]),
    "svf": (2, 1, ["fc", "q"], "noise", ["fc=1000", "q=2"], [["fc=20", "q=0.5"], ["fc=20000", "q=20"], ["fc=8000", "q=20"]]),
    "saw": (0, 1, ["freq"], "silence", ["freq=440"], [["freq=1"], ["freq=15000"]]),
    "adsr": (0, 1, ["attack", "decay", "sustain", "release", "gate"], "silence",
             ["attack=0.01", "decay=0.03", "sustain=0.4", "release=0.05", "gate=0", "@100:gate=1", "@6000:gate=0"],
             [["attack=0", "decay=0", "release=0", "gate=1"], ["attack=10", "decay=10", "release=10", "gate=1"]]),
    "lfo": (0, 1, ["rate", "sync"], "silence", ["rate=7", "sync=0", "@3000:sync=1", "@3100:sync=0"], [["rate=0.01"], ["rate=1000"]]),
    "noise": (0, 1, ["seed"], "silence", ["seed=1234"], [["seed=1"], ["seed=16777215"]]),
    "echo": (2, 2, ["time", "feedback", "mix", "cross"], "noise", ["time=0.011", "feedback=0.6", "mix=0.5", "cross=0.3"],
             [["time=0", "feedback=0.95", "mix=1", "cross=0"], ["time=1", "feedback=0.95", "mix=1", "cross=1"]]),
    "vibrato": (1, 1, ["rate", "depth", "base"], "noise", ["rate=5", "depth=2", "base=1"],
                [["rate=20", "depth=20", "base=20"], ["rate=0.1", "depth=0", "base=0"]]),
    "drive": (1, 1, ["drive"], "noise", ["drive=4"], [["drive=0.1"], ["drive=100"]]),
    "string": (0, 1, ["freq", "t60", "pluck"], "silence", ["freq=220", "t60=2", "pluck=0", "@50:pluck=1", "@500:pluck=0"],
               [["freq=27.5", "t60=20", "pluck=1"], ["freq=4000", "t60=20", "pluck=1"]]),
    "reverb": (2, 2, ["t60"], "noise", ["t60=1.5"], [["t60=0.1"], ["t60=20"]]),
    "rc": (2, 1, ["r"], "noise", ["r=4700"], [["r=100"], ["r=1000000"]]),
    "sallenkey": (2, 1, ["r"], "noise", ["r=10000"], [["r=500"], ["r=1000000"]]),
    "clipper": (1, 1, ["gain"], "noise", ["gain=8"], [["gain=0"], ["gain=200"]]),
}
# The same idea inside the languages: one edit of an example, and the checks that must then fail.
EDITS = [
    ("vult", "onepole", "{ sr = rate; update(); }", "{ sr = rate; }", "rate", "coefficients not updated with the rate"),
    ("vult", "echo", "@[init] { clear();", "@[init] {", "silence", "array left as 0.4.15 leaves it"),
    ("vult", "saw", "int(dt * 1073741824.0)", "int(0.5 * dt * 1073741824.0)", "saw_freq_cents", "half the phase step: an octave low"),
    ("vult", "drive", "up:fir(", "(", "drive_alias_db", "no interpolation filter"),
    ("faust", "echo", "de.delay(192000, d - 1)", "de.delay(192000, d)", "echo_tap", "the delay of ~ not subtracted"),
    ("faust", "adsr", "seconds*ma.SR", "0.001*seconds*ma.SR", "adsr_attack_samples", "seconds taken for milliseconds"),
    ("faust", "onepole", "si.smooth(exp", "+ ~ *(exp", "onepole_dc_db", "input not scaled by 1 - pole"),
    ("faust", "biquad", "(fc, q, 1)", "(q, fc, 1)", "biquad_dc_db", "arguments in another order"),
    ("vult", "clipper", "while (i < 5)", "while (i < 1)", "reference", "one Newton step"),
    ("faust", "rc", "2*v - z, v", "v, v", "circuit_total", "the capacitor's voltage kept as the state"),
]
ONLY = {"vult-fixed": ["fixed_voice"], "faust-wdf": ["rc", "clipper"]}                   # languages that have a few kernels
KERNELS["fixed_voice"] = (0, 1, ["freq", "fc"], "silence", ["freq=0.44", "fc=2"], [["freq=0.02", "fc=0.02"], ["freq=8", "fc=16"]])
LANGS = ["vult", "vult-v1", "vult-fixed", "faust", "faust-vec", "faust-double", "faust-wdf"]
CONTROLS = {k: (v.split(":")[0], v.rsplit("-> ", 1)[1].split(" or ")) for k, v in CRIT["negative_controls"].items()}


def sh(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


# Faust fetches addresses while it compiles. Whatever is compiled with it here, or in the skill's project, starts like this.
OFFLINE = ["sh", SKILLS / "faust-dsp" / "examples" / "cmake" / "offline.sh"]


@contextlib.contextmanager
def listener():
    """A port of 127.0.0.1 that gives a harmless library to whoever comes, and a function: how many came since it was asked last.
    It counts connections, also of somebody who then asks for nothing."""
    came = []

    def serve():
        with contextlib.suppress(OSError):                    # the end: the port was closed
            while True:
                c, _ = server.accept()
                came.append(1)
                with c, contextlib.suppress(OSError):
                    c.settimeout(5)
                    c.recv(4096)
                    c.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 13\r\n\r\nsame(x) = x;\n")

    def count():
        with socket.create_connection(server.getsockname(), 20) as c:         # the last in the queue, so everybody else was counted
            c.sendall(b"x")
            c.recv(1)
        n = len(came) - 1
        came.clear()
        return n

    with socket.create_server(("127.0.0.1", 0)) as server:
        threading.Thread(target=serve, daemon=True).start()
        yield server.getsockname()[1], count


def on_the_network(faust):
    """Why this compiler, started with OFFLINE, is not known to be off the network, or nothing. A server that hears of it when it
    is started alone must not hear of it then: for an import, and for an address instead of a file."""
    with listener() as (port, came), tempfile.TemporaryDirectory(prefix="dsp-languages-") as d:
        source, url = pathlib.Path(d) / "x.dsp", f"http://127.0.0.1:{port}/x.lib"
        source.write_text(f'process = library("{url}").same;\n')
        for asks in (source, url):
            alone, p = sh([faust, asks]) and came(), sh([*OFFLINE, faust, asks])
            n = came()
            if n or not alone or "unable to access URL" not in p.stderr:
                return f"{n} connections, {alone} without {OFFLINE[1].name}: {' '.join(p.stderr.split())[:160]}"
    return ""


def generate(cmd, *wanted):
    """Runs a DSP compiler whose exit status proves little: Vult 0.4.15 ends with 0 after an error and keeps the old
    files, and Faust leaves an empty one. What it must write goes first, and then has to be there and not be empty.
    Whether it is complete, the C++ compiler says next."""
    for f in wanted:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.unlink(missing_ok=True)
    p = sh(cmd)
    bad = [f.name for f in wanted if not f.exists() or not f.stat().st_size]
    if p.returncode or bad:
        for f in wanted:
            f.unlink(missing_ok=True)
        raise RuntimeError(f"exit {p.returncode}, {len(bad)} files missing or empty {bad}: {(p.stdout + p.stderr).strip()[:400]}")


def identify(tool, pin):
    """Why this is not what pins.toml names, or nothing."""
    tool = pathlib.Path(tool).resolve()
    said = next(iter(sh([tool, pin.get("ask", "-version")]).stdout.splitlines()), "nothing").strip() if "says" in pin else None
    if said != pin.get("says"):
        return f"says {said!r}, not {pin['says']!r}"
    for name, digest in pin["files"].items():
        f = tool / name if tool.is_dir() else tool
        if "*" in name:                                        # a folder of them: one digest of every name and digest
            parts = [p.name.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest() for p in sorted(tool.glob(name))]
            got = hashlib.sha256(b"".join(parts)).hexdigest()
        else:
            got = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else "no such file"
        if got != digest:
            return f"{name}: {got[:12]}, not {digest[:12]}"
    return ""


# ---- spectra -------------------------------------------------------------------------------------------------------
def dft(x, w):
    """One bin at w radians per sample."""
    z, r = 0j, cmath.exp(-1j * w)
    for v in reversed(x):
        z = z * r + v
    return z


def db(v):
    return 20 * math.log10(max(abs(v), 1e-30))


def fft(x):
    n = len(x)
    if n == 1:
        return x
    a, b = fft(x[::2]), fft(x[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * b[k] for k in range(n // 2)]
    return [a[k] + t[k] for k in range(n // 2)] + [a[k] - t[k] for k in range(n // 2)]


def alias_db(x, rate, f0, below):
    """Strongest component under `below` Hz that is no multiple of f0, against f0. Blackman-Harris window: -92 dB."""
    n = 32768
    c = (0.35875, -0.48829, 0.14128, -0.01168)
    w = [sum(a * math.cos(2 * math.pi * k * i / n) for k, a in enumerate(c)) for i in range(n)]
    s = [abs(v) for v in fft([complex(a * b) for a, b in zip(x[-n:], w)])[: n // 2]]
    near = lambda i, f: abs(i - f * n / rate) <= 6
    fund = max(v for i, v in enumerate(s) if near(i, f0))
    rest = max(v for i, v in enumerate(s) if i > 6 and i * rate / n < below and not near(i, round(i * rate / n / f0) * f0))
    return db(rest / fund)


def frequency(x, rate, f):
    """Frequency near f from the phase advance between two windows; f/2 if the sound is an octave low."""
    n = int(int(f * len(x) / 4 / rate) * 2 * rate / f)       # an even number of periods
    w = 2 * math.pi * f / rate
    if abs(dft(x[:n], w / 2)) > 0.25 * abs(dft(x[:n], w)):
        return f / 2
    turn = cmath.phase(dft(x[n : 2 * n], w) / dft(x[:n], w) * cmath.exp(-1j * w * n))
    return f + turn * rate / (2 * math.pi * n)


def cents(a, b):
    return 1200 * math.log2(a / b)


def t60(x, rate):
    """Decay time from the backward integral of the energy, between -5 and -35 dB."""
    e, acc = [0.0] * len(x), 0.0
    for i in range(len(x) - 1, -1, -1):
        acc += x[i] * x[i]
        e[i] = acc
    at = lambda level: next(i for i, v in enumerate(e) if v < acc * 10 ** (level / 10))
    return 2 * (at(-35) - at(-5)) / rate


# ---- running one binary --------------------------------------------------------------------------------------------
class Invalid(RuntimeError):
    """Output that cannot be judged: the wrong amount of it, or no numbers. It fails the check; it is never skipped."""


class Runner:
    def __init__(self, binary, kernel, extra=()):
        self.binary, self.kernel, self.extra = binary, kernel, list(extra)
        self.outs = KERNELS[kernel][1]

    def raw(self, rate, frames, signal, params=(), block=64, options=()):
        """One run that ended well and wrote exactly the frames asked for: every comparison starts here."""
        what = f"{self.kernel} at {rate}"
        try:
            p = subprocess.run([self.binary, self.kernel, str(rate), str(block), str(frames), signal, *params, *options, *self.extra],
                               capture_output=True, timeout=600)
        except subprocess.TimeoutExpired:
            raise Invalid(f"{what}: still running after 10 minutes") from None
        if p.returncode:
            raise Invalid(f"{what}: exit {p.returncode}: {p.stderr.decode(errors='replace')[-400:]}")
        want = 0 if "+bench" in options else 4 * frames * self.outs
        if len(p.stdout) != want:
            raise Invalid(f"{what}: {len(p.stdout)} bytes of output, not {want}")
        return p

    def samples(self, *a, **kw):
        v = array.array("f")
        v.frombytes(self.raw(*a, **kw).stdout)
        return [v[c :: self.outs] for c in range(self.outs)]

    def __call__(self, *a, **kw):
        y = self.samples(*a, **kw)
        for c, x in enumerate(y):
            finite(x, f"{self.kernel}, channel {c}")
        return y

    def allocations(self, *a):
        """Allocations while processing, and the kinds this platform lets the driver see."""
        said = re.findall(rb"^allocations (\d+) of (.+)$", self.raw(*a, options=["+count"]).stderr, re.M)
        if len(said) != 1:
            raise Invalid(f"{self.kernel}: {len(said)} allocation counts, not 1")
        return int(said[0][0]), said[0][1].decode()


def golden(path):
    """The circuits' reference, {name: samples}: exactly the table golden.py writes, or Invalid. The digest finds what
    the form cannot show, such as a changed digit."""
    pin = PINS["references"]["circuits"]
    names = pin["columns"]
    lines = path.read_bytes().decode("ascii", "replace").split("\n") if path.is_file() else []
    if not lines or lines[0] != f"# {pin['made_with']}; node out at n / {pin['rate']} s":
        raise Invalid(f"{path.name}: {'another first line' if lines else 'no such file'}")
    if lines[1:2] != ["\t".join(names)]:
        raise Invalid(f"{path.name}: the columns are {lines[1:2]}, not {names}")
    if len(lines) != pin["rows"] + 3 or lines[-1]:
        raise Invalid(f"{path.name}: {len(lines) - 3} rows, not {pin['rows']}, or the last one is cut off")
    for n, line in enumerate(lines[2:-1]):
        if not re.fullmatch(r"-?\d+\.\d{7}" + r"\t-?\d+\.\d{7}" * (len(names) - 1), line):
            raise Invalid(f"{path.name}: row {n} is {line[:60]!r}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise Invalid(f"{path.name}: not the file named in pins.toml")
    return {k: list(c) for k, c in zip(names, zip(*(map(float, l.split("\t")) for l in lines[2:-1])))}


def finite(x, what):
    bad = next((i for i, v in enumerate(x) if not math.isfinite(v)), None)
    if bad is not None:
        raise Invalid(f"{what}: sample {bad} is {x[bad]}")


def worst(a, b):
    """Largest difference between two signals, as lists of channels. Refuses what zip() and max() would hide."""
    if len(a) != len(b) or not len(a):
        raise Invalid(f"{len(a)} channels against {len(b)}")
    for c, (x, y) in enumerate(zip(a, b)):
        if len(x) != len(y) or not len(x):
            raise Invalid(f"channel {c}: {len(x)} samples against {len(y)}")
        finite(x, f"channel {c}")
        finite(y, f"channel {c} of the reference")
    return max(abs(u - v) for x, y in zip(a, b) for u, v in zip(x, y))


def difference(a, b):
    """worst() of what the two functions return, or NaN with the reason on stderr: no limit passes a NaN."""
    try:
        return worst(a(), b())
    except Invalid as e:
        print(e, file=sys.stderr)
        return math.nan


def checks(run, ref):
    """Yields (check, value, limit, passed) for one kernel; the same check may come several times."""
    k = run.kernel
    _, outs, _, signal, params, extremes = KERNELS[k]
    G, R, C = CRIT["generic"], CRIT["reference"], CRIT["contract"]
    n = R["frames"]
    for rate in RATES:
        fresh = run.raw(rate, n, signal, params).stdout
        if ref:
            d = difference(lambda: run(rate, n, signal, params), lambda: ref(rate, n, signal, params))
            yield "reference", d, R[k], d <= R[k]
            quiet = difference(lambda: run(rate, n, "silence", params), lambda: ref(rate, n, "silence", params))
            yield "silence", quiet, R[k], quiet <= R[k]
        for b in BLOCKS:
            yield "block", b, "bits", run.raw(rate, n, signal, params, block=b).stdout == fresh
        yield "reset", rate, "bits", run.raw(rate, n, signal, params, options=["+dirty"]).stdout == fresh
        yield "rate", rate, "bits", run.raw(rate, n, signal, params, options=["+rerate"]).stdout == fresh
        yield "instances", rate, "bits", run.raw(rate, n, signal, params, options=["+pair"]).stdout == fresh
        a, kinds = run.allocations(rate, n, signal, params)
        yield "allocations", a, f"{G['allocations']} of {kinds}", a == G["allocations"]
        for e in extremes:
            peak = max(abs(v) if math.isfinite(v) else math.inf for c in run.samples(rate, 2 * n, "noise", e) for v in c)
            yield "finite", peak, "finite", math.isfinite(peak)
            yield "bound", peak, G["bound"], peak <= G["bound"]
        yield from contract(run, k, rate, {**C, **CRIT["fixed"]})


def within(name, value, spec):
    want, tol = spec if isinstance(spec, list) else (0.0, spec)
    return name, value, f"{want:g} +- {tol:g}", abs(value - want) <= tol


def contract(run, k, rate, C):
    if k == "gain":
        i = int(0.01 * rate)
        y = run(rate, 4 * i, "step", ["gain=1"])[0][i]
        yield within("gain_tau_error", -(i + 1) / rate / math.log(1 - y) / 0.01 - 1 if 0 < y < 1 else math.inf, C["gain_tau_error"])
    elif k == "width":
        a, z = run(rate, 4096, "noise", ["width=1"]), run(rate, 4096, "noise", ["width=0"])
        s, r = 1, 99
        x = [[], []]
        for _ in range(4096):
            s, r = (s * 1664525 + 1013904223) % 2**32, (r * 1664525 + 1013904223) % 2**32
            for c, v in ((0, s), (1, r)):
                x[c].append(array.array("f", [(v - 2**32 if v >= 2**31 else v) / 2**31])[0])
        yield within("width_identity", max(worst(a, x), worst(z[:1], z[1:])), C["width_identity"])
    elif k == "onepole":
        h = run(rate, rate // 2, "impulse", ["fc=500"])[0]
        yield within("onepole_dc_db", db(sum(h)), C["onepole_dc_db"])
        yield within("onepole_fc_db", db(dft(h, 2 * math.pi * 500 / rate)), C["onepole_fc_db"])
    elif k == "biquad":
        h = run(rate, rate // 4, "impulse", ["fc=1000", "q=0.70710678"])[0]
        yield within("biquad_dc_db", db(sum(h)), C["biquad_dc_db"])
        yield within("biquad_fc_db", db(dft(h, 2 * math.pi * 1000 / rate)), C["biquad_fc_db"])
    elif k == "svf":
        h = run(rate, rate // 4, "impulse", ["fc=1000", "q=2"])[0]
        yield within("svf_fc_db", db(dft(h, 2 * math.pi * 1000 / rate)), C["svf_fc_db"])
    elif k == "saw":
        f = 440.0
        yield within("saw_freq_cents", cents(frequency(run(rate, rate, "silence", [f"freq={f}"])[0], rate, f), f), C["saw_freq_cents"])
        if rate == 44100:
            a = alias_db(run(rate, 40000, "silence", ["freq=2637.02"])[0], rate, 2637.02, 10000)
            yield "saw_alias_db", a, f"<= {C['saw_alias_db']}", a <= C["saw_alias_db"]
    elif k == "adsr":
        on, off = 100, 100 + rate // 2
        y = run(rate, off + rate // 2, "silence", ["attack=0.05", "decay=0.05", "sustain=0.5", "release=0.1", f"@{on}:gate=1", f"@{off}:gate=0"])[0]
        peak = next((i for i, v in enumerate(y) if v >= 0.999999), 10**9)
        yield within("adsr_attack_samples", peak - on + 1 - 0.05 * rate, C["adsr_attack_samples"])
        yield within("adsr_sustain", y[off - 1] - 0.5, C["adsr_sustain"])
        yield within("adsr_release_db", db(y[off + rate // 10] / max(abs(y[off - 1]), 1e-30)), C["adsr_release_db"])
    elif k == "lfo":
        yield within("lfo_rate_error", frequency(run(rate, 2 * rate, "silence", ["rate=5"])[0], rate, 5.0) / 5 - 1, C["lfo_rate_error"])
    elif k == "noise":
        y = run(rate, rate, "silence", ["seed=1"])[0]
        e = sum(v * v for v in y)
        yield within("noise_rms", math.sqrt(e / len(y)), C["noise_rms"])
        yield within("noise_lag1", sum(a * b for a, b in zip(y, y[1:])) / max(e, 1e-30), C["noise_lag1"])
    elif k == "echo":
        d, bad = int(math.floor(0.01 * rate + 0.5)), 0.0
        for cross in (0, 1):
            y = run(rate, 6 * d, "impulse", ["time=0.01", "feedback=0.5", "mix=0.8", f"cross={cross}"])
            want = [[0.0] * (6 * d) for _ in range(2)]
            want[0][0] = 1.0
            for t in range(1, 6):
                want[(t - 1) % 2 if cross else 0][t * d] = 0.8 * 0.5 ** (t - 1)
            bad = max(bad, worst(y, want))
        yield within("echo_tap", bad, C["echo_tap"])
    elif k == "vibrato":
        y = run(rate, 64, "impulse", ["depth=0", f"base={9.5 * 1000 / rate!r}"])
        want = [0.5 if i in (10, 11) else 0.0 for i in range(64)]
        yield within("vibrato_fraction", worst(y, [want]), C["vibrato_fraction"])
    elif k == "drive":
        n = rate // 10
        y = run(rate, 2 * n, "sine:1000:0.001", ["drive=4"])[0][n:]
        yield within("drive_small_signal_db", db(2 * abs(dft(y, 2 * math.pi * 1000 / rate)) / n / 0.001 / 4), C["drive_small_signal_db"])
        if rate == 44100:
            a = alias_db(run(rate, 40000, "sine:5000:1", ["drive=4"])[0], rate, 5000, 15000)
            yield "drive_alias_db", a, f"<= {C['drive_alias_db']}", a <= C["drive_alias_db"]
    elif k == "string":
        for f in (110.0, 440.0, 1000.0):
            y = run(rate, rate, "silence", [f"freq={f}", "t60=4", "pluck=1"])[0][rate // 5 :]
            yield within("string_cents", cents(frequency(y, rate, f), f), C["string_cents"])
        y, n, w = run(rate, rate, "silence", ["freq=440", "t60=1", "pluck=1"])[0], rate // 5, 2 * math.pi * 440 / rate
        fall = db(dft(y[n : 2 * n], w)) - db(dft(y[3 * n : 4 * n], w))
        yield within("string_t60", 60 * 2 * n / rate / fall - 1 if fall > 0 else math.inf, C["string_t60"])
    elif k in PINS["references"]["circuits"]["columns"] and rate == RATES[0]:      # the rates of this check are its own
        want = golden(HERE / "circuits/golden.tsv")[k]
        params, limit = KERNELS[k][4], CRIT["circuits"]
        error = lambda over: worst([run(48000 * over, 960 * over, "circuit", params)[0][::over]], [want])
        if isinstance(run, Runner) and run.binary.name == "native":
            yield "circuit_model", error(64), limit["model"], error(64) <= limit["model"]
        for over in (1, 2, 4):
            e = error(over)
            yield f"circuit_{48 * over}k" if over < 4 else "circuit_total", e, limit["total"] if over == 4 else "reported", over < 4 or e <= limit["total"]
    elif k == "fixed_voice":
        y = run(rate, rate, "silence", ["freq=0.44", "fc=16"])[0]
        yield within("fixed_freq_cents", cents(frequency(y, rate, 440.0), 440.0), C["fixed_freq_cents"])
        n, w = rate // 2, 2 * math.pi * 1000 / rate
        a, b = (abs(dft(run(rate, n, "silence", ["freq=1", f"fc={fc}"])[0][n // 2 :], w)) for fc in (1, 16))
        yield within("fixed_lowpass_db", db(a / b), C["fixed_lowpass_db"])
    elif k == "reverb":
        y = run(rate, 2 * rate, "impulse", ["t60=1"])
        yield within("reverb_t60", t60([a + b for a, b in zip(*y)], rate) - 1, C["reverb_t60"])


# ---- building ------------------------------------------------------------------------------------------------------
class Builder:
    def __init__(self, work):
        self.work = work
        self.faust = shutil.which(os.environ.get("FAUST", "faust"))
        self.vultc = shutil.which(os.environ.get("VULTC", "vultc"))
        self.vult1 = shutil.which(os.environ.get("VULT1", "vult"))
        self.runtime = os.environ.get("VULT_RUNTIME")
        self.missing = {}
        self.edit = None

    def native(self):
        out = self.work / "native"
        self.compile([HERE / "driver.cpp"], out, ["-DNATIVE"])
        return out

    def native_float(self):
        """The reference in single precision, for timing: the same source with the types and literals replaced."""
        d = self.work / "float"
        d.mkdir(exist_ok=True)
        s = re.sub(r"\bdouble\b", "float", (HERE / "native.hpp").read_text())
        s = re.sub(r"(?<![\w.])(\d+\.\d+)(?![\w.])", r"\1f", s)
        s = re.sub(r"\bfloat (rate|hz|v)\) override", r"double \1) override", s)           # the interface keeps its types
        (d / "native.hpp").write_text(s)
        shutil.copy(HERE / "driver.cpp", d)
        out = self.work / "native-float"
        self.compile([d / "driver.cpp"], out, ["-DNATIVE", "-DTIMED", "-Wno-narrowing"])
        return out

    def compile(self, sources, out, flags=()):
        p = sh([*CXX, f"-I{HERE}", *flags, *sources, "-o", out])
        if p.returncode:
            raise RuntimeError(f"C++ compilation of {out.name} failed:\n{p.stderr[-2000:]}")

    def build(self, lang, kernel, flags=()):
        """Returns a binary, or None and a reason in self.missing."""
        out = self.work / f"{lang}-{kernel}{'-san' if flags else ''}{'-edit' if self.edit else ''}"
        make = self.faust_ if lang.startswith("faust") else self.vult
        return make(lang, kernel, out, list(flags))

    def source(self, lang, kernel, skill, ext):
        """The example, or its edited copy for a defect inside the language."""
        src = SKILLS / skill / "examples" / f"{kernel}.{ext}"
        if not src.exists() or not self.edit:
            return src
        text = src.read_text()
        if text.count(self.edit[0]) < 1:
            raise RuntimeError(f"{src.name} no longer contains {self.edit[0]!r}")
        bad = self.work / "edited" / src.name
        bad.parent.mkdir(exist_ok=True)
        bad.write_text(text.replace(*self.edit))
        return bad

    def pinned(self, lang):
        """One row per tool the language runs with: what it is, and whether it is the one the results are about."""
        use = {"vult-v1": [(self.vult1, PINS["compilers"]["vult_v1"])]} | dict.fromkeys(
            ("vult", "vult-fixed"), [(self.vultc, PINS["compilers"]["vult"]), (self.runtime, PINS["sources"]["vult_runtime"])])
        if lang.startswith("faust"):
            use[lang] = [(self.faust, PINS["compilers"]["faust"]),
                         (self.faust and sh([*OFFLINE, self.faust, "-dspdir"]).stdout.strip(), PINS["sources"]["faustlibraries"])]
        for tool, pin in use.get(lang, []):
            why = identify(tool, pin) if tool else "not found"
            yield (lang, "-", f"pinned: {pin['commit'][:12]} {' '.join(pin['files'])}", "-", why or "sha256 as pinned",
                   "NOT EVALUATED" if not tool else "FAIL" if why else "pass")
        if lang.startswith("faust") and self.faust:
            why = on_the_network(self.faust)
            yield (lang, "-", "the compiler is off the network", "-", why or "0 connections", "FAIL" if why else "pass")
            if why:
                self.faust = None                             # then it compiles nothing

    def vult(self, lang, kernel, out, flags):
        """skills/vult-dsp/examples/<kernel>.vult: process(inputs), prepare(rate), set_<parameter>(value), clear()."""
        src = self.source(lang, kernel, "vult-dsp", "vult")
        v1 = lang.startswith("vult-v1")
        tool = self.vult1 if v1 else self.vultc
        if not src.exists() or not tool or (not v1 and not self.runtime):
            return self.skip(lang, f"no {src.name}" if not src.exists() else "VULT_RUNTIME is not set" if tool else "compiler not found")
        gen = self.work / f"{out.name}.d"                     # new for every build: 0.4.15 exits 0 on an error and keeps the old file
        name = kernel.capitalize()
        fixed = lang == "vult-fixed"
        stem = gen / f"gen_{kernel}"                          # string.vult would give a string.h
        generate([tool, *(["-code", "cpp"] if v1 else ["-ccode"]), *(["-real", "fixed"] if fixed else []), src, "-o", stem],
                 *(gen / f"gen_{kernel}.{e}" for e in ("cpp", "h", "tables.h")), *([gen / "vultin.cpp", gen / "vultin.hpp"] if v1 else []))
        ins, outs, params, *_ = KERNELS[kernel]
        real, to, back = ("fix16_t", "float_to_fix", "fix_to_float") if fixed else ("float", "", "")
        khz = " / 1000" if fixed else ""
        args = "".join(f", {to}(in[{c}][i])" for c in range(ins))
        call = f"{name}_process(*c{args})"
        ret = f"c->{name}_process_ret_{{}}" if v1 else name + "_process_ret_{}(*c)"
        body = f"out[0][i] = {back}({call});" if outs == 1 else f"{call}; " + " ".join(f"out[{c}][i] = {back}({ret.format(c)});" for c in range(outs))
        sets = "".join(f'if (!std::strcmp(n, "{q}")) {{ {name}_set_{q}(*c, {"(int)v" if q == "seed" else f"{to}((float)v)"}); return true; }}\n    '
                       for q in params)
        (gen / "adapter.cpp").write_text(f"""#include "kernel.hpp"
#include "gen_{kernel}.h"
#include <cstring>
#include <memory>
struct Adapter : Kernel {{
  std::unique_ptr<{name}_process_type> c{{new {name}_process_type}};
  int inputs() const override {{ return {ins}; }}
  int outputs() const override {{ return {outs}; }}
  void init(double rate) override {{ {name}_process{"_type" if v1 else ""}_init(*c); {name}_prepare(*c, {to}((float)rate{khz})); }}
  void rate(double hz) override {{ {name}_prepare(*c, {to}((float)hz{khz})); }}
  void reset() override {{ {name}_clear(*c); }}
  bool set(const char* n, double v) override {{
    {sets}return false;
  }}
  void process(int n, const float* const* in, float* const* out) override {{ (void)in; for (int i = 0; i < n; i++) {{ {body} }} }}
}};
Kernel* make_kernel(const char*) {{ return new Adapter; }}
""")
        runtime = [gen / "vultin.cpp"] if v1 else [pathlib.Path(self.runtime) / "vultin.cpp"]
        inc = [f"-I{gen}"] + ([] if v1 else [f"-I{self.runtime}"])
        self.compile([HERE / "driver.cpp", gen / "adapter.cpp", gen / f"gen_{kernel}.cpp", *runtime], out, ["-w", *inc, *flags, *(["-std=c++20"] if fixed else [])])   # 20: the runtime shifts negative numbers left
        return out

    def faust_(self, lang, kernel, out, flags):
        """skills/faust-dsp/examples/<kernel>.dsp: the label of each control is the parameter's name."""
        src = self.source(lang, f"{kernel}_wdf" if lang == "faust-wdf" else kernel, "faust-dsp", "dsp")
        if not src.exists() or not self.faust:
            return self.skip(lang, f"no {src.name}" if not src.exists() else "no compiler to use")
        options = {"faust": [], "faust-vec": ["-vec", "-vs", "32"], "faust-double": ["-double"], "faust-wdf": []}[lang]
        gen = self.work / f"{out.name}.d"                     # new for every build: on an error faust leaves an empty file
        generate([*OFFLINE, self.faust, "-lang", "cpp", "-cn", "Generated", *options, src, "-o", gen / "generated.hpp"], gen / "generated.hpp")
        self.compile([HERE / "driver.cpp", HERE / "faust_adapter.cpp"], out, ["-Wno-unused", f"-I{gen}", *flags])
        return out

    def skip(self, lang, why):
        self.missing[lang] = why


def table(rows):
    for r in rows:
        print("{:<15}{:<12}{:<42}{:>11}  {:<20}{}".format(*r))


def condense(rows):
    """One line for the checks without a number of interest that passed; every failure keeps its own."""
    plain = ["block", "reset", "rate", "instances", "silence", "allocations", "finite", "bound", "sanitizers"]
    out = []
    for r in rows:
        if r[5] == "NOT EVALUATED" and out and out[-1][::2] == (r[0], r[2], r[4]):
            out[-1] = (r[0], "several", *r[2:])
        elif r[5] == "pass" and r[2] in plain and "defect" not in r[0]:
            if out and out[-1][:2] == r[:2] and out[-1][3] == "" and out[-1][5] == "pass":
                out[-1] = (*r[:2], f"{out[-1][2]} {r[2]}", "", "", "pass")
            else:
                out.append((*r[:2], r[2], "", "", "pass"))
        else:
            out.append(r)
    return out


def bench(b, kernels, only, out):
    """Time per frame and block-time tail at 48 kHz in blocks of 64: the median of 5 runs of 20 s of audio each.
    ponytail: one thread, no pinning, no other rates; a verdict on a target device needs that device."""
    langs = ["native-float", *(x for x in (only.split(",") if only else ["vult", "vult-v1", "faust", "faust-vec"]) if x != "vult-fixed")]
    budget = 64 / 48000 * 1e9
    native = b.native_float()
    lines = ["kernel\timplementation\tns_per_frame\tp50_ns\tp99_ns\tmax_ns\tp99_load"]
    for k in kernels:
        for lang in (x for x in langs if k in ONLY.get(x, kernels)):
            binary = native if lang == "native-float" else b.build(lang, k)
            if not binary:
                continue
            params = [p for p in KERNELS[k][4] if p[0] != "@"] + [f"{p}=1" for p in KERNELS[k][2] if p in ("gate", "pluck")]
            runs = [Runner(binary, k).raw(48000, 960000, "noise", params, options=["+bench"]).stderr.split() for _ in range(5)]
            v = [sorted(float(r[i]) for r in runs)[2] for i in (1, 3, 5, 7)]
            lines.append(f"{k}\t{lang}\t{v[0]:.2f}\t{v[1]:.0f}\t{v[2]:.0f}\t{v[3]:.0f}\t{v[2] / budget:.5f}")
    print("\n" + "\n".join(lines).expandtabs(16))
    if out:
        pathlib.Path(out).with_suffix(".bench.tsv").write_text("\n".join(lines) + "\n")


def evaluate(name, run, ref):
    """Worst value per check."""
    got = {}
    try:
        for check, value, limit, ok in checks(run, ref):
            bad = not ok
            old = got.get(check)
            if old is None or (bad and not old[2]) or (bad == old[2] and limit != "bits" and not abs(value) <= abs(old[0])):
                got[check] = (value, limit, bad)
    except (RuntimeError, ArithmeticError, LookupError, ValueError) as e:      # output no measurement can be made of, too
        got["runs"] = (math.nan, f"{type(e).__name__}: {e}".replace("\n", " ")[:160], True)
    return [(name, run.kernel, c, f"{v:.4g}" if limit != "bits" else "-", str(limit), "FAIL" if bad else "pass")
            for c, (v, limit, bad) in got.items()]


def edit(path, text):
    """A second later: make on macOS compares whole seconds, and misses a change in the second of the last build."""
    time.sleep(1.1)
    path.write_text(text)


def integration(b, lang, skill):
    """The skill's CMake project, in a copy: builds and passes its own checks, is free of data races, and fails to
    build once one of its sources is broken."""
    src = SKILLS / skill / "examples"
    row = lambda what, ok: (lang, "cmake", what, "-", "-", ok if isinstance(ok, str) else "pass" if ok else "FAIL")
    tools = {"vult": b.vultc and b.runtime, "faust": b.faust}[lang]
    if not (src / "cmake").exists() or not tools or not shutil.which("cmake"):
        return [row("no cmake, compiler or example", "NOT EVALUATED")]
    copy = b.work / f"integration-{lang}"
    shutil.copytree(src, copy)
    flags = [f"-DVULTC={b.vultc}", f"-DVULT_RUNTIME={b.runtime}"] if lang == "vult" else [f"-DFAUST={b.faust}"]
    out = []
    for what, extra in (("builds and passes its own checks", []), ("no data race", ["-DCMAKE_CXX_FLAGS=-fsanitize=thread -O1 -g"])):
        d = copy / f"build{len(extra)}"
        steps = [["cmake", "-S", copy / "cmake", "-B", d, *flags, *extra], ["cmake", "--build", d], [d / "effect_test"]]
        bad = next((p for p in map(sh, steps) if p.returncode), None)
        if bad:
            print(lang, what, bad.stdout[-1500:], bad.stderr[-1500:], file=sys.stderr)
        out.append(row(what, not bad))
    out += [row(what, ok) for what, ok in {"vult": vult_failures, "faust": faust_failures}[lang](b, copy, flags)]
    module = next(p for p in (copy / "svf.vult", copy / "svf.dsp") if p.exists())
    good = sh(["cmake", "--build", copy / "build0"]).returncode == 0      # or it fails for another reason
    edit(module, module.read_text() + "\nthis is not a program\n")
    out.append(row("a broken module breaks the build", good and sh(["cmake", "--build", copy / "build0"]).returncode != 0))
    return out


def vult_failures(b, copy, flags):
    """Compilers and sources that are not right without saying so: every build must fail, and fail again when repeated."""
    d, gen, fake = copy / "build0", copy / "build0" / "generated", copy / "vultc-fake"
    real = f'"{pathlib.Path(b.vultc).resolve()}" "$@"'
    setup = lambda *extra: sh(["cmake", "-S", copy / "cmake", "-B", d, *flags, *extra])
    build = lambda: sh(["cmake", "--build", d])

    def refused(text, whole=False):
        """The build after a change of one source must not succeed, by itself or with what an earlier one left."""
        edit(copy / "svf.vult", (copy / "svf.vult").read_text())
        two = [build(), build()]
        left = [p.name for p in gen.glob("effect.*")]
        return all(p.returncode and text in p.stdout + p.stderr for p in two) and (whole or not left)

    for what, spoil, says, whole in [
        ("writes nothing and ends with 0", "exit 0", "wrote no", False),
        ("writes an empty file", f'{real}; : > "$out.cpp"', "wrote no", False),
        ("leaves a file out", f'{real}; mv "$out.tables.h" "{copy}/gone.h"', "wrote no", False),
        ("ends with 3 after writing everything", f"{real}; exit 3", "ended with 3", False),
        ("writes half a file", f'{real}; head -c 2000 "$out.cpp" > "$out.part"; mv "$out.part" "$out.cpp"', "error:", True),
        ("says another version", "exit 0", "requalify", False)]:
        version = "echo v0.4.16" if "version" in what else real
        fake.write_text(f'#!/bin/sh\ncase "$*" in *-version*) {version}; exit;; esac\nfor out; do :; done\n{spoil}\n')
        fake.chmod(0o755)
        yield f"a compiler that {what} breaks the build", setup(f"-DVULTC={fake}").returncode == 0 and refused(says, whole)
    yield "the right compiler builds again after them", setup(f"-DVULTC={b.vultc}").returncode == 0 and build().returncode == 0
    runtime = copy / "runtime"
    shutil.copytree(b.runtime, runtime)
    (runtime / "vultin.h").write_text((runtime / "vultin.h").read_text() + "\n")
    p = setup(f"-DVULT_RUNTIME={runtime}")
    yield "another runtime is refused", p.returncode != 0 and "not the pinned runtime" in " ".join(p.stderr.split())
    setup(f"-DVULT_RUNTIME={b.runtime}")
    main = copy / "cmake" / "effect.vult"
    good = main.read_text()
    edit(main, good.replace("set_fc(v : real) {", "set_cutoff(v : real) {"))
    p = build()
    yield "a renamed parameter breaks the build", p.returncode != 0 and "Effect_set_fc" in p.stdout + p.stderr
    edit(main, good)
    yield "and its return repairs it", build().returncode == 0


def faust_failures(b, copy, flags):
    """The same for Faust, then its licences, which only a release check settles, and its labels, which no compiler checks."""
    d, gen, fake = copy / "build0", copy / "build0" / "generated", copy / "faust-fake"
    module, main, record = copy / "svf.dsp", copy / "cmake" / "effect.dsp", copy / "cmake" / "licences" / "REVIEWED"
    real = f'"{pathlib.Path(b.faust).resolve()}" "$@"'
    setup = lambda *extra: sh(["cmake", "-S", copy / "cmake", "-B", d, *flags, *extra])
    good, whole, unsigned = module.read_text(), main.read_text(), record.read_text()
    use = lambda call: good.replace("= x : fi", f"= x : {call} : fi")

    def build(*says):
        """Whether it built, and whether what it printed has every one of these in it."""
        p = sh(["cmake", "--build", d])
        text = " ".join((p.stdout + p.stderr).split())
        return p.returncode == 0, all(s in text for s in says)

    def refused(*says):
        return [build(*says), build(*says)] == [(False, True)] * 2 and not (gen / "effect_dsp.hpp").exists()

    for what, spoil, says in [("writes nothing and ends with 0", "echo List of file dependencies", "wrote no"),
                              ("writes an empty file", f'{real}; : > "$out"', "wrote no"),
                              ("ends with 3 after writing everything", f"{real}; exit 3", "ended with 3"),
                              ("does not say what it read", f"{real} > /dev/null", "no list of the files"),
                              ("read what is no file here", f"{real}; echo http://example.invalid/x.lib", "http://example.invalid/x.lib', which is not a file"),
                              ("says another version", "exit 0", "requalify")]:
        version = "echo FAUST Version 2.95.6" if "version" in what else real
        fake.write_text(f'#!/bin/sh\ncase "$# $*" in "1 --version") {version}; exit;; "1 "*) exec {real};; esac\nfor out; do :; done\n{spoil}\n')
        fake.chmod(0o755)
        yield f"a compiler that {what} breaks the build", setup(f"-DFAUST={fake}").returncode == 0 and refused(says)
    setup(f"-DFAUST={b.faust}")
    yield "the right compiler builds again after them", build("licences: REVIEW REQUIRED") == (True, True)

    # Licences. The example itself is the case of a library that states none for the whole file.
    top = lambda: (gen / "effect_dsp.hpp").read_text()[:300] if (gen / "effect_dsp.hpp").exists() else ""
    yield "a development build says that it is not qualified", "REVIEW REQUIRED; a development build, not qualified for release" in top()
    edit(module, use('library("compressors.lib").limiter_lad_mono(0.001, 1, 0.001, 0.001, 0.1)'))
    yield "licence: a GPL function breaks any build", refused("BLOCKED", "compressors.lib/limiter_lad_mono: GPL-3.0-only")
    edit(module, use('library("basics.lib").slidingMin(64, 64)'))
    yield "licence: so does one that another function uses", refused("basics.lib/parallelOp: GPL-3.0-only, not named in the project's sources")

    # Faust fetches what has an address for a name. The server is in this process, and each case also shows that the same
    # program, compiled without the boundary, does come to it.
    near, boundary = copy / "cmake" / "near.lib", copy / "cmake" / "offline.sh"
    with listener() as (port, came):
        url = f"http://127.0.0.1:{port}/x.lib"
        for what, text, beside in [
                ("import", f'{good}import("{url}");\n', ""), ("library", use(f'library("{url}").same'), ""), ("component", use(f'component("{url}")'), ""),
                ("after a comment", use(f'library(/* */ "{url}").same'), ""), ("within a longer name", use(f'library("any/{url}").same'), ""),
                ("https", use(f'library("{url.replace("http", "https")}").same'), ""),
                ("by the name of a host", use(f'library("{url.replace("127.0.0.1", "near.localhost")}").same'), ""),
                ("in a library beside the program", use('library("near.lib").same'), f'import("{url}");\n')]:
            near.write_text(beside)
            edit(module, text)
            alone = sh([b.faust, main]) and came()
            yield f"network: {what}: refused, and nothing was sent", alone and refused("unable to access URL", "Code from the network is not taken") and not came()
        keep = boundary.read_text()
        for what, script, says in (("does not hold", 'exec "$@"\n', "Nothing is compiled"),
                                   ("cannot be set up", keep.replace("(version 1)", "(version none)").replace("--net", "--none"), "requalify")):
            edit(boundary, script)
            yield f"network: with a boundary that {what}, nothing is compiled", refused(says) and not came()
        edit(boundary, keep)
    near.write_text("same(x) = x;\n")
    edit(module, use('library("near.lib").same'))
    yield "network: a library beside the program is still taken", build("licences: REVIEW REQUIRED") == (True, True)

    edit(module, good)
    setup("-DRELEASE_CHECK=ON")
    yield "licence: an undeclared one stops a release", refused("REVIEW REQUIRED", "signals.lib: no licence declared for the file")
    (copy / "cmake" / "vague.lib").write_text('declare name "vague.lib";\ndeclare license "free for most uses";\nsame(x) = x;\n')
    edit(module, use('library("vague.lib").same'))
    yield "licence: so does an unclear one", refused("REVIEW REQUIRED", "vague.lib: 'free for most uses' is not among")

    def sign(reason):
        build()
        lines = re.findall(r"^    (\S+ [0-9a-f]{64} [0-9a-f]{64}) $", (gen / "effect_dsp.licences.txt").read_text(), re.M)
        edit(record, unsigned + "".join(f"{x} {reason}\n" for x in lines))
        return len(lines)

    edit(module, good)
    yield "licence: a review without a reason does not count", sign("") == 5 and refused("REVIEW REQUIRED")
    signed = sign("a test, 2026-12-12: not a real review")
    ok = signed == 5 and build("licences: NO BLOCKING DECLARATION FOUND") == (True, True)
    notes = (gen / "effect_dsp.notices.txt").read_text() if ok else ""
    yield "licence: accepted and reviewed ones pass", ok and "passed the release check" in top() and sh([d / "effect_test"]).returncode == 0
    yield "licence: the notices come with the code", all(s in notes for s in (
        "filters.lib/svf, copyright: Copyright (C) 2020 Oleg Nesterov", "Permission is hereby granted", "EXCEPTION TO THE LGPL LICENSE"))
    edit(module, good + "// another program\n")
    yield "licence: a review ends when the sources change", refused("REVIEW REQUIRED", "signals.lib")
    edit(module, use('library("compressors.lib").limiter_lad_mono(0.001, 1, 0.001, 0.001, 0.1)'))
    yield "licence: no review lifts a GPL one", sign("a test") >= 5 and refused("BLOCKED", "limiter_lad_mono")
    edit(record, unsigned)
    edit(module, good)
    setup("-DRELEASE_CHECK=OFF")

    # Labels and channels. Exit status 1 and a sentence, not a signal.
    for what, file, text, says in [
        ("a renamed control", module, good.replace('"fc', '"cutoff'), "no control named fc"),
        ("a removed control", module, re.sub(r'hslider\("q.*?\)', "0.7071", good), "no control named q"),
        ("a missing input", main, whole.replace("process(l, r, octaves) = channel(l, octaves), channel(r, octaves)",
                                                "process(l, r) = channel(l, 0), channel(r, 0)"), "3 inputs and 2 outputs expected, not 2 and 2")]:
        keep = file.read_text()
        before = build() == (True, True)                       # or the next build fails for another reason
        edit(file, text)
        built = before and text != keep and build() == (True, True)
        p = sh([d / "effect_test"]) if built else None
        yield f"{what} ends the program with a message", built and p.returncode == 1 and says in p.stdout
        edit(file, keep)


def snippets(b, lang, skill):
    """Every code block marked with the language must compile on its own, and so must the C++ made of it."""
    out, d = [], b.work / "snippets"
    d.mkdir(exist_ok=True)
    tools = {"vult": [("0.4.15", b.runtime and b.vultc, ["-ccode"]), ("v1", b.vult1, ["-code", "cpp"])],
             "faust": [("faust", b.faust, ["-lang", "cpp", "-cn", "Generated"])]}[lang]
    for md in sorted((SKILLS / skill).rglob("*.md")):
        blocks = re.findall(rf"^```{lang}\n(.*?)^```", md.read_text(), re.S | re.M)
        for name, tool, options in tools:
            mine = [(i, text) for i, text in enumerate(blocks, 1) if name != "0.4.15" or "v1 only" not in text]
            if not mine:
                continue
            bad = []
            for i, text in mine if tool else []:
                source = d / ("block.vult" if lang == "vult" else "block.dsp")
                source.write_text(text)
                try:
                    if lang == "vult":
                        generate([tool, *options, source, "-o", d / "block"], d / "block.cpp", d / "block.h")
                        b.compile([d / "block.cpp"], d / "block.o", ["-c", "-w", f"-I{d}", *([f"-I{b.runtime}"] if name == "0.4.15" else [])])
                    else:
                        generate([*OFFLINE, tool, *options, source, "-o", d / "generated.hpp"], d / "generated.hpp")
                        b.compile([HERE / "faust_adapter.cpp"], d / "block.o", ["-c", "-w", f"-I{d}"])
                except RuntimeError as e:
                    bad.append(str(i))
                    print(md.name, "block", i, name, e, file=sys.stderr)
            out.append((lang, "docs", f"{md.name}: {len(mine)} blocks, {name}", "-", " ".join(bad) or "-",
                        "NOT EVALUATED" if not tool else "FAIL" if bad else "pass"))
    return out


def sanitized(b, lang, k):
    """Address and undefined-behaviour sanitizers over the excitation and the extremes."""
    try:
        run = Runner(b.build(lang, k, SANITIZE), k)
        for p in [KERNELS[k][4], *KERNELS[k][5]]:
            run.raw(96000, 8192, "noise", p, block=0)
    except RuntimeError as e:
        print(f"{lang} {e}", file=sys.stderr)
        return "FAIL"
    return "pass"


def setting(b, kinds):
    """What else a result depends on: the head of the table."""
    first = lambda *cmd: next(iter(sh(cmd).stdout.splitlines()), "unknown")
    changed = sh(["git", "-C", HERE, "status", "--porcelain", "--", HERE, SKILLS, f":(exclude,top)evals/dsp-languages/results"]).stdout
    return [f"repository: {first('git', '-C', HERE, 'rev-parse', 'HEAD')}{' with uncommitted changes' if changed else ''}",
            f"system: {platform.platform()}; allocations seen: {kinds}",
            f"C++: {first(CXX[0], '--version')}; {' '.join(CXX[1:])}; sanitizers: {' '.join(SANITIZE)}",
            *([f"node, which runs vultc: {first('node', '--version')}"] if b.vultc and shutil.which("node") else [])]


def control(run, ref, expected):
    """A deliberate defect passes only if a check named for it fails."""
    got = {r[2] for r in evaluate("defect", run, ref) if r[5] == "FAIL"}
    return "pass" if got & set(expected) else "FAIL"


def ownership(d, quick):
    """What a run must leave alone below --work, whatever it is called there, and what it must refuse."""
    root, away = d / "root", d / "away"
    for f in (root / "native" / "keep.txt", root / f"{RUN}stale" / "native", root / "notes.txt", away / "keep.txt", away / "native"):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("theirs")
    (root / ".dsp-languages").touch()                         # what marked a folder as this suite's until 2026-12
    (root / f"{RUN}link").symlink_to(away)
    (root / "gain").symlink_to(away)
    (d / "link").symlink_to(away)
    look = lambda: {str(p.relative_to(d)): os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else "" for t in (root, away) for p in t.rglob("*")}
    before, me = look(), [sys.executable, __file__, *quick]
    if main([*quick, str(root)]) or look() != before:
        yield "a run changed files, links or an older run's folder beside its own"
    both = [subprocess.Popen([*me, str(root), "--keep"], stdout=subprocess.PIPE, text=True) for _ in range(2)]
    said = [p.communicate()[0] for p in both]
    own = {p for p in root.glob(f"{RUN}*") if str(p.relative_to(d)) not in before}
    if [p.returncode for p in both] != [0, 0] or len(own) != 2 or any(sum(str(p.resolve()) in t for t in said) != 1 or not (p / "native").is_file() for p in own):
        yield "two runs at the same time did not each work in a folder of their own"
    after = look()
    if {k: v for k, v in after.items() if k in before} != before:
        yield "two runs at the same time changed somebody else's files"
    (root / f"{RUN}fifth").mkdir()
    after = look()
    for what, where in (("a link was taken as the place to work in", d / "link"), (f"a run began beside {LEFT} folders of earlier ones", root)):
        with contextlib.suppress(SystemExit):
            main([*quick, str(where)])
            yield what
    if look() != after:
        yield "a run that was refused changed something"


def self_test():
    """What the comparison must refuse, and what the suite must report when a defect goes through."""
    global CONTROLS
    nan, inf, wrong = math.nan, math.inf, []
    ok = [[0.0, 1.0], [2.0, 3.0]]
    for what, a, b in [
        ("a channel missing", ok[:1], ok), ("a channel too many", ok, ok[:1]), ("no channels", [], ok), ("no channels on either side", [], []),
        ("samples missing", [[0.0], [2.0]], ok), ("samples too many", ok, [[0.0], [2.0]]), ("no samples", [[], []], ok),
        ("no samples on either side", [[], []], [[], []]), ("NaN, then finite", [[nan, 1.0], ok[1]], ok), ("NaN last", [ok[0], [2.0, nan]], ok),
        ("NaN in the reference", ok, [[nan, 1.0], ok[1]]), ("NaN in both", [[nan]], [[nan]]), ("infinity", [[inf, 1.0], ok[1]], ok),
        ("minus infinity", [[-inf, 1.0], ok[1]], ok), ("infinity in the reference", ok, [[0.0, inf], ok[1]]), ("infinity in both", [[inf]], [[inf]])]:
        with contextlib.suppress(Invalid):
            wrong.append(f"{what}: worst() returned {worst(a, b)}")
    if worst(ok, [[0.0, 1.5], [2.0, 2.0]]) != 1.0:
        wrong.append("worst() is not the largest difference")
    keep, quick = CONTROLS, ["--lang", "native", "--only", "gain", "--work"]
    with tempfile.TemporaryDirectory(prefix="dsp-languages-") as d, contextlib.redirect_stderr(io.StringIO()):
        made, tool = pathlib.Path(d) / "made", pathlib.Path(d) / "tool"
        for what, script in (("nothing", "exit 0"), ("an empty file", f": > {made}"), ("a file, and exit status 3", f"echo x > {made}; exit 3")):
            made.write_text("stale")
            with contextlib.suppress(RuntimeError):
                generate(["sh", "-c", script], made)
                wrong.append(f"a compiler that wrote {what} went through")
            if made.exists():
                wrong.append(f"a compiler that wrote {what}: a file is left")
        generate(["sh", "-c", f"echo x > {made}"], made)
        tool.write_text("#!/bin/sh\necho v1\n")
        tool.chmod(0o755)
        right = {"tool": hashlib.sha256(tool.read_bytes()).hexdigest()}
        for what, at, pin, ok in (("the pinned tool", tool, {"says": "v1", "files": right}, True), ("another version", tool, {"says": "v2", "files": right}, False),
                                  ("the same version, another file", tool, {"says": "v1", "files": {"tool": "0" * 64}}, False),
                                  ("a source that is missing", tool.parent, {"files": {"gone": "0" * 64}}, False)):
            if (identify(at, pin) == "") != ok:
                wrong.append(f"identify: {what}: {identify(at, pin) or 'accepted'}")
        with listener() as (port, came):                      # a stand-in for Faust, which no CI job has
            visit = [sys.executable, "-c", f"import os, socket, sys; print('began', *(sys.platform == 'linux' and os.listdir('/run') or [])); socket.create_connection(('127.0.0.1', {port}), 5)"]
            alone, p = sh(visit) and came(), sh([*OFFLINE, *visit])
            if alone != 1 or came() or p.returncode == 0 or p.stdout not in ("", "began\n"):
                wrong.append(f"offline.sh does not keep a program off the network: {p.stdout}{p.stderr}")
            boundary = "holds" if p.stdout else f"cannot be used here, so Faust would compile nothing: {' '.join(p.stderr.split())[:200]}"
        native = Builder(pathlib.Path(d)).native()
        for name in ("one_nan", "one_infinity"):              # the reference is held to the same rules
            if control(Runner(native, "gain"), Runner(native, "gain", [f"+defect:{name}"]), ["reference"]) != "pass":
                wrong.append(f"{name} in the reference went through")
        for controls, status in ((keep, 0), ({"changes_nothing": ("gain", ["reference"])}, 1), ({"one_nan": ("gain", ["block"])}, 1)):
            CONTROLS = controls
            with contextlib.redirect_stdout(io.StringIO()) as said:
                got = main([*quick, f"{d}/suite{status}"])
            CONTROLS = keep
            if got != status or f" rows, {status} failed, 0 " not in said.getvalue():
                wrong.append(f"{list(controls)}: the suite ended with {got}, not {status}")
        left = [len(list(pathlib.Path(d).glob(f"suite{n}/*"))) for n in (0, 1)]
        if left != [0, 2]:
            wrong.append(f"folders left by a run that passed and by two that failed: {left}")
        with contextlib.redirect_stdout(io.StringIO()):
            wrong += ownership(pathlib.Path(d), quick)
    print("\n".join(wrong) or f"self-test: every bad output refused, every escaped defect reported; the network boundary {boundary}")
    return 1 if wrong else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--work")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    langs = a.lang.split(",") if a.lang else LANGS
    kernels = a.only.split(",") if a.only else [k for k in KERNELS if k != "fixed_voice"]
    unknown = {*langs} - {*LANGS, "native"} | {*kernels} - {*KERNELS}
    if unknown:
        ap.error("unknown: " + ", ".join(sorted(unknown)))
    root = pathlib.Path(a.work) if a.work else pathlib.Path(tempfile.gettempdir()).resolve()
    if root.is_symlink():
        ap.error(f"{root} is a link: name the folder itself")
    root.mkdir(parents=True, exist_ok=True)
    left = sorted(map(str, root.glob(f"{RUN}*")))
    if len(left) >= LEFT:
        ap.error(f"{len(left)} folders of earlier runs, or of runs going on. Look at them, and delete those nobody needs:\n" + "\n".join(left))
    work = pathlib.Path(tempfile.mkdtemp(prefix=RUN, dir=root)).resolve()      # made here and now, for this user only: nobody else's
    made = work.lstat()
    b = Builder(work)
    native = b.native()
    kinds = Runner(native, "gain").allocations(RATES[0], 64, "noise")[1]
    rows, failed = [], 0
    for k in kernels:
        rows += evaluate("native", Runner(native, k), Runner(native, k))
    for name, (k, expected) in CONTROLS.items():
        if k in kernels:
            if name == "c_allocation" and kinds == "C++ ones only":
                rows.append(("defect", k, name, "-", kinds, "NOT EVALUATED"))
                continue
            rows.append(("defect", k, name, "-", " or ".join(expected), control(Runner(native, k, [f"+defect:{name}"]), Runner(native, k), expected)))
    for lang in (x for x in langs if x != "native"):          # the reference always runs
        rows += b.pinned(lang)
        for k in ONLY.get(lang, kernels):
            try:
                binary = b.build(lang, k)
            except RuntimeError as e:
                print(e, file=sys.stderr)
                rows.append((lang, k, "builds", "-", "-", "FAIL"))
                continue
            if not binary:
                rows.append((lang, k, b.missing[lang], "-", "-", "NOT EVALUATED"))
                continue
            rows += evaluate(lang, Runner(binary, k), None if k == "fixed_voice" else Runner(native, k))
            rows.append((lang, k, "sanitizers", "-", "clean", sanitized(b, lang, k)))
    for lang, k, old, new, check, what in EDITS:
        if k in kernels and lang in langs:
            b.edit = (old, new)
            binary = b.build(lang, k)
            b.edit = None
            if binary:
                rows.append((f"{lang} defect", k, what, "-", check, control(Runner(binary, k), Runner(native, k), [check])))
            else:
                rows.append((f"{lang} defect", k, b.missing[lang], "-", "-", "NOT EVALUATED"))
    if not a.only:
        for lang, skill in (("vult", "vult-dsp"), ("faust", "faust-dsp")):
            if not a.lang or lang in a.lang.split(","):
                rows += integration(b, lang, skill) + snippets(b, lang, skill)
    rows = condense(rows)
    head = setting(b, kinds)
    print("\n".join(head))
    table(rows)
    if a.bench:
        bench(b, kernels, a.lang, a.out)
    failed += sum(r[5] == "FAIL" for r in rows)
    skipped = sum(r[5] == "NOT EVALUATED" for r in rows)
    print(f"\n{len(rows) - skipped} rows, {failed} failed, {skipped} not evaluated.")
    if a.out:
        pathlib.Path(a.out).write_text("".join(f"# {x}\n" for x in head) + "implementation\tkernel\tcheck\tworst\tlimit\tverdict\n" + "".join("\t".join(r) + "\n" for r in rows))
    if failed or a.keep or not os.path.samestat(made, work.lstat()):
        print("Work folder:", work)
    else:
        shutil.rmtree(work)
    return 1 if failed else 2 if a.lang and any(r[5] == "NOT EVALUATED" and r[0] in langs for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
