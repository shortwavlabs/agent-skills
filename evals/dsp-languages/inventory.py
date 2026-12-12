#!/usr/bin/env python3
"""Regenerate the two upstream indexes after a change of pin.

  inventory.py vult FOLDER...   every .vult file outside the compilers' tests, and which compiler takes it
  inventory.py faust            every documented function of the installed Faust libraries: usage, licence, and what
                                upstream's own test of it does when it runs

Environment: VULTC, VULT1, FAUST, CXX, as for run.py. Writes TSV to standard output. Compiling is not understanding.
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import pathlib
import re
import subprocess
import sys
import tempfile

from run import OFFLINE

CXX = os.environ.get("CXX", "c++")
FAUST = os.environ.get("FAUST", "faust")
TOPIC = [("filter", r"ladder|svf|biquad|filter|rescomb|dcblock|lpf|hpf"), ("oscillator", r"osc|saw|blit|blep|sine|tri|phase|phd|wave"),
         ("envelope", r"adsr|/ad\.|ahr|swept|env"), ("lfo", r"lfo"), ("delay", r"delay|chorus|flang"),
         ("waveshaping", r"clip|fold|satur|tanh|crush"), ("noise", r"noise|rand"), ("midi and gates", r"midi|gate|monocv|polycv|seq"),
         ("voice", r"kick|voice|synth|demo|selfplay"), ("tables", r"table|premap"), ("utility", r"util|template|volume")]

# Renders a second of every output at 48 kHz and prints inputs, outputs, bytes of state, finite, peak, licences.
HARNESS = r"""
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>
struct Soundfile;
struct UI { void openTabBox(const char*){} void openHorizontalBox(const char*){} void openVerticalBox(const char*){} void closeBox(){}
  template <class T> void addButton(const char*, T*){} template <class T> void addCheckButton(const char*, T*){}
  template <class T> void addVerticalSlider(const char*, T*, double, double, double, double){}
  template <class T> void addHorizontalSlider(const char*, T*, double, double, double, double){}
  template <class T> void addNumEntry(const char*, T*, double, double, double, double){}
  template <class T> void addHorizontalBargraph(const char*, T*, double, double){} template <class T> void addVerticalBargraph(const char*, T*, double, double){}
  template <class T> void declare(T, const char*, const char*){} void addSoundfile(const char*, const char*, Soundfile**){} };
struct Meta { std::set<std::string> found; void declare(const char* k, const char* v) { if ((strstr(k, "license") || strstr(k, "licence")) && strchr(k, '/')) found.insert(v); } };
struct dsp { virtual ~dsp() {} };
#define FAUSTFLOAT float
<<includeIntrinsic>>
<<includeclass>>
int main() {
  auto d = std::make_unique<mydsp>(); Meta m; d->metadata(&m); d->init(48000);
  const int ni = d->getNumInputs(), no = d->getNumOutputs();
  std::vector<std::vector<float>> a(ni, std::vector<float>(64)), b(no, std::vector<float>(64)); std::vector<float*> x, y;
  for (auto& v : a) x.push_back(v.data());
  for (auto& v : b) y.push_back(v.data());
  bool ok = true; float peak = 0;
  for (int n = 0; n < 48000; n += 64) { d->compute(64, x.data(), y.data()); for (auto& v : b) for (float s : v) { ok = ok && std::isfinite(s); peak = std::max(peak, std::fabs(s)); } }
  printf("%d\t%d\t%zu\t%s\t%.3g\t", ni, no, sizeof(mydsp), ok && no ? "yes" : "no", peak);
  for (auto& s : m.found) printf("%s; ", s.c_str());
}
"""


def run(*cmd, **kw) -> tuple[int, str]:
    try:
        p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=120, **kw)
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    return p.returncode, p.stdout + p.stderr


def vult(folders: list[str]) -> None:
    print("source\tfile\ttopic\tlines\tfunctions\tnames\tvultc 0.4.15\tv1\tnotes")
    seen = set()
    for folder in map(pathlib.Path, folders):
        incs = [a for d in sorted({p.parent for p in folder.rglob("*.vult") if "test" not in p.parts}) for a in ("-i", d)]
        for f in sorted(p for p in folder.rglob("*.vult") if "test" not in p.relative_to(folder).parts):
            text, rel = f.read_text(errors="replace"), f.relative_to(folder).as_posix()
            if (rel, text) in seen:                                     # the same file in the next version of the source
                continue
            seen.add((rel, text))
            code = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
            took = []
            for cmd in ((os.environ.get("VULTC", "vultc"), "-ccode"), (os.environ.get("VULT1", "vult"), "-code", "cpp")):
                with tempfile.TemporaryDirectory() as d:
                    rc, log = run(*cmd, f, *incs, "-o", f"{d}/out")
                    out = pathlib.Path(d, "out.cpp")
                    took.append("yes" if rc == 0 and out.is_file() and out.stat().st_size and "Error" not in log else "no")
            flat = code.replace(" ", "")
            big = [int(n) for n in re.findall(r"array\(\w+,(\d+)", flat)]
            notes = [n for n, hit in (("table", "@[table" in flat), ("wave", "@[wave" in flat), ("init", "@[init]" in flat), ("samplerate()", "samplerate()" in flat),
                                      ("fixed rate", re.search(r"\b(44100|48000|44\.1|96000)\b", code)), ("random", re.search(r"\bi?random\s*\(", code)),
                                      ("external", "external" in code), (f"array {max(big, default=0)}", big)) if hit]
            names = list(dict.fromkeys(re.findall(r"\b(?:fun|and)\s+([A-Za-z_]\w*)\s*\(", code)))
            topic = next((n for n, r in TOPIC if re.search(r, "/" + f.name.lower())), "other")
            print("\t".join([folder.name, rel, topic, str(len(text.splitlines())), str(len(names)), " ".join(names)[:70], *took, ", ".join(notes) or "-"]))


def functions(libs: pathlib.Path):
    """(library, prefix, name, usage, licence, test program) of every function with a documentation block."""
    for prefix, lib in re.findall(r'^(\w+) = library\("([\w.]+)"\);', (libs / "stdfaust.lib").read_text(), re.M):
        text = (libs / lib).read_text(errors="replace")
        whole = re.search(r'^declare licen[sc]e "([^"]+)"', text, re.M)
        heads = list(re.finditer(r"^//-+\s*((?:`[^`]+`[, ]*)+)-*.*$", text, re.M))
        for h, after in zip(heads, [*heads[1:], None]):
            block = text[h.end() + 1:after.start() if after else len(text)]
            doc = "\n".join(l[2:].lstrip(" ") if l.startswith("//") else "\0" for l in block.splitlines()).split("\0")[0]
            part = {m[1].lower(): m[2] for m in re.finditer(r"^#### (\w+)[^\n]*\n(.*?)(?=^#### |\Z)", doc, re.M | re.S)}
            fence = lambda s: (re.search(r"```\w*\n(.*?)```", s, re.S) or [0, ""])[1].strip()
            for name in re.findall(r"`(?:\(\w+\.\))?([A-Za-z_]\w*)[^`]*`", h[1]):
                own = re.search(rf'^declare {name} licen[sc]e "([^"]+)"', text, re.M)
                usage = next((l for l in fence(part.get("usage", "")).splitlines() if name in l), "") or fence(part.get("usage", "")).split("\n")[0]
                notes = {"EXCEPTION TO THE LGPL": "LGPL-2.1-or-later with exception (header)", "released under the\n(MIT-style) [STK-4.3]": "STK-4.3 (header)",
                         "unlicense.org": "Unlicense (header)"}                      # the last header above the function speaks for it
                at, header = max((text.rfind(k, 0, h.start()), v) for k, v in {**notes, "\0": "not declared"}.items())
                header = header if at >= 0 else "not declared"
                yield lib, prefix, name, " ".join(usage.split()), (own or whole or [0, header])[1], fence(part.get("test", ""))


def faust_one(f: tuple) -> str:
    lib, prefix, name, usage, licence, test = f
    tests = re.findall(r"^(\w+_test)\s*=", test, re.M)
    cells, pulls = ["-"] * 5, ""
    if tests:
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "h.cpp").write_text(HARNESS)
            (p / "t.dsp").write_text(test + "\nprocess = " + ", ".join(f'vgroup("{t}", {t})' for t in tests) + ";\n")
            rc, log = run(*OFFLINE, FAUST, "-a", p / "h.cpp", p / "t.dsp", "-o", p / "t.cpp", cwd=d)
            if rc == 0:
                rc, log = run(CXX, "-std=c++17", "-O1", "-w", p / "t.cpp", "-o", p / "t", cwd=d)
                if rc == 0:
                    rc, log = run(p / "t", cwd=d)
                    if rc == 0:
                        *cells, pulls = log.split("\t")
                if rc:
                    cells[3] = "C++" if rc == 1 else f"exit {rc}"
            else:
                cells[3] = "does not compile"
            if rc:
                print(prefix, name, log.strip()[-300:].replace("\n", " "), file=sys.stderr)
    copyleft = sorted({x for x in pulls.split("; ") if re.search(r"\bA?GPL", x.replace("LGPL", ""))} - {licence})
    return "\t".join([lib, f"{prefix}.{name}", usage, licence, "; ".join(copyleft) or "-", str(len(tests)), *cells[1:]])


def faust() -> None:
    libs = pathlib.Path(run(*OFFLINE, FAUST, "-dspdir")[1].strip())
    print("library\tfunction\tusage\tlicence\tcopyleft in its test\ttests\toutputs\tbytes\tfinite\tpeak")
    with cf.ThreadPoolExecutor(os.cpu_count()) as pool:
        for line in pool.map(faust_one, functions(libs)):
            print(line)


if __name__ == "__main__":
    if sys.argv[1:2] == ["vult"] and sys.argv[2:]:
        vult(sys.argv[2:])
    elif sys.argv[1:] == ["faust"]:
        faust()
    else:
        sys.exit(__doc__)
