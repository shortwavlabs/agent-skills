#!/usr/bin/env python3
"""Sample the physical footprint of a set of processes over time (macOS), as a time-stamped series.

  process_footprint.py sample --match REGEX [--interval 1] [--seconds N] [--out SERIES.json] [-- COMMAND ...]
  process_footprint.py sample --pid PID [--pid PID ...] --seconds N [--out SERIES.json]
  process_footprint.py --self-test

For a WebView editor the memory that matters is charged to helper processes and to the GPU, and resident size (RSS)
misses most of it. This tool reads what the system charges each process (`footprint`, the same figure as Activity
Monitor's Memory column), with the graphics line apart, once per interval.

  --match REGEX   processes whose command matches, e.g. 'com\\.apple\\.WebKit\\.(WebContent|GPU|Networking)'.
                  With a COMMAND, only processes that appear after it starts are sampled, so helpers of other
                  applications already running are left out; --all-matching samples every match instead.
                  This tool and the shells that started it are never matches.
                  A matching name and a start after the COMMAND do not prove that the COMMAND owns a process:
                  another application can start a helper of the same name in the same seconds, and WebKit's
                  helpers are not children of their host. Keep other WebView applications closed, read the
                  "processes" of each row, and confirm the count against what the host created.
  -- COMMAND      a test host to run for the duration (the series ends when it exits). Lines it prints that begin
                  with "MARK " become time-stamped marks in the series: "MARK editor open", "MARK textures freed".
                  The tool starts nothing else and stops nothing: it never signals a process.
  --seconds N     stop after N seconds (required without a COMMAND).

SERIES.json: {"measure": "phys_footprint", "selection", "interval_s", "rows": [{"t_s", "load_1m", "total_mb", "graphics_mb",
"processes": [{"pid", "name", "mb", "graphics_mb"}]}], "marks": [{"t_s", "label"}], "command_exit"}. A process
that could not be read in a row has "mb": null and that row's "total_mb" is null: unknown is never written as 0.
load_1m is the machine's one-minute load average at that row: a timing or a footprint taken on a busy machine is
read beside it.

What the series does not tell: which object holds the memory (free one class of object, mark, hold, and read the
step), and anything about another platform. On a system without `footprint` the tool exits 3 and measures nothing.
Exit status: 0 a series was written; 1 no process matched at any row; 2 usage; 3 unavailable on this system.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HEADER = re.compile(r"^(?P<name>.+?) \[(?P<pid>\d+)\]:.*?Footprint:\s*(?P<n>[\d.]+)\s*(?P<unit>B|KB|MB|GB)\b")
ROW = re.compile(r"^\s*(?P<n>[\d.]+)\s*(?P<unit>B|KB|MB|GB)\s")
UNITS = {"B": 1 / (1024 * 1024), "KB": 1 / 1024, "MB": 1.0, "GB": 1024.0}


def parse_footprint(text: str) -> list:
    """[{pid, name, mb, graphics_mb}] from the text `footprint PID...` prints. Pure: tested without the command.

    graphics_mb sums the dirty column of every category row whose name contains "(graphics)"; 0.0 when the process
    has none. A process the command could not read is simply absent: the caller records it as unknown."""
    found, current = [], None
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            current = dict(pid=int(m["pid"]), name=m["name"].strip(), mb=round(float(m["n"]) * UNITS[m["unit"]], 3), graphics_mb=0.0)
            found.append(current)
            continue
        if current is not None and "(graphics)" in line:
            m = ROW.match(line)
            if m:
                current["graphics_mb"] = round(current["graphics_mb"] + float(m["n"]) * UNITS[m["unit"]], 3)
    return found


def row(t_s: float, pids: list, names: dict, parsed: list, load_1m) -> dict:
    """One row of the series. Any wanted pid the reading lacks makes the totals unknown (null), never smaller."""
    by_pid = {p["pid"]: p for p in parsed}
    processes = [by_pid.get(pid) or dict(pid=pid, name=names.get(pid, "?"), mb=None, graphics_mb=None) for pid in pids]
    whole = bool(processes) and all(p["mb"] is not None for p in processes)
    return dict(t_s=round(t_s, 2), load_1m=load_1m, total_mb=round(sum(p["mb"] for p in processes), 3) if whole else None,
                graphics_mb=round(sum(p["graphics_mb"] for p in processes), 3) if whole else None, processes=processes)


def matching(pattern, listing: str = None, me: int = None) -> dict:
    """{pid: name} of the processes whose command matches, leaving out this tool and its ancestors: the shell or
    wrapper that started it carries the pattern in its own command line."""
    if listing is None:
        listing = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True, check=True).stdout
    table = {}
    for line in listing.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), parts[2])
    own, pid = set(), os.getpid() if me is None else me
    while pid in table and pid not in own:
        own.add(pid)
        pid = table[pid][0]
    own.add(os.getpid() if me is None else me)
    return {pid: command.split(" ")[0].rsplit("/", 1)[-1] for pid, (_, command) in table.items() if pid not in own and pattern.search(command)}


def sample(args) -> int:
    if shutil.which("footprint") is None:
        print("unavailable: this system has no `footprint` command (macOS only). Nothing was measured; do not substitute RSS for it.", file=sys.stderr)
        return 3
    pattern = re.compile(args.match) if args.match else None
    before = set() if (args.all_matching or not args.command or not pattern) else set(matching(pattern))
    marks, child, start = [], None, time.monotonic()
    if args.command:
        child = subprocess.Popen(args.command, stdout=subprocess.PIPE, text=True)

        def read():
            for line in child.stdout:
                if line.startswith("MARK "):
                    marks.append(dict(t_s=round(time.monotonic() - start, 2), label=line[5:].strip()))
                else:
                    sys.stdout.write(line)
        threading.Thread(target=read, daemon=True).start()
    rows = []
    while True:
        t = time.monotonic() - start
        names = {pid: "pid" for pid in args.pid}
        if pattern:
            names.update({pid: name for pid, name in matching(pattern).items() if pid not in before})
        pids = sorted(names)
        text = subprocess.run(["footprint", *map(str, pids)], capture_output=True, text=True).stdout if pids else ""
        rows.append(row(t, pids, names, parse_footprint(text), round(os.getloadavg()[0], 2)))
        if child is not None and child.poll() is not None:
            break
        if args.seconds is not None and t >= args.seconds:
            break
        time.sleep(max(0.0, args.interval - (time.monotonic() - start - t)))
    series = dict(tool="process_footprint.py", measure="phys_footprint", selection="by command pattern and start time, or by pid as given: not proof that the test host owns these processes",
                  interval_s=args.interval, rows=rows, marks=marks,
                  command_exit=child.returncode if child is not None else None)
    text = json.dumps(series, indent=1) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    read = [r for r in rows if r["total_mb"] is not None]
    print(f"{len(rows)} rows, {len(read)} with every process read, {len(marks)} marks" +
          (f"; last total {read[-1]['total_mb']:.0f} MB" if read else ""), file=sys.stderr)
    return 0 if any(r["processes"] for r in rows) else 1


# ---- self-test --------------------------------------------------------------------------------------------------

SAMPLE = """======================================================================
com.apple.WebKit.WebContent [4242]: 64-bit    Footprint: 1.25 GB (16384 bytes per page)
======================================================================

  Dirty      Clean  Reclaimable    Regions    Category
    ---        ---          ---        ---    ---
 1.1 GB        0 B          0 B        212    Owned physical footprint (unmapped) (graphics)
  96 MB        0 B        12 MB         41    MALLOC_LARGE
 912 KB        0 B          0 B          5    MALLOC_SMALL
    ---        ---          ---        ---    ---
 1.25 GB     153 MB       506 MB        651    TOTAL

Auxiliary data:
    phys_footprint: 1.25 GB
    phys_footprint_peak: 1.9 GB
======================================================================
zsh [22150]: 64-bit    Footprint: 2272 KB (16384 bytes per page)
======================================================================

  Dirty      Clean  Reclaimable    Regions    Category
    ---        ---          ---        ---    ---
 912 KB        0 B          0 B          5    MALLOC_SMALL
"""


def self_test() -> int:
    import contextlib
    import io
    failures = []

    def check(name, got, want):
        if got != want:
            failures.append(f"{name}: {got!r}, expected {want!r}")

    parsed = parse_footprint(SAMPLE)
    check("two processes", [(p["pid"], p["name"]) for p in parsed], [(4242, "com.apple.WebKit.WebContent"), (22150, "zsh")])
    check("gigabytes", parsed[0]["mb"], 1280.0)
    check("the graphics line", parsed[0]["graphics_mb"], 1126.4)
    check("kilobytes", parsed[1]["mb"], round(2272 / 1024, 3))
    check("no graphics line is zero graphics, for a process that was read", parsed[1]["graphics_mb"], 0.0)
    check("an error message is no process", parse_footprint("footprint: Unable to find pid for process matching '999999'\n"), [])
    check("empty output", parse_footprint(""), [])

    whole = row(1.0, [4242, 22150], {}, parsed, 1.5)
    check("a row's total", (whole["total_mb"], whole["graphics_mb"], whole["load_1m"]), (round(1280.0 + 2272 / 1024, 3), 1126.4, 1.5))
    part = row(2.0, [4242, 7], {7: "gone"}, parsed, 1.5)
    check("a process that could not be read makes the total unknown", (part["total_mb"], part["graphics_mb"], part["processes"][1]["mb"]), (None, None, None))
    check("no process is unknown, not zero", row(3.0, [], {}, [], 1.5)["total_mb"], None)

    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        codes = []
        for argv in (["sample"], ["sample", "--match", "x"], ["sample", "--pid", "1", "--match", "("], ["nothing"]):
            try:
                codes.append(main(argv))
            except SystemExit as e:
                codes.append(e.code)
    check("usage errors", codes, [2, 2, 2, 2])

    if shutil.which("footprint") is not None:      # the real command, on this process only: it starts and stops nothing
        text = subprocess.run(["footprint", str(os.getpid())], capture_output=True, text=True).stdout
        real = parse_footprint(text)
        if [p["pid"] for p in real] != [os.getpid()] or not real[0]["mb"] or real[0]["mb"] <= 0:
            failures.append(f"the real footprint of this process was not parsed: {real!r} from {text[:200]!r}")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["sample", "--pid", str(os.getpid()), "--seconds", "0", "--interval", "0.1"])
        series = json.loads(out.getvalue())
        if code != 0 or len(series["rows"]) != 1 or not series["rows"][0]["total_mb"] or series["measure"] != "phys_footprint":
            failures.append(f"a one-row series of this process: exit {code}, {out.getvalue()[:200]!r}")
        child = [sys.executable, "-c", "import time; print('MARK ready', flush=True); print('other line', flush=True); time.sleep(0.8)  # footprint-self-test-child"]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["sample", "--match", "footprint-self-test-child", "--interval", "0.2", "--", *child])
        text = out.getvalue()
        series = json.loads(text[text.index("{"):])
        read = [r for r in series["rows"] if r["total_mb"]]
        if code != 0 or series["command_exit"] != 0 or [m["label"] for m in series["marks"]] != ["ready"] or not read or len(read[0]["processes"]) != 1:
            failures.append(f"a series of a child process with a mark: exit {code}, marks {series['marks']}, {len(read)} rows read of {len(series['rows'])}")
        if "other line" not in text or "MARK ready" in text[:text.index("{")]:
            failures.append("the child's other output is passed on, its marks are not")
        listing = "  1     0 /sbin/launchd\n 50     1 /bin/zsh -c tool --match Helper\n 60    50 python3 tool --match Helper\n 70     1 /Apps/Helper --type=gpu\n"
        if matching(re.compile("Helper"), listing, me=60) != {70: "Helper"}:
            failures.append(f"the tool and the shell that started it are not matches: {matching(re.compile('Helper'), listing, me=60)}")
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            none = main(["sample", "--match", "no-process-has-this-name-7f3a", "--seconds", "0"])
        check("no matching process", none, 1)
        note = "with the real command"
    else:
        with contextlib.redirect_stderr(err):
            check("unavailable without the command", main(["sample", "--pid", "1", "--seconds", "0"]), 3)
        if "Nothing was measured" not in err.getvalue():
            failures.append("the unavailable message")
        note = "parser only: no `footprint` command here"
    for line in failures:
        print("FAIL", line)
    print(f"process_footprint.py self-test ({note}): " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--self-test" in argv:
        return self_test()
    ap = argparse.ArgumentParser(prog="process_footprint.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true", help="run the built-in cases and exit")
    sub = ap.add_subparsers(dest="action")
    sp = sub.add_parser("sample", allow_abbrev=False, help="write a footprint series")
    sp.add_argument("--match", help="regular expression on the process command")
    sp.add_argument("--pid", type=int, action="append", default=[], help="a process id to sample (repeatable)")
    sp.add_argument("--all-matching", action="store_true", help="with a COMMAND, also sample matches that were already running")
    sp.add_argument("--interval", type=float, default=1.0, help="seconds between rows (default 1)")
    sp.add_argument("--seconds", type=float, help="stop after this long")
    sp.add_argument("--out", help="write the series here instead of standard output")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="after --, a test host to run for the duration")
    args = ap.parse_args(argv)
    if args.action != "sample":
        ap.print_usage(sys.stderr)
        return 2
    args.command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        if not args.match and not args.pid:
            raise ValueError("give --match REGEX or --pid PID")
        if not args.command and args.seconds is None:
            raise ValueError("without a COMMAND, --seconds says when to stop")
        if args.interval <= 0 or (args.seconds is not None and args.seconds < 0):
            raise ValueError("--interval must be positive and --seconds not negative")
        if args.match:
            re.compile(args.match)
    except (ValueError, re.error) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        return sample(args)
    except OSError as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
