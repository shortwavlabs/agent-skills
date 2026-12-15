#!/usr/bin/env python3
"""Compile and check every C++ block of the dsp skill, from where it stands in the skill.

  snippets.py              every block: alone, then with its check in checks/, then under sanitizers; writes snippet-results.tsv
  snippets.py --check      the same, and exit 1 if a verdict differs from the committed snippet-results.tsv
  snippets.py --only NAME  blocks whose name contains NAME; writes nothing
  snippets.py --strict     qualifies the skill as it is now, against nothing recorded: exit 1 if any block has no check,
                           a check that does not build or run, a sanitizer report, a value outside its limit, or no
                           value with a limit at all. This is the mode continuous integration runs.
  snippets.py --rev REV    the blocks as they were at a git revision, against snippet-results-baseline.tsv: the skill
                           before it was corrected (--rev baseline is the audited revision). With --check as above
  snippets.py --self-test  the extraction and the comparison, on input they must get right

No block is copied into this folder: each is extracted into a temporary folder for the run, which is removed afterwards.
A block is named file.heading.n: the reference it is in, the heading above it, and its number under that heading.
Three things are kept apart: a block that does not compile alone (most of those are fragments), a check that does not
compile against its block (and whether the error is in the block or in the check), and a value outside its limit in
checks/criteria.toml. Standard library and a C++17 compiler (CXX, default c++). Exit status: 0 the run completed (findings
are in the table, not in the status), 1 --check found a difference, 2 the run could not be made.

A corrected block keeps its check and its limits. Where a correction changed what a block is called with, the check
that fits the old block is in checks/baseline/ (with its limits, if they are named differently, in
checks/baseline/criteria.toml) and is the one --rev uses.
"""
import argparse
import concurrent.futures
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent.parent / "skills" / "dsp"
CHECKS = HERE / "checks"
RESULTS = HERE / "snippet-results.tsv"
BASELINE_RESULTS = HERE / "snippet-results-baseline.tsv"
BASELINE = "cd65819169fcccf70edd83dd347a9e07beb64923"
CXX = [os.environ.get("CXX", "c++"), "-std=c++17"]
SANITIZE = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
PRELUDE = "#include <algorithm>\n#include <atomic>\n#include <chrono>\n#include <cmath>\n#include <cstdint>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n#include <vector>\n#ifndef M_PI\n#define M_PI 3.14159265358979323846\n#endif\n"
COLUMNS = ["block", "file", "line", "alone", "alone_x86_64", "check", "sanitizers", "key", "value", "least", "most", "verdict", "kind"]


def blocks(text, stem):
    """(name, line, code) for each ```cpp block."""
    head, seen, lines, i = "top", {}, text.splitlines(), 0
    while i < len(lines):
        if lines[i].startswith("#"):
            head = re.sub(r"[^a-z0-9]+", "-", lines[i].lstrip("# ").lower()).strip("-")
        if lines[i].strip() == "```cpp":
            j = i + 1
            while lines[j].strip() != "```":
                j += 1
            seen[head] = seen.get(head, 0) + 1
            yield f"{stem}.{head}.{seen[head]}", i + 1, "\n".join(lines[i + 1:j]) + "\n"
            i = j
        i += 1


def all_blocks(rev=None):
    if rev:
        root = HERE.parent.parent
        files = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "--name-only", rev, "skills/dsp"], capture_output=True, text=True, check=True).stdout.split()
        for f in sorted(x for x in files if x.endswith(".md") and (x.endswith("SKILL.md") or "/references/" in x)):
            body = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{f}"], capture_output=True, text=True, check=True).stdout
            for name, line, code in blocks(body, pathlib.PurePosixPath(f).stem.lower()):
                yield name, f[len("skills/dsp/"):], line, code
        return
    for f in [SKILL / "SKILL.md"] + sorted((SKILL / "references").glob("*.md")):
        for name, line, code in blocks(f.read_text(), f.stem.lower()):
            yield name, str(f.relative_to(SKILL)), line, code


def verdict(value, limit):
    if limit is None:
        return "informative"
    return "pass" if value == value and limit[0] <= value <= limit[1] else "fail"      # a NaN fails


def first_error(stderr):
    for line in stderr.splitlines():
        if " error: " in line:
            return line
    return stderr.strip().splitlines()[-1] if stderr.strip() else "no message"


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def one(block, criteria, work, old=False):
    name, file, line, code = block
    d = work / name
    d.mkdir()
    (d / "alone.cpp").write_text(PRELUDE + code)
    (d / "snippet.inc").write_text(code)
    base = {"block": name, "file": file, "line": line, "alone_x86_64": "", "sanitizers": "", "key": "", "value": "", "least": "", "most": "", "verdict": "", "kind": ""}
    r = run(CXX + ["-fsyntax-only", str(d / "alone.cpp")])
    base["alone"] = "compiles" if r.returncode == 0 else "does not compile: " + first_error(r.stderr).split(" error: ")[-1]
    if r.returncode and platform.system() == "Darwin" and platform.machine() == "arm64":
        x = run(CXX + ["-arch", "x86_64", "-fsyntax-only", str(d / "alone.cpp")])
        base["alone_x86_64"] = "compiles" if x.returncode == 0 else "does not compile"
    check = CHECKS / (name + ".cpp")
    if old and (CHECKS / "baseline" / (name + ".cpp")).exists():
        check = CHECKS / "baseline" / (name + ".cpp")
    if old and name in (CHECKS / "baseline" / "no-check.txt").read_text().split():
        return [dict(base, check="none")]      # the block was rewritten with other names: today's check does not fit it
    if not check.exists():
        return [dict(base, check="none")]
    crit = criteria.get(name, {})
    flags = ["-I", str(CHECKS), "-I", str(d)] + crit.get("flags", [])
    r = run(CXX + ["-O2", str(check), "-o", str(d / "check")] + flags)
    if r.returncode:
        e = first_error(r.stderr)
        where = "in the block" if "snippet.inc" in e.split(" error: ")[0] else "in the check"
        return [dict(base, check=f"does not compile, {where}: " + e.split(" error: ")[-1], verdict="fail", kind="compilation failure" if where == "in the block" else "")]
    out = run([str(d / "check")], timeout=300)
    if out.returncode:
        return [dict(base, check=f"ended with status {out.returncode}", verdict="fail", kind="implementation defect")]
    s = run(CXX + SANITIZE + [str(check), "-o", str(d / "check-san")] + flags)
    if s.returncode:
        san = "not built"
    else:
        sr = run([str(d / "check-san")], timeout=600)
        san = "clean" if sr.returncode == 0 else "report: " + next((l.strip() for l in sr.stderr.splitlines() if "runtime error" in l or "ERROR" in l), "status %d" % sr.returncode)
        san = re.sub(r"\S*snippet\.inc", "block", san)[:200]
    rows = []
    for l in out.stdout.splitlines():
        key, value = l.split()
        limit = crit.get(key)
        v = verdict(float(value), limit)
        rows.append(dict(base, check="ran", sanitizers=san, key=key, value=value, least=limit[0] if limit else "", most=limit[1] if limit else "",
                         verdict=v, kind=limit[2] if limit and v == "fail" else ""))
    missing = [k for k in crit if k != "flags" and k not in {r["key"] for r in rows}]
    if missing:
        raise SystemExit(f"{name}: criteria.toml names values the check does not print: {missing}")
    return rows


def table(only=None, rev=None):
    criteria = tomllib.loads((CHECKS / "criteria.toml").read_text())
    if rev:
        criteria.update(tomllib.loads((CHECKS / "baseline" / "criteria.toml").read_text()) if (CHECKS / "baseline" / "criteria.toml").exists() else {})
    found = [b for b in all_blocks(rev) if not only or only in b[0]]
    names = {b[0] for b in all_blocks()} | {b[0] for b in all_blocks(BASELINE)}
    stray = [p.stem for p in CHECKS.glob("*.cpp") if p.stem not in names] + [k for k in criteria if k not in names]
    if stray:
        raise SystemExit(f"checks or criteria for blocks the skill does not have: {sorted(set(stray))}")
    work = pathlib.Path(tempfile.mkdtemp(prefix="dsp-snippets-"))
    try:
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as pool:
            return [row for rows in pool.map(lambda b: one(b, criteria, work, bool(rev)), found) for row in rows]
    finally:
        shutil.rmtree(work)


def problems(rows):
    """What --strict refuses, a line each. Compared with nothing recorded, so it means the same on any machine."""
    out = []
    for name in dict.fromkeys(r["block"] for r in rows):
        mine = [r for r in rows if r["block"] == name]
        if mine[0]["check"] == "none":
            out.append(f"{name}: no check")
        elif mine[0]["check"] != "ran":
            out.append(f"{name}: {mine[0]['check']}")
        else:
            if mine[0]["sanitizers"] != "clean":
                out.append(f"{name}: sanitizers: {mine[0]['sanitizers']}")
            out += [f"{name}: {r['key']} = {r['value']}, outside {r['least']} to {r['most']}" for r in mine if r["verdict"] == "fail"]
            if not any(r["verdict"] == "pass" for r in mine):
                out.append(f"{name}: no value with a limit")
    return out


def text(rows):
    return "\t".join(COLUMNS) + "\n" + "".join("\t".join(str(r[c]) for c in COLUMNS) + "\n" for r in rows)


def self_test():
    def expect(what, got, want):                    # not assert: python -O removes those
        if got != want:
            raise SystemExit(f"self-test: {what}: got {got!r}, wanted {want!r}")
    doc = "# A\n## First thing\n```cpp\nint a;\n```\ntext\n```cpp\nint b;\n```\n### Other: one!\n```python\nx\n```\n```cpp\nint c;\n```\n"
    expect("blocks", list(blocks(doc, "ref")), [("ref.first-thing.1", 3, "int a;\n"), ("ref.first-thing.2", 7, "int b;\n"), ("ref.other-one.1", 14, "int c;\n")])
    expect("inside", verdict(1.0, [1, 1, "x"]), "pass")
    expect("outside", verdict(1.1, [1, 1, "x"]), "fail")
    expect("not a number", verdict(float("nan"), [0, 9, "x"]), "fail")
    expect("no limit", verdict(5.0, None), "informative")
    expect("first error", first_error("a.cpp:1:1: warning: w\na.cpp:2:1: error: boom\n"), "a.cpp:2:1: error: boom")
    row = lambda block, **kw: dict({"block": block, "check": "ran", "sanitizers": "clean", "key": "k", "value": "1", "least": 0, "most": 2, "verdict": "pass"}, **kw)
    expect("strict accepts", problems([row("a")]), [])
    expect("strict: no check", problems([row("a", check="none")]), ["a: no check"])
    expect("strict: does not compile", problems([row("a", check="does not compile, in the block: x", verdict="fail")]), ["a: does not compile, in the block: x"])
    expect("strict: sanitizer", problems([row("a", sanitizers="report: overflow")]), ["a: sanitizers: report: overflow"])
    expect("strict: sanitizer not built", problems([row("a", sanitizers="not built")]), ["a: sanitizers: not built"])
    expect("strict: outside", problems([row("a", verdict="fail", value="3")]), ["a: k = 3, outside 0 to 2", "a: no value with a limit"])
    expect("strict: informative only", problems([row("a", verdict="informative")]), ["a: no value with a limit"])
    print("self-test: passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--rev")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not shutil.which(CXX[0]):
        print(f"no C++ compiler ({CXX[0]}): NOT EVALUATED", file=sys.stderr)
        return 2
    rev = BASELINE if a.rev == "baseline" else a.rev
    results = BASELINE_RESULTS if rev else RESULTS
    rows = table(a.only, rev)
    n = len({r["block"] for r in rows})
    fails = sorted({r["block"] for r in rows if r["verdict"] == "fail"})
    print(f"{n} blocks; {sum(1 for r in rows if r['key'] == '' and r['alone'] == 'compiles') + len({r['block'] for r in rows if r['key'] and r['alone'] == 'compiles'})} compile alone; "
          f"{len({r['block'] for r in rows if r['check'] != 'none'})} have a check; {len(fails)} with a value outside its limit or a check that could not run")
    if a.strict:
        bad = problems(rows)
        for b in bad:
            print("NOT ACCEPTED  " + b)
        print(f"strict: {n} blocks, {len(bad)} not accepted")
        return 1 if bad or rev else 0           # the skill as audited is not what --strict is for
    if a.only:
        sys.stdout.write(text(rows))
        return 0
    if a.check:
        def status(t):
            # Values and messages differ between machines and are left out. Whether the sanitizers were clean is kept.
            keep = lambda i, c: ("clean" if c in ("clean", "sanitizers") else "not clean" if c else "") if COLUMNS[i] == "sanitizers" else c
            return [[keep(i, c) for i, c in enumerate(l.split("\t")) if COLUMNS[i] not in ("value", "alone", "alone_x86_64", "check", "line")] for l in t.splitlines()]
        same = status(results.read_text()) == status(text(rows))
        print(f"verdicts are those of {results.name}" if same else f"verdicts DIFFER from {results.name}")
        return 0 if same else 1
    results.write_text(text(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
