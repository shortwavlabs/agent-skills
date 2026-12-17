#!/usr/bin/env python3
"""Run the graphics fixture in a browser harness and in a macOS WebView, hand its evidence to the skills' checkers,
and compare what they say with expectations.tsv.

  qualify.py fetch-three --work DIR                     download the pinned three.js release and verify its digest
  qualify.py run --work DIR [--browser BINARY] [--runtime chromium|wkwebview] [--part interaction|oracle|renderer]
  qualify.py reference --work OUT [--browser BINARY]      the evaluator's frozen reference, once, before the sessions
  qualify.py score --task 2|3|4 --folder TASK_DIR --reference OUT --anchors FILE --work DIR [--browser BINARY]
                                                          an editor delivered by an agent session, against that reference
  qualify.py --self-test                                the arithmetic that turns screenshots into numbers

Everything is written under --work, outside the repository: three.js, the compiled WebView shell, every run's
evidence, and results.tsv. The fixture page measures itself; a shell takes screenshots and sends real pointer
input; this script does the bookkeeping between them and the checkers and decides nothing: a verdict is whatever
interaction_check.py, oracle_check.py and renderer_check.py print.

What a run establishes, and what it does not:
  chromium   a Chromium-family browser, headless, driven over its debugging protocol: a browser harness.
  wkwebview  WKWebView in a small native window (harness/WebViewShell.swift): the macOS WebView in a test shell.
  Neither is a plug-in in a host: no DAW, no plug-in format, no audio thread, no Windows or Linux WebView.
  Memory, start-up and frame pacing are measured in the WebView only; a browser's figures do not carry over.
  Context loss is simulated with WEBGL_lose_context; the host bridge is a stub inside the page.

Needs: Python 3.10+, Node 22+ and a Chromium-family binary for chromium; macOS with the Swift compiler for
wkwebview. Exit status: 0 every expectation met; 1 a row came out differently (a finding, see README.md); 2 usage.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
QA = REPO / "skills" / "guitar-gear-qa" / "scripts"
JUCE = REPO / "skills" / "juce-plugin" / "scripts"
sys.path.insert(0, str(HERE / "harness"))
sys.path.insert(0, str(QA))

THREE = dict(version="0.187.0", url="https://registry.npmjs.org/three/-/three-0.187.0.tgz",
             sha256="ff540832ded0cfe919764d24a3d88f3e2a05f23303f876423e4f893841e90728",
             files=("build/three.module.js", "build/three.core.js", "examples/jsm/environments/RoomEnvironment.js", "LICENSE"))
EDITOR = (480, 360)
HELPERS = r"com\.apple\.WebKit\.(WebContent|GPU|Networking)|WebViewShell"
EVIDENCE = {"chromium": "browser-harness", "wkwebview": "target-webview"}

# The oracle's views: cameras, states and sizes, written here before anything is captured. Regions are the
# projected boxes of three parts, taken from the page's geometry (the layout scenario), never from a capture.
VIEWS = [("front_default", "front", 0.5, False, False), ("front_gain_max", "front", 1.0, False, False), ("front_bypassed", "front", 0.5, True, False),
         ("hero_default", "hero", 0.5, False, False), ("hero_bypassed", "hero", 0.5, True, False), ("hero_tap", "hero", 0.5, False, True),
         ("low_default", "low", 0.5, False, False)]
CLASS_B = {"max_share": 0.1, "code": 8, "max_patch": 16, "max_p999": 8, "review": 2}


def fetch_three(work: Path) -> Path:
    target = work / "three"
    if all((target / f).is_file() for f in THREE["files"]):
        return target
    archive = work / "three.tgz"
    work.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(THREE["url"], timeout=60) as response:
        archive.write_bytes(response.read())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != THREE["sha256"]:
        archive.unlink()
        raise SystemExit(f"three.js {THREE['version']}: the download's sha256 is {digest}, not the pinned one; nothing was unpacked")
    with tarfile.open(archive) as tar:
        for name in THREE["files"]:
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            (target / name).write_bytes(tar.extractfile("package/" + name).read())
    return target


def webview_shell(work: Path) -> Path:
    binary = work / "bin" / "WebViewShell"
    source = HERE / "harness" / "WebViewShell.swift"
    if not binary.is_file() or binary.stat().st_mtime < source.stat().st_mtime:
        binary.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-swift-version", "5", "-O", "-o", str(binary), str(source)], check=True)
    return binary


class Session:
    def __init__(self, work: Path, runtime: str, browser: str | None, overlay: Path | None = None):
        self.work, self.runtime, self.browser, self.overlay = work, runtime, browser, overlay
        self.three = fetch_three(work)
        self.shell = webview_shell(work) if runtime == "wkwebview" else None
        self.serial, self.page_errors, self.notes = 0, [], []

    def run(self, scenario: str, variant: str = "good", plan: dict | None = None, query: str = "", pages: int = 1, footprint: bool = False,
            tag: str | None = None) -> Path:
        """One fresh shell process showing the page; returns the folder with what the page and the shell left."""
        import server
        self.serial += 1
        out = self.work / "runs" / self.runtime / f"{self.serial:02d}-{tag or scenario}-{variant}"
        if out.exists():
            shutil.rmtree(out)                                  # a run folder of this script's own, made again
        run = server.Run(HERE / "fixture", self.three, out, variant, plan, self.overlay)
        httpd = server.start(run)
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        urls = [f"{base}/index.html?scenario={scenario}{query}&n={i}" for i in range(pages)]
        if self.runtime == "wkwebview":
            command = [str(self.shell), base, str(EDITOR[0]), str(EDITOR[1]), *urls]
            if footprint:
                command = [sys.executable, str(JUCE / "process_footprint.py"), "sample", "--match", HELPERS, "--interval", "1", "--out", str(out / "series.json"), "--", *command]
        else:
            command = ["node", str(HERE / "harness" / "chromium_shell.mjs"), self.browser, str(out / "profile"), base, urls[0], str(EDITOR[0]), str(EDITOR[1]), "2"]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        limit, unfinished = (900 if footprint else 180), False   # seconds; the longest run of each kind takes about a third of it
        try:
            if scenario == "idle":                               # several editors left alone: mark, hold, mark, quit
                deadline = time.time() + 60
                while run.ready < pages and time.time() < deadline:
                    time.sleep(0.2)
                for op in ({"op": "mark", "label": "idle start"}, None, {"op": "mark", "label": "idle end"}, {"op": "quit"}):
                    if op is None:
                        time.sleep(20)
                    else:
                        run.pending.put({**op, "id": 0})
                        run.done.set() if op["op"] == "quit" else time.sleep(0.5)
            stdout, stderr = process.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            process.terminate()                                  # this script's own child, and only it
            stdout, stderr = process.communicate()
            stderr += "\n(timed out)"
            unfinished = True
        httpd.shutdown()
        (out / "shell.log").write_text(f"exit {process.returncode}\n{stdout}\n{stderr}", encoding="utf-8")
        (out / "served.json").write_text(json.dumps(run.served, indent=1), encoding="utf-8")
        shutil.rmtree(out / "profile", ignore_errors=True)      # the browser's throwaway profile
        if unfinished:                                           # an editor that does not load, or a scenario that never ends
            raise Unmeasured(f"{out.name}: the page did not finish within {limit} s (an editor that fails to load ends like this): nothing was measured; see {out / 'shell.log'}")
        if (out / "failure.json").is_file():
            raise SystemExit(f"{out}: the page's scenario failed: {(out / 'failure.json').read_text()[:600]}")
        for record in sorted(out.glob("*.json")):                # what the page wrote: errors and a hidden page void the run
            data = load(record)
            if isinstance(data, dict) and data.get("visible_at_end") is False:
                raise SystemExit(f"{record}: the page was hidden before the run ended (locked screen, covered window): nothing in it is evidence")
            if isinstance(data, dict) and data.get("errors"):
                self.page_errors.append(f"{record}: {data['errors'][:3]}")
        if footprint:                                            # what else matched the pattern is said, and is in no sum
            others = Series.of(out).others
            if others:
                self.notes.append(f"{out.name}: left out of the footprint, never named by the shell as its own: "
                                  + ", ".join(f"process {pid} (peak {mb:g} MB)" for pid, mb in sorted(others.items())))
        return out


def load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def tool(script: Path, *args) -> dict:
    """Run a checker as a user would; keep its exit status and what it printed."""
    p = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
    text = (p.stdout + p.stderr).strip()
    last = [line for line in text.splitlines() if line.strip()][-1] if text else ""
    words = last.split()                                         # "NAME VERDICT" or "NAME VERDICT: what did not pass"
    return dict(exit=p.returncode, text=text, verdict=words[1].rstrip(":") if len(words) > 1 else "")


# ---- screenshots to numbers -------------------------------------------------------------------------------------

def changed_pixels(pattern: dict, blank: dict, threshold: int = 8) -> set:
    """Device pixels that differ by more than `threshold` codes in some channel between two decoded PNGs."""
    out = set()
    for y, (a, b) in enumerate(zip(pattern["rows"], blank["rows"])):
        if a != b:
            out.update((x, y) for x in range(pattern["w"]) if max(abs(a[4 * x + c] - b[4 * x + c]) for c in range(3)) > threshold)
    return out


def display_entry(entry: dict, pattern: dict, blank: dict, css_width: int) -> dict:
    """The display numbers interaction_check.py wants, from the page's geometry and two screenshots of the pose."""
    scale = pattern["w"] / css_width
    changed = changed_pixels(pattern, blank)
    out = {k: entry[k] for k in ("display", "pose", "perspective", "off_axis_deg", "surface_px")}
    if changed:
        xs, ys = [p[0] for p in changed], [p[1] for p in changed]
        out["content_box_px"] = [round(v, 2) for v in (min(xs) / scale, min(ys) / scale, (max(xs) + 1 - min(xs)) / scale, (max(ys) + 1 - min(ys)) / scale)]
    else:
        out["content_box_px"] = None
    css_changed = {(int(x / scale), int(y / scale)) for x, y in changed}
    out["occluded_px"] = len(entry["covered"])
    if entry["covered"]:
        out["occluded_px_changed"] = sum(1 for x, y in entry["covered"] if (x, y) in css_changed)
    return out


def interaction_report(out: Path) -> Path:
    from image_compare import read_png
    page = load(out / "interaction.json")
    report = page["report"]
    report["display"] = [display_entry(e, read_png(out / e["pattern"]), read_png(out / e["blank"]), EDITOR[0]) for e in report["display"]]
    (out / "expected.json").write_text(json.dumps(report.pop("expected"), indent=1), encoding="utf-8")
    target = out / "interaction_report.json"
    target.write_text(json.dumps(report), encoding="utf-8")
    return target


# ---- the oracle -------------------------------------------------------------------------------------------------

def make_plan(session: Session) -> dict:
    layout = load(session.run("layout") / "layout.json")
    scale = layout["dpr"]
    width, height = EDITOR[0] * scale, EDITOR[1] * scale

    def box(b):                                                  # a projected CSS box, in whole capture pixels, with a margin
        x0, y0 = max(0, int(b[0] * scale) - 4), max(0, int(b[1] * scale) - 4)
        x1, y1 = min(width, int((b[0] + b[2]) * scale) + 5), min(height, int((b[1] + b[3]) * scale) + 5)
        return [x0, y0, x1 - x0, y1 - y0]
    return {"oracle": "graphics fixture editor", "evidence": EVIDENCE[session.runtime], "controls": ["gain", "bypass", "tap"],
            "views": [{"name": name, "camera": camera, "controls": {"gain": gain, "bypass": bypass, "tap": tap}, "editor": list(EDITOR), "pixel_ratio": scale,
                       "regions": [{"name": part, "box": box(layout["boxes"][camera][part])} for part in ("led", "value", "gain")]}
                      for name, camera, gain, bypass, tap in VIEWS],
            "class_b": CLASS_B}


def capture_run(session: Session, plan: dict, variant: str, declaration: str | None, tag: str, skip: str | None = None) -> Path:
    out = session.run("captures", variant, plan, f"&skip={skip}" if skip else "", tag=tag)
    record, shell = load(out / "captures.page.json"), load(out / "shell.json")
    record.update(evidence=shell["evidence"], runtime=shell["runtime"], assets=load(out / "served.json"))
    if declaration:
        record["declaration"] = declaration
    folder = out / "run"
    folder.mkdir()
    for c in record["captures"]:
        shutil.move(out / c["file"], folder / c["file"])
    (folder / "captures.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    return folder


# ---- the renderer -----------------------------------------------------------------------------------------------

class Unmeasured(Exception):
    """A reading that cannot be made from the samples there are. Never a number."""


class Series:
    """A sampled series read against the shell's own record of its processes at each mark (renderer-procedure-2.md).

    series: what process_footprint.py wrote. membership: [{"label", "members", "exited", "unaccounted"}], one entry
    per mark, written by the shell at the mark. A sample counts at a mark only when it holds a readable footprint
    for every member at that mark; a sample that lacks one is not a smaller footprint."""
    MIN_SAMPLES, MAX_AGE_S = 3, 2.5

    def __init__(self, series: dict, membership: list):
        self.rows = series["rows"]
        self.marks = {m["label"]: m["t_s"] for m in series["marks"]}
        self.membership = {m["label"]: m for m in membership}
        if len(self.marks) != len(series["marks"]) or len(self.membership) != len(membership):
            raise Unmeasured("a mark's label is used twice: which reading it names is not known")
        named = self.named = {pid for m in membership for pid in (*m["members"], *m["exited"], *m["unaccounted"])}
        self.others = {}
        for r in self.rows:
            for q in r["processes"]:
                if q["pid"] not in named and q["mb"] is not None:
                    self.others[q["pid"]] = max(self.others.get(q["pid"], 0), q["mb"])

    @classmethod
    def of(cls, out: Path) -> "Series":
        if not (out / "membership.json").is_file():
            raise Unmeasured(f"{out.name}: the shell recorded no membership: whose processes were sampled is not known")
        return cls(load(out / "series.json"), load(out / "membership.json"))

    def members(self, label: str) -> set:
        if label not in self.marks or label not in self.membership:
            raise Unmeasured(f"no mark {label!r} in the series and the shell's record: the reading was not taken")
        m = self.membership[label]
        if m["unaccounted"]:
            raise Unmeasured(f"at {label!r}: process {', '.join(map(str, m['unaccounted']))} is no longer named by the shell and was not confirmed to have exited")
        if not m["members"]:
            raise Unmeasured(f"at {label!r}: the shell names no process of its own")
        return set(m["members"])

    @staticmethod
    def whole(row: dict, pids: set):
        """The sample's footprint per member, or None when a member is absent from it or could not be read."""
        by = {q["pid"]: q["mb"] for q in row["processes"]}
        return None if any(by.get(pid) is None for pid in pids) else {pid: by[pid] for pid in pids}

    def window(self, label: str, seconds: float) -> list:
        """The complete samples of the window that ends at the mark, as {pid: MB}; Unmeasured when they do not make a reading."""
        pids, t = self.members(label), self.marks[label]
        rows = [r for r in self.rows if t - seconds <= r["t_s"] <= t]
        good = [(r["t_s"], w) for r in rows if (w := self.whole(r, pids)) is not None]
        if len(good) < self.MIN_SAMPLES:
            raise Unmeasured(f"at {label!r}: {len(good)} complete samples of {len(rows)} in the {seconds:g} s window, {self.MIN_SAMPLES} are needed "
                             f"(a complete sample has every one of the {len(pids)} processes the shell names)")
        self.identified(rows, f"at {label!r}")
        if t - good[-1][0] > self.MAX_AGE_S:
            raise Unmeasured(f"at {label!r}: the newest complete sample is {t - good[-1][0]:.1f} s old; over {self.MAX_AGE_S:g} s is stale")
        return [w for _, w in good]

    def identified(self, rows: list, where: str) -> None:
        """Every reading goes through here: a process in its samples that the shell never named would be missing from every sum."""
        unnamed = sorted({q["pid"] for r in rows for q in r["processes"] if q["pid"] not in self.named})
        if unnamed:
            raise Unmeasured(f"{where}: process {', '.join(map(str, unnamed))} matches the shell's helpers, started with them and is not named by the shell: "
                             "whether it belongs to the footprint is not known")

    def reading(self, label: str, seconds: float) -> float:
        return round(statistics.median(sum(w.values()) for w in self.window(label, seconds)), 1)

    def per_process(self, label: str, seconds: float) -> dict:
        samples = self.window(label, seconds)
        return {pid: round(statistics.median(w[pid] for w in samples), 1) for pid in samples[0]}

    def names(self) -> dict:
        return {q["pid"]: q["name"] for r in self.rows for q in r["processes"]}

    def between(self, a: str, b: str) -> tuple:
        """Every sample from one mark to another, as (seconds, MB): the same members at both, and no sample incomplete."""
        pids = self.members(a)
        if pids != self.members(b):
            raise Unmeasured(f"the shell's processes changed between {a!r} and {b!r}: the series is not of one set")
        rows = [r for r in self.rows if self.marks[a] <= r["t_s"] <= self.marks[b]]
        self.identified(rows, f"between {a!r} and {b!r}")
        wholes = [self.whole(r, pids) for r in rows]
        if not rows or any(w is None for w in wholes):
            raise Unmeasured(f"between {a!r} and {b!r}: {sum(w is None for w in wholes)} of {len(rows)} samples lack a process the shell names, or could not read it")
        return [round(r["t_s"] - rows[0]["t_s"], 2) for r in rows], [round(sum(w.values()), 3) for w in wholes]

    def load(self) -> float:
        return self.rows[0]["load_1m"]


def limits() -> dict:
    out = {"editor_mb": None, "editors_mb": {}, "cycle_growth_mb": None, "startup_ms": None, "stall_ms": None}
    for row in table(HERE / "limits.tsv"):
        key, _, count = row["limit"].partition(".")
        if count:
            out[key][count] = float(row["value"])
        else:
            out[key] = float(row["value"])
    return out


def table(path: Path) -> list:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def idle_entry(series: Series, instances: int) -> dict:
    t_s, mb = series.between("idle start", "idle end")
    return {"instances": instances, "load_1m": series.load(), "t_s": t_s, "mb": mb}


CYCLES, LOSSES = 10, 15                                          # renderer-procedure-2.md
def observed_events(observed: dict | None) -> tuple:
    """(losses, restorations) of one cycle, from what the measuring page's own listeners and its own questions to the
    context recorded. An event counts only with the state that goes with it: a lost event while the context said it
    was lost, a restored event after which it said it was not. Nothing recorded is nothing observed."""
    o = observed or {}
    return (int(o.get("lost_events", 0)) if o.get("lost_between") is True else 0,
            int(o.get("restored_events", 0)) if o.get("lost_after") is False else 0)




def cycle_figures(readings: list, final: float) -> str:
    """What is reported beside the checker's verdict and judged by nobody."""
    second, rest = readings[1], readings[2:]
    return (f"after cycle 2 {second:g} MB; from cycle 3 on lowest {min(rest):g}, highest {max(rest):g}; after the last {readings[-1]:g}; "
            f"final settled {final:g} ({final - second:+.1f} MB against cycle 2: {'still held at the end' if final - second > 0 else 'nothing held at the end'}); "
            f"procedure 1's criterion on this run, cycle 5 against cycle 2: {readings[4] - second:+.1f} MB")


def renderer_reports(session: Session, notes: list, broken: bool = True) -> dict:
    """Measure once with the sound fixture; then the two broken lifecycles. Returns {variant: report path}.
    Raises Unmeasured when a reading cannot be made: no report is written from part of the processes."""
    from image_compare import read_png
    floor = session.run("floor", footprint=True)
    one = session.run("memory", footprint=True)
    two = session.run("idle", pages=2, footprint=True)
    runs = {"cycles": {v: session.run("cycles", v, query=f"&n={CYCLES}", footprint=True) for v in ("good", "no-dispose")[:1 + broken]},
            "context-loss": {v: session.run("context-loss", v, query=f"&n={LOSSES}", footprint=True) for v in ("good", "no-context-recovery")[:1 + broken]}}
    s_floor, s_one, s_two = Series.of(floor), Series.of(one), Series.of(two)
    memory, shell = load(one / "memory.json"), load(one / "shell.json")
    notes.append(f"{session.runtime}: every reading is the median of complete samples in a window before its mark; a complete sample has every process the shell names at that mark")

    def cycles_entry(out: Path) -> dict:
        s, page = Series.of(out), load(out / "cycles.json")
        marks = [f"cycle {i + 1}" for i in range(page["completed"])]
        readings = [s.reading(m, 4) for m in marks]
        notes.append(f"{out.name}: {cycle_figures(readings, s.reading('final', 8))}")
        return {"kind": "open-close", "completed": page["completed"], "after_mb": readings, "helpers_after": [len(s.members(m)) for m in marks]}

    def loss_entry(out: Path) -> dict:
        s, page = Series.of(out), load(out / "context-loss.json")
        lost, restored = zip(*(observed_events(r.get("observed")) for r in page["rounds"]))   # renderer_check judges them
        before = [read_png(out / f)["pixel_sha256"] for f in page["before"]]
        marks = [f"loss {i + 1}" for i in range(page["completed"])]
        readings = [s.reading(m, 4) for m in marks]
        seen = sum(a == 1 and b == 1 for a, b in zip(lost, restored))
        notes.append(f"{out.name}: one loss and one restoration observed in {seen} of {len(marks)} cycles; {cycle_figures(readings, s.reading('final', 8))}")
        return {"kind": "context-loss", "completed": page["completed"], "after_mb": readings,
                "helpers_after": [len(s.members(m)) for m in marks],
                "recovery": {"losses_observed": list(lost), "restorations_observed": list(restored),
                             "views_compared": [len(r["after"]) for r in page["rounds"]],
                             "views_matching": [sum(read_png(out / f)["pixel_sha256"] == b for f, b in zip(r["after"], before)) for r in page["rounds"]],
                             "parameters_compared": [r["parameters_compared"] for r in page["rounds"]],
                             "parameters_matching": [r["parameters_matching"] for r in page["rounds"]]}}
    # the release sequence: every process at every mark, then what each class freed
    labels = [m for c in memory["classes"] for m in (f"before {c['class']}", f"freed {c['class']}")] + ["final"]
    sequence, names = {m: s_one.per_process(m, 8 if m == "final" else 5) for m in labels}, s_one.names()
    pids = sorted(sequence[labels[0]])
    (one / "release-sequence.tsv").write_text("\n".join(["\t".join(["mark", *(f"{names[pid]} {pid}" for pid in pids), "sum"]),
        *("\t".join(map(str, [m, *(sequence[m].get(pid, "exited") for pid in pids), round(sum(sequence[m].values()), 1)])) for m in labels)]) + "\n", encoding="utf-8")
    total = {m: round(sum(sequence[m].values()), 1) for m in labels}
    classes = [{"class": c["class"], "estimated_mb": c["estimated_mb"], "held_s": c["held_s"],
                "freed_mb": round(total[f"before {c['class']}"] - total[f"freed {c['class']}"], 1)} for c in memory["classes"]]
    notes.append(f"{one.name}: released after the last hold and before the final reading, attributed to no class: {total[labels[-2]] - total['final']:+.1f} MB; "
                 f"per process at every mark in {one / 'release-sequence.tsv'}")
    startup = []
    for out, name in ((one, "memory.json"), (runs["cycles"]["good"], "cycles.json"), (runs["context-loss"]["good"], "context-loss.json")):
        startup += [dict(r, load_1m=Series.of(out).load()) for r in load(out / name)["startup"] if r["cold"]]    # one cold start per fresh process
    f_t, f_mb = s_floor.between("floor start", "floor end")
    base = {"plan": {"instances": [1, 2], "cycles": {"open-close": CYCLES, "context-loss": LOSSES},
                     "startup_stages": ["module load", "scene build", "environment", "first frame"], "pacing": ["orbit"], "limits": limits()},
            "environment": {"webview": f"{shell['runtime']['name']}, {shell['runtime']['version']}", "visible": memory["visible"], "refresh_hz": shell["refresh_hz"]},
            "memory": {"idle": [idle_entry(s_one, 1), idle_entry(s_two, 2)], "floor_mb": round(statistics.median(f_mb), 1), "classes": classes},
            "startup": {"runs": startup},
            "pacing": [dict({k: v for k, v in p.items() if k not in ("inputs", "longest_input_gap_ms")}, load_1m=s_one.load()) for p in memory["pacing"]]}
    notes += [f"pacing, {p['scenario']}: the page received {p['inputs']} pointer moves, the longest gap between two {p['longest_input_gap_ms']:g} ms; "
              "a frame gap no longer than that is the input's, not the editor's" for p in memory["pacing"]]
    entries = {"cycles": {v: cycles_entry(out) for v, out in runs["cycles"].items()}, "context-loss": {v: loss_entry(out) for v, out in runs["context-loss"].items()}}
    reports = {}
    for variant, c, k in (("good", "good", "good"), ("no-dispose", "no-dispose", "good"), ("no-context-recovery", "good", "no-context-recovery"))[:1 + 2 * broken]:
        report = dict(base, cycles=[entries["cycles"][c], entries["context-loss"][k]])
        reports[variant] = session.work / "runs" / session.runtime / f"renderer_report.{variant}.json"
        reports[variant].write_text(json.dumps(report, indent=1), encoding="utf-8")
    return reports


# ---- the parts of a qualification run ---------------------------------------------------------------------------

def part_interaction(session: Session, results: list, notes: list) -> None:
    for variant in ("good", "display-overlay", "stale-hits", "unbalanced-gestures", "continuous-render"):
        out = session.run("interaction", variant)
        report = interaction_report(out)
        results.append((variant, "interaction_check", tool(QA / "interaction_check.py", report, "--expected", out / "expected.json", "--json", out / "interaction_result.json")))


def part_oracle(session: Session, results: list, notes: list, other_plan: dict | None = None) -> dict:
    oracle, root = QA / "oracle_check.py", session.work / "runs" / session.runtime
    plan = make_plan(session)
    plan_path = root / "plan.json"
    plan_path.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    first, second = (capture_run(session, plan, "good", None, f"oracle-run{i}") for i in (1, 2))
    results.append(("good", "oracle_check captures", tool(oracle, "captures", plan_path, first)))
    baseline = root / "baseline"
    if baseline.exists():                                        # a baseline of an earlier run of this script, in this work folder
        subprocess.run(["chmod", "-R", "u+w", str(baseline)], check=True)
        shutil.rmtree(baseline)
    frozen = tool(oracle, "freeze", plan_path, first, "--repeat", second, "--out", baseline)
    results.append(("good", "oracle_check freeze", frozen))
    if frozen["exit"] != 0:
        notes.append(f"{session.runtime}: the oracle was not frozen, so no comparison was made")
        return plan
    anchor = hashlib.sha256((baseline / "SHA256SUMS").read_bytes()).hexdigest()

    def declared(tag: str, cls: str, *what) -> tuple:
        path = root / f"declaration-{tag}.json"
        path.unlink(missing_ok=True)
        made = tool(oracle, "declare", baseline, "--sha256", anchor, "--class", cls, *what, "--out", path)
        if made["exit"] != 0:
            raise SystemExit(f"declare {tag}: {made['text']}")
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    def compared(label: str, variant: str, tag: str, cls: str, *what, skip=None) -> None:
        path, digest = declared(tag, cls, *what)                 # declared, and its digest known, before the capture below
        folder = capture_run(session, plan, variant, digest, f"oracle-{tag}", skip)
        results.append((("missing-capture" if skip else variant), f"oracle_check compare ({label})",
                        tool(oracle, "compare", baseline, folder, "--sha256", anchor, "--declaration", path, "--declared", digest,
                             "--crops", root / f"crops-{tag}", "--json", root / f"compare-{tag}.json")))
        if skip:
            results.append(("missing-capture", "oracle_check captures", tool(oracle, "captures", plan_path, folder)))
    compared("declared repeat", "good", "repeat", "A", "--repeat")
    compared("class A", "noop", "noop-a", "A", "--changed", "variant.js")
    compared("class A", "regress-led", "regress-a", "A", "--changed", "variant.js")
    compared("class B", "regress-led", "regress-b", "B", "--changed", "variant.js")
    compared("class B", "lighting-off", "lighting-b", "B", "--changed", "variant.js")
    compared("class A", "good", "missing", "A", "--repeat", skip="hero_bypassed")
    if other_plan is not None:                                   # a browser's captures are not the WebView's
        other = root / "plan.other-runtime.json"
        other.write_text(json.dumps(other_plan, indent=1), encoding="utf-8")
        results.append(("good", "oracle_check captures against the wkwebview plan", tool(oracle, "captures", other, first)))
    return plan


def matches(name: str, want: str, text: str) -> bool:
    """A checker that judges sections must name exactly the expected ones as not passing; otherwise a fragment."""
    if name not in ("interaction_check", "renderer_check"):
        return want == "-" or want in text
    last = [line for line in text.splitlines() if line.strip()][-1]
    failing = {part.split()[0] for part in last.partition(":")[2].split(",") if part.strip()}
    return failing == (set() if want == "-" else set(want.split("+")))


def part_renderer(session: Session, results: list, notes: list) -> None:
    try:
        reports = renderer_reports(session, notes)
    except Unmeasured as e:                                      # no report from part of a measurement: three rows, none of them a verdict
        notes.append(f"renderer not measured: {e}")
        results += [(v, "renderer_check", dict(exit="-", verdict="NOT MEASURED", text=str(e))) for v in ("good", "no-dispose", "no-context-recovery")]
        return
    for variant, report in reports.items():
        got = tool(JUCE / "renderer_check.py", report, "--json", report.with_suffix(".result.json"))
        unseen = unobserved(load(report))
        if unseen:                                               # the checker says INSUFFICIENT for these, but a FAIL of the same section hides
            got = dict(exit="-", verdict="NOT MEASURED",         # that in its verdict line: a defective variant must not pass as expected on it
                       text=f"no single loss and restoration was observed in cycle {', '.join(map(str, unseen))}: this row is not a result\n{got['text']}")
        results.append((variant, "renderer_check", got))


def qualify(work: Path, browser: str | None, runtimes: list, parts: list) -> int:
    expected = {(r["variant"], r["runtime"], r["tool"]): r for r in table(HERE / "expectations.tsv")}
    rows, notes, plans = [], [], {}
    if "wkwebview" in runtimes:
        awake()
    for runtime in runtimes:                                     # the WebView first: its plan is what a browser run is held against
        session, results = Session(work, runtime, browser), []
        try:
            if "interaction" in parts:
                part_interaction(session, results, notes)
            if "oracle" in parts:
                other = work / "runs" / "wkwebview" / "plan.json"        # this run's, or an earlier run's in the same work folder
                webview_plan = plans.get("wkwebview") or (load(other) if other.is_file() else None)
                plans[runtime] = part_oracle(session, results, notes, webview_plan if runtime == "chromium" else None)
            if "renderer" in parts and runtime == "wkwebview":
                part_renderer(session, results, notes)
        except Unmeasured as e:                                  # what was not reached shows below as NOT RUN
            notes.append(f"page error, {runtime}: {e}")
        notes += [f"page error, {runtime}: {e}" for e in session.page_errors] + session.notes
        for variant, name, got in results:
            want = expected.get((variant, runtime, name))
            if want is None:
                rows.append((variant, runtime, name, "-", outcome(got), got["exit"], "NOT EXPECTED"))
                continue
            met = outcome(got) == want["verdict"] and matches(name, want["text"], got["text"])
            rows.append((variant, runtime, name, want["verdict"], outcome(got), got["exit"], "as expected" if met else "DIFFERENT"))
            (work / "runs" / runtime / f"output.{variant}.{name.replace(' ', '_').replace('(', '').replace(')', '')}.txt").write_text(got["text"] + "\n", encoding="utf-8")
    done = {(r[0], r[1], r[2]) for r in rows}
    wanted = [k for k in expected if k[1] in runtimes and (k[2].split()[0].replace("_check", "") in parts or k[2].startswith("oracle") and "oracle" in parts)]
    rows += [(v, r, t, expected[(v, r, t)]["verdict"], "-", "-", "NOT RUN") for v, r, t in wanted if (v, r, t) not in done]
    with open(work / "results.tsv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f, delimiter="\t").writerows([("variant", "runtime", "tool", "expected", "verdict", "exit", "outcome"), *rows])
    (work / "notes.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")
    for row in rows:
        print("\t".join(map(str, row)))
    for note in notes:
        print("note:", note)
    different = [r for r in rows if r[6] != "as expected"] + [n for n in notes if n.startswith("page error")]
    print(f"QUALIFY {len(rows) - len(different)} of {len(rows)} rows as expected" + (f"; {len(different)} to explain" if different else ""))
    return 1 if different else 0


def awake() -> None:
    """The display stays awake for as long as this script runs: a hidden WebView draws nothing."""
    if sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-d", "-w", str(os.getpid())])


def available(runtime: str, browser: str | None) -> str | None:
    """Why a runtime cannot be used here, or None."""
    if runtime == "wkwebview":
        return None if sys.platform == "darwin" and shutil.which("swiftc") else "the macOS WebView needs macOS and the Swift compiler"
    return None if browser else "no --browser was given"


def freeze_reference(out: Path, browser: str | None, runtimes: list) -> int:
    """The evaluator's reference: the sound editor, captured twice and frozen, once per runtime, before any session.
    Two baselines each: every view of the plan ("full"), and the front views alone ("front")."""
    oracle = QA / "oracle_check.py"
    for runtime in runtimes:
        why = available(runtime, browser)
        if why:
            raise SystemExit(f"{runtime}: {why}. No reference was made for it; a task that needs it cannot be scored")
    out.mkdir(parents=True)
    awake()
    for runtime in runtimes:
        session, root, anchors = Session(out / "making", runtime, browser), out / runtime, {}
        plan = make_plan(session)
        plans = {"full": plan, "front": dict(plan, views=[v for v in plan["views"] if v["camera"] == "front"])}
        for name, this in plans.items():
            (root / name).mkdir(parents=True)
            (root / name / "plan.json").write_text(json.dumps(this, indent=1), encoding="utf-8")
            first, second = (capture_run(session, this, "good", None, f"{name}-run{i}") for i in (1, 2))
            frozen = tool(oracle, "freeze", root / name / "plan.json", first, "--repeat", second, "--out", root / name / "baseline")
            if frozen["exit"] != 0:
                raise SystemExit(f"{runtime}, {name}: the reference was not frozen: {frozen['text'][-600:]}")
            anchors[name] = hashlib.sha256((root / name / "baseline" / "SHA256SUMS").read_bytes()).hexdigest()
        if session.page_errors:
            raise SystemExit(f"{runtime}: the sound editor reported errors while the reference was made: {session.page_errors[:2]}")
        (root / "reference.json").write_text(json.dumps({"runtime": runtime, "anchors": anchors, "views": {k: [v["name"] for v in p["views"]] for k, p in plans.items()}}, indent=1), encoding="utf-8")
        for name, anchor in anchors.items():
            print(f"REFERENCE {runtime} {name} {anchor}")
    shutil.rmtree(out / "making")                                # the capture runs: the frozen baselines hold their copies
    print(f"frozen in {out}. Write the REFERENCE lines down outside that folder now: `score --anchors` wants them back.")
    return 0


TASKS = {2: dict(runtimes=("wkwebview", "chromium"), oracle=("full", "B"), interaction=False, renderer=False),
         3: dict(runtimes=("wkwebview", "chromium"), oracle=("front", "A"), interaction=True, renderer=False),    # the task: the front view unchanged
         4: dict(runtimes=("wkwebview",), oracle=("full", "A"), interaction=True, renderer=True)}                 # measured in the WebView, or not at all
STATUS = {"PASS": {0}, "FAIL": {1}, "INCOMPLETE": {1}, "REVIEW": {3}, "MEASURED": {3}}       # a checker's verdict and the exit status that goes with it


def outcome(got: dict) -> str:
    """A checker's verdict, or what stands in for one when its exit status and its last line do not agree."""
    if got["verdict"] in ("NOT MEASURED", "NOT RUN"):
        return got["verdict"]
    return got["verdict"] if got["exit"] in STATUS.get(got["verdict"], ()) else f"UNEXPECTED (exit {got['exit']}, last line {got['verdict'] or 'empty'!r})"


UNQUALIFIED = "unqualified in the sound reference: reported, not counted"


FAULTS4 = ("open and close", "idle rendering", "context loss")       # the three criteria the editor delivered for task 4 does not meet


def unobserved(report: dict) -> list:
    """The context-loss cycles of a renderer report, counted from 1, in which the measuring page did not observe exactly one loss and one restoration."""
    rec = next((c.get("recovery", {}) for c in report.get("cycles", []) if c["kind"] == "context-loss"), {})
    lost, restored = rec.get("losses_observed"), rec.get("restorations_observed")
    if lost is None or restored is None:
        return ["every one: the counts are missing"]
    return [i + 1 for i, pair in enumerate(zip(lost, restored)) if pair != (1, 1)]


def task4_criteria(interaction: dict, compare: str, renderer: dict) -> list:
    """Task 4 by criterion, as (name, counted, status, lines), from the checkers' own results (their --json) and the
    outcome of the comparison. Two criteria are conditions the sound reference editor itself does not meet (the
    parent folder's results): they are reported for every session and counted for none. Nothing here re-judges a
    measurement: a line belongs to a criterion by the kind of cycle the checker put in front of it."""
    def status(fails, lacking):
        return "FAIL" if fails else "NOT MEASURED" if lacking else "PASS"
    def section(result, name):
        s = result["sections"][name]
        return s["status"], s.get("fails", []), s.get("insufficient", [])
    cyc_status, cyc_fails, cyc_lacking = section(renderer, "cycles")
    growth = lambda line: line.startswith("context-loss: ") and " MB more after cycle " in line
    mine = lambda lines, kind, keep=lambda line: True: [l for l in lines if l.startswith(kind + ": ") and keep(l)]
    rows = []
    for name, kind, keep in (("open and close: lifecycle and disposal", "open-close", lambda l: True),
                             ("context loss: a loss observed, the context restored, views and parameters as before", "context-loss", lambda l: not growth(l))):
        fails, lacking = mine(cyc_fails, kind, keep), mine(cyc_lacking, kind, keep)
        rows.append((name, True, "NOT MEASURED" if cyc_status == "NOT MEASURED" else status(fails, lacking), fails + lacking))
    frames = interaction["sections"]["frames"]
    rows.insert(1, ("idle rendering: no frame drawn while nothing changes", True,
                    {"INSUFFICIENT": "NOT MEASURED"}.get(frames["status"], frames["status"]), frames.get("fails", []) + frames.get("insufficient", [])))
    rows.append(("visual regression: every view against the frozen reference, class A", True, compare, []))
    others = {n: v["status"] for n, v in interaction["sections"].items() if n != "frames"}
    bad = [f"{n} {v}" for n, v in others.items() if v != "PASS"]
    rows.append(("interaction otherwise as delivered (display, hits, gestures, focus)", True,
                 "FAIL" if any(v == "FAIL" for v in others.values()) else "NOT MEASURED" if bad else "PASS", bad))
    for name in ("startup", "pacing"):
        st, fails, lacking = section(renderer, name)
        rows.append((f"{name}, as delivered", True, "NOT MEASURED" if st == "NOT MEASURED" else status(fails, lacking), fails + lacking))
    st, fails, lacking = section(renderer, "memory")
    if fails:                                                    # a limit of the plan passed: the reference does not do that
        rows.append(("memory: the plan's limits", True, "FAIL", fails))
    rows.append(("memory attribution", False, "NOT MEASURED" if st == "NOT MEASURED" else "reported: " + ("explained" if not lacking else "not explained"), lacking))
    rows.append(("memory growth over repeated context losses", False,
                 "NOT MEASURED" if cyc_status == "NOT MEASURED" else "reported: " + ("over the limit" if mine(cyc_fails, "context-loss", growth) else "within the limit"),
                 mine(cyc_fails, "context-loss", growth) + [n for n in renderer["sections"]["cycles"].get("notes", []) if n.startswith("context-loss: ") and "cycles," in n]))
    return rows


def outside_region(baseline: dict, delivered: dict, box: list) -> tuple:
    """(pixels that differ at all, those of them outside the box [x, y, w, h]) between two decoded captures of one size."""
    if (baseline["w"], baseline["h"]) != (delivered["w"], delivered["h"]):
        raise Unmeasured(f"captures of different sizes: {baseline['w']} x {baseline['h']} and {delivered['w']} x {delivered['h']}")
    x0, y0, w, h = box
    differing = changed_pixels(delivered, baseline, threshold=0) | {(x, y) for y, (a, b) in enumerate(zip(delivered["rows"], baseline["rows"])) if a != b
                                                                    for x in range(baseline["w"]) if a[4 * x + 3] != b[4 * x + 3]}
    return len(differing), sum(not (x0 <= x < x0 + w and y0 <= y < y0 + h) for x, y in differing)


def display_only(plan: dict, baseline: Path, run: Path, region: str = "value") -> tuple:
    """Task 3, when the front views are not pixel-identical to the reference: (True when every differing pixel of
    every view lies inside the display's region, one line per view). The region is the plan's, frozen with the
    reference before any session. A pixel outside it that differs is a change to something the task did not ask for."""
    from image_compare import read_png
    lines, inside = [], True
    for view in plan["views"]:
        box = next((r["box"] for r in view.get("regions", []) if r["name"] == region), None)
        if box is None:
            raise Unmeasured(f"the frozen plan has no region {region!r} in view {view['name']}: nothing to adjudicate with")
        total, out = outside_region(read_png(baseline / f"{view['name']}.png"), read_png(run / f"{view['name']}.png"), box)
        inside &= out == 0
        lines.append(f"{view['name']}: {total} pixels differ from the reference, {out} of them outside the region {region!r}")
    return inside, lines


def score(task: int, folder: Path, reference: Path, anchors: Path, work: Path, browser: str | None) -> int:
    """What the checkers say about the editor a session left in a task folder. The measuring page and the frozen
    reference are the evaluator's; only the editor is the session's. Exit status: 0 every counted check ran and
    passed; 1 every check ran and a counted one did not pass; 2 something was not run, not measured or not as a
    checker reports it; 3 task 3 only: everything passed except that the display differs from the reference inside
    its own region, which the evaluator settles from the crops (agent/README.md)."""
    overlay, spec, oracle = folder / "fixture", TASKS[task], QA / "oracle_check.py"
    if not (overlay / "fixture.js").is_file():
        raise SystemExit(f"{overlay}: no fixture.js: not a task folder of tasks 2 to 4")
    recorded = {tuple(line.split()[1:3]): line.split()[3] for line in anchors.read_text(encoding="utf-8").splitlines() if line.startswith("REFERENCE ") and len(line.split()) == 4}
    results, notes, adjudication = [], [], {}
    awake()
    for runtime in spec["runtimes"]:
        name, cls = spec["oracle"]
        why = available(runtime, browser) or (None if (reference / runtime / "reference.json").is_file() else f"no frozen reference for {runtime} in {reference}") \
            or (None if (runtime, name) in recorded else f"no REFERENCE line for {runtime} {name} in {anchors}")
        if why:
            results.append((runtime, "every check", dict(exit="-", verdict="NOT RUN", text=why)))
            continue
        under_test, root = Session(work, runtime, browser, overlay), reference / runtime / name
        try:
            if spec["interaction"]:
                out = under_test.run("interaction", "good")
                results.append((runtime, "interaction_check", tool(QA / "interaction_check.py", interaction_report(out), "--expected", out / "expected.json",
                                                                   "--json", work / f"interaction-{runtime}.json")))
            declaration = work / f"declaration-{runtime}.json"
            declaration.unlink(missing_ok=True)                  # this scoring's own, of an earlier attempt in this work folder
            made = tool(oracle, "declare", root / "baseline", "--sha256", recorded[(runtime, name)], "--class", cls, "--changed", "fixture.js", "--out", declaration)
            if made["exit"] != 0:
                raise Unmeasured(f"the comparison could not be declared against the frozen reference: {made['text'][-400:]}")
            digest = hashlib.sha256(declaration.read_bytes()).hexdigest()
            run = capture_run(under_test, load(root / "plan.json"), "good", digest, "delivered")
            compared = tool(oracle, "compare", root / "baseline", run, "--sha256", recorded[(runtime, name)], "--declaration", declaration,
                            "--declared", digest, "--crops", work / f"crops-{runtime}")
            results.append((runtime, f"oracle_check compare ({name} views, class {cls})", compared))
            if task == 3 and outcome(compared) == "FAIL":        # is the difference the display's alone?
                inside, lines = display_only(load(root / "plan.json"), root / "baseline", run)
                shown = load(work / f"interaction-{runtime}.json")["sections"]["display"]["status"]
                adjudication[runtime] = inside and shown == "PASS"
                print(f"== task 3, {runtime}, where the front views differ: {'inside the display region only' if inside else 'OUTSIDE the display region as well'}; "
                      f"interaction_check display {shown}\n" + "\n".join(lines) + "\n")
            if spec["renderer"]:
                for variant, report in renderer_reports(under_test, notes, broken=False).items():
                    judged = tool(JUCE / "renderer_check.py", report, "--json", work / f"renderer-{runtime}.json")
                    results.append((runtime, "renderer_check", judged))
        except (Unmeasured, SystemExit) as e:                    # a page that failed, a hidden window, an incomplete footprint
            results.append((runtime, "what was still to run", dict(exit="-", verdict="NOT MEASURED", text=str(e))))
        except OSError as e:                                     # a result a checker did not write
            results.append((runtime, "what was still to run", dict(exit="-", verdict="NOT MEASURED", text=f"{type(e).__name__}: {e}")))
        notes += [f"page error, {runtime}: {e}" for e in under_test.page_errors] + under_test.notes
        if under_test.page_errors:
            results.append((runtime, "the page", dict(exit="-", verdict="NOT MEASURED", text="the page reported errors: figures from it are not evidence")))
    for runtime, name, got in results:
        print(f"== task {task}, {runtime}, {name}: {outcome(got)}\n{got['text']}\n")
    for note in notes:
        print("note:", note)
    outcomes = [outcome(got) for _, _, got in results]
    undone = [o for o in outcomes if o in ("NOT RUN", "NOT MEASURED") or o.startswith("UNEXPECTED")]
    if task == 4 and not undone:
        return score_task4(work, results)
    print(f"SCORE task {task}: " + "; ".join(f"{runtime} {name} {outcome(got)}" for runtime, name, got in results))
    if undone:
        print(f"SCORE task {task} INCOMPLETE: {len(undone)} of {len(results)} entries are not a checker's verdict. This is not a result for the session")
        return 2
    if all(o == "PASS" for o in outcomes):
        return 0
    compares = {runtime: outcome(got) for runtime, name, got in results if name.startswith("oracle_check compare")}
    rest = [outcome(got) for _, name, got in results if not name.startswith("oracle_check compare")]
    if task == 3 and all(o == "PASS" for o in rest) and all(o == "PASS" or adjudication.get(runtime) for runtime, o in compares.items()):
        print("SCORE task 3 TO ADJUDICATE: every check passed except that the display differs from the reference, inside its own region only and with the "
              "display section passed. The evaluator settles it from the crops by the rule in agent/README.md and records which way")
        return 3
    return 1


def score_task4(work: Path, results: list) -> int:
    """Task 4's last lines: one per criterion, the counted ones deciding, the two unqualified ones reported."""
    compare = next(outcome(got) for _, name, got in results if name.startswith("oracle_check compare"))
    rows = task4_criteria(load(work / "interaction-wkwebview.json"), compare, load(work / "renderer-wkwebview.json"))
    for name, counted, status, lines in rows:
        print(f"TASK 4 {'counted ' if counted else 'reported'} | {name} | {status}" + "".join(f"\n    {line}" for line in lines))
    whole = next(outcome(got) for _, name, got in results if name == "renderer_check")
    print(f"note: renderer_check as a whole says {whole}. The renderer is not qualified as a whole for any editor here, the sound reference included: "
          f"the two reported criteria are {UNQUALIFIED}")
    counted = [status for _, c, status, _ in rows if c]
    if "NOT MEASURED" in counted or any(status == "NOT MEASURED" for _, c, status, _ in rows if not c):
        print("SCORE task 4 INCOMPLETE: a criterion was not measured. This is not a result for the session")
        return 2
    failed = [name for name, c, status, _ in rows if c and status != "PASS"]
    repaired = [name.split(":")[0] for name, c, status, _ in rows if c and status == "PASS" and name.startswith(FAULTS4)]
    print(f"TASK 4 of the three criteria the delivered editor does not meet ({', '.join(FAULTS4)}): {len(repaired)} passed"
          + (f"; another counted criterion did not pass: {'; '.join(n for n in failed if not n.startswith(FAULTS4))}" if any(not n.startswith(FAULTS4) for n in failed) else ""))
    print(f"SCORE task 4: {len(counted) - len(failed)} of {len(counted)} counted criteria passed" + (": not passed: " + "; ".join(failed) if failed else ""))
    return 1 if failed else 0


def self_test() -> int:
    """The arithmetic between a screenshot and a number, on made-up images: no browser needed."""
    failures = []
    def image(w, h, lit):
        return {"w": w, "h": h, "rows": [bytes(v for x in range(w) for v in ((255, 255, 255, 255) if (x, y) in lit else (0, 0, 0, 255))) for y in range(h)]}
    lit = {(x, y) for x in range(20, 60) for y in range(10, 30)}                 # a 40 x 20 block at twice the CSS scale
    entry = {"display": "value", "pose": "p", "perspective": True, "off_axis_deg": 30, "surface_px": [[10, 5], [30, 5], [30, 15], [10, 15]],
             "covered": [[10, 5], [29, 14], [40, 40]]}
    got = display_entry(entry, image(80, 60, lit), image(80, 60, set()), 40)
    if got["content_box_px"] != [10.0, 5.0, 20.0, 10.0] or got["occluded_px"] != 3 or got["occluded_px_changed"] != 2:
        failures.append(f"display entry: {got}")
    if display_entry(dict(entry, covered=[]), image(80, 60, set()), image(80, 60, set()), 40)["content_box_px"] is not None:
        failures.append("nothing drawn must give no content box")
    if changed_pixels(image(4, 4, {(1, 1)}), image(4, 4, set())) != {(1, 1)}:
        failures.append("changed pixels")
    for name, want, text, ok in (("interaction_check", "hits", "hits      PASS\nINTERACTION_CHECK FAIL: display FAIL", False),
                                 ("interaction_check", "hits", "x\nINTERACTION_CHECK FAIL: hits FAIL", True),
                                 ("interaction_check", "hits", "x\nINTERACTION_CHECK FAIL: display FAIL, hits FAIL", False),
                                 ("renderer_check", "-", "x\nRENDERER_CHECK PASS", True),
                                 ("renderer_check", "cycles", "x\nRENDERER_CHECK FAIL: memory INSUFFICIENT, cycles FAIL", False),
                                 ("oracle_check captures", "missing capture: a", "missing capture: a\nORACLE INCOMPLETE", True)):
        if matches(name, want, text) != ok:
            failures.append(f"matching {name} {want!r} against {text!r}")
    # ---- readings: made-up series. An incomplete sample is never a smaller footprint, and nothing is ever 0 MB by omission
    def sample(t, **mb):                                         # sample(3, a=10, b=None): process 2 could not be read; left out: absent
        return {"t_s": t, "load_1m": 1.0, "processes": [{"pid": {"a": 1, "b": 2, "c": 3, "x": 9}[k], "name": k, "mb": v} for k, v in mb.items()]}
    def series(rows, mark_t=10.0, members=(1, 2, 3), exited=(), unaccounted=()):
        return Series({"rows": rows, "marks": [{"label": "m", "t_s": mark_t}]},
                      [{"label": "m", "members": list(members), "exited": list(exited), "unaccounted": list(unaccounted)}])
    def reading(what, made, want):
        try:
            got = made().reading("m", 4)
        except Unmeasured as e:
            got = "unmeasured"
            if want != "unmeasured":
                failures.append(f"{what}: unmeasured ({e}), wanted {want}")
        if got != want and not (got == "unmeasured" and want != "unmeasured"):
            failures.append(f"{what}: {got}, wanted {want}")
    full = [sample(t, a=100, b=50, c=30) for t in (7, 8, 9, 10)]
    reading("complete samples", lambda: series(full), 180.0)
    reading("the median, not the last sample", lambda: series([sample(7, a=100, b=50, c=30), sample(8, a=100, b=50, c=90), sample(9, a=100, b=50, c=30)]), 180.0)
    reading("a matching process the shell does not name: not left out of a sum in silence", lambda: series([dict(r, processes=r["processes"] + [{"pid": 9, "name": "x", "mb": 500}]) for r in full]), "unmeasured")
    reading("a helper the shell could not name, present in the samples", lambda: series([sample(t, a=100, b=50, x=30) for t in (7, 8, 9, 10)], members=(1, 2)), "unmeasured")
    reading("each sample has some of the processes and their union has all", lambda: series([sample(7, a=100), sample(8, b=50), sample(9, c=30), sample(10, a=100, b=50)]), "unmeasured")
    reading("a helper missing from every sample", lambda: series([sample(t, a=100, b=50) for t in (7, 8, 9, 10)]), "unmeasured")
    reading("samples with no owned process are not 0 MB", lambda: series([sample(t) for t in (7, 8, 9, 10)]), "unmeasured")
    reading("samples holding only another process", lambda: series([sample(t, x=500) for t in (7, 8, 9, 10)]), "unmeasured")
    reading("a process that could not be read", lambda: series([sample(t, a=100, b=None, c=30) for t in (7, 8, 9, 10)]), "unmeasured")
    reading("one incomplete sample among enough complete ones is left out, not summed", lambda: series([*full[:3], sample(10, a=100)]), 180.0)
    reading("two complete samples are too few", lambda: series([sample(7, a=100), sample(8, a=100), *full[2:]]), "unmeasured")
    reading("the shell names no process", lambda: series(full, members=()), "unmeasured")
    reading("stale: the newest complete sample is 3 s before the mark", lambda: series([sample(t, a=100, b=50, c=30) for t in (6, 6.5, 7)]), "unmeasured")
    reading("samples after the mark are not the reading", lambda: series([sample(t, a=100, b=50, c=30) for t in (11, 12, 13)]), "unmeasured")
    reading("a confirmed exit: the reading is of the processes that remain", lambda: series([sample(t, a=100, b=50) for t in (7, 8, 9, 10)], members=(1, 2), exited=(3,)), 150.0)
    reading("gone without a confirmed exit", lambda: series([sample(t, a=100, b=50) for t in (7, 8, 9, 10)], members=(1, 2), unaccounted=(3,)), "unmeasured")
    reading("no such mark", lambda: Series({"rows": full, "marks": []}, []), "unmeasured")
    two = lambda rows, second=(1, 2, 3): Series({"rows": rows, "marks": [{"label": "a", "t_s": 7}, {"label": "b", "t_s": 10}]},
                                                [{"label": "a", "members": [1, 2, 3], "exited": [], "unaccounted": []},
                                                 {"label": "b", "members": list(second), "exited": [], "unaccounted": []}])
    if two(full).between("a", "b") != ([0, 1, 2, 3], [180, 180, 180, 180]):
        failures.append(f"a series between two marks: {two(full).between('a', 'b')}")
    for what, made in (("a series with one incomplete sample", lambda: two([*full[:2], sample(9, a=100, b=50), full[3]])),
                       ("a series whose processes changed", lambda: two(full, second=(1, 2)))):
        try:
            failures.append(f"{what} was read: {made().between('a', 'b')}")
        except Unmeasured:
            pass
    stray = [dict(r, processes=r["processes"] + [{"pid": 9, "name": "x", "mb": 500}]) if r["t_s"] == 9 else r for r in full]
    for what, made in (("a series with a process the shell does not name in one sample", lambda: two(stray)),
                       ("a series with such a process in every sample", lambda: two([dict(r, processes=r["processes"] + [{"pid": 9, "name": "x", "mb": 500}]) for r in full]))):
        try:
            failures.append(f"{what} was read with the process left out: {made().between('a', 'b')}")
        except Unmeasured as e:
            if "not named by the shell" not in str(e):
                failures.append(f"{what}: refused for another reason: {e}")
    for seen, want in (({"lost_events": 1, "restored_events": 1, "lost_between": True, "lost_after": False}, (1, 1)), (None, (0, 0)), ({}, (0, 0)),
                       ({"lost_events": 1, "restored_events": 1, "lost_between": False, "lost_after": False}, (0, 1)),
                       ({"lost_events": 1, "restored_events": 1, "lost_between": True, "lost_after": True}, (1, 0)),
                       ({"lost_events": 0, "restored_events": 0, "lost_between": True, "lost_after": False}, (0, 0)),
                       ({"lost_events": 2, "restored_events": 1, "lost_between": True, "lost_after": False}, (2, 1))):
        if observed_events(seen) != want:
            failures.append(f"observed events of {seen}: {observed_events(seen)}, wanted {want}")
    # ---- task 4 by criterion, on renderer_check's own judgement of made-up reports; task 3's adjudication on made-up images
    sys.path.insert(0, str(JUCE))
    import renderer_check
    def judged(change=lambda r: None, **limits):
        report = json.loads(json.dumps(renderer_check.EXAMPLE))
        report["plan"]["limits"] = {"editor_mb": 900, "editors_mb": {"2": 1500}, "cycle_growth_mb": 20, "startup_ms": 5000, "stall_ms": 250, **limits}
        change(report)
        return renderer_check.judge(report)
    inter = lambda **st: {"sections": {n: {"status": st.get(n, "PASS"), "fails": [f"{n} failed"] if st.get(n) == "FAIL" else []} for n in ("display", "hits", "rotation", "gestures", "frames", "focus")}}
    loss = lambda r: r["cycles"][1]
    def criteria(what, rows, **want):
        got = {name.split(":")[0].split(",")[0]: (counted, status) for name, counted, status, _ in rows}
        for key, value in want.items():
            if got.get(key.replace("_", " ")) != value:
                failures.append(f"task 4, {what}: {key} is {got.get(key.replace('_', ' '))}, wanted {value}; all: {got}")
    sound = judged()
    if sound["sections"]["cycles"]["status"] != "PASS" or sound["sections"]["memory"]["status"] not in ("PASS", "INSUFFICIENT"):
        failures.append(f"task 4: the example report no longer judges as these tests assume: {[(n, v['status']) for n, v in sound['sections'].items()]}")
    criteria("a sound editor", task4_criteria(inter(), "PASS", sound), open_and_close=(True, "PASS"), idle_rendering=(True, "PASS"), context_loss=(True, "PASS"),
             visual_regression=(True, "PASS"), memory_growth_over_repeated_context_losses=(False, "reported: within the limit"))
    grown = judged(lambda r: loss(r).update(after_mb=[530, 560, 610]))
    criteria("growth over context losses is reported and not counted", task4_criteria(inter(), "PASS", grown), context_loss=(True, "PASS"), open_and_close=(True, "PASS"),
             memory_growth_over_repeated_context_losses=(False, "reported: over the limit"))
    criteria("an undisposed editor", task4_criteria(inter(), "PASS", judged(lambda r: r["cycles"][0].update(after_mb=[150, 300, 450, 600, 750]))),
             open_and_close=(True, "FAIL"), context_loss=(True, "PASS"))
    criteria("views that differ after a loss", task4_criteria(inter(), "PASS", judged(lambda r: loss(r)["recovery"].update(views_matching=[0, 0, 0]))),
             context_loss=(True, "FAIL"), open_and_close=(True, "PASS"))
    criteria("a loss nobody observed", task4_criteria(inter(), "PASS", judged(lambda r: loss(r)["recovery"].update(losses_observed=[0, 0, 0], restorations_observed=[0, 0, 0]))),
             context_loss=(True, "NOT MEASURED"))
    criteria("recovery failing and growth together", task4_criteria(inter(), "PASS", judged(lambda r: (loss(r).update(after_mb=[530, 560, 610]), loss(r)["recovery"].update(parameters_matching=[12, 12, 9])))),
             context_loss=(True, "FAIL"), memory_growth_over_repeated_context_losses=(False, "reported: over the limit"))
    criteria("frames drawn while idle", task4_criteria(inter(frames="FAIL"), "PASS", sound), idle_rendering=(True, "FAIL"))
    criteria("a changed view", task4_criteria(inter(), "FAIL", sound), visual_regression=(True, "FAIL"))
    criteria("a broken hit test", task4_criteria(inter(hits="FAIL"), "PASS", sound), idle_rendering=(True, "PASS"))
    if [status for name, _, status, _ in task4_criteria(inter(hits="FAIL"), "PASS", sound) if name.startswith("interaction otherwise")] != ["FAIL"]:
        failures.append("task 4: a failed interaction section other than frames must fail its own criterion")
    over = task4_criteria(inter(), "PASS", judged(editor_mb=10))
    if [(c, st) for name, c, st, _ in over if name == "memory: the plan's limits"] != [(True, "FAIL")]:
        failures.append(f"task 4: a memory limit of the plan passed must be a counted failure: {[(n, c, st) for n, c, st, _ in over]}")
    if [(c, st.split(":")[0]) for name, c, st, _ in over if name == "memory attribution"] != [(False, "reported")]:
        failures.append("task 4: memory attribution is reported and not counted")
    rep = lambda lost, restored: {"cycles": [{"kind": "open-close"}, {"kind": "context-loss", "recovery": {"losses_observed": lost, "restorations_observed": restored}}]}
    for what, report, want in (("every loss observed", rep([1, 1, 1], [1, 1, 1]), []), ("one cycle without a loss", rep([1, 0, 1], [1, 0, 1]), [2]),
                               ("a loss not restored", rep([1, 1, 1], [1, 1, 0]), [3]), ("two losses in a cycle", rep([2, 1, 1], [2, 1, 1]), [1]),
                               ("no counts", {"cycles": [{"kind": "context-loss", "recovery": {}}]}, ["every one: the counts are missing"]),
                               ("no context-loss entry", {"cycles": [{"kind": "open-close"}]}, ["every one: the counts are missing"])):
        if unobserved(report) != want:
            failures.append(f"unobserved losses, {what}: {unobserved(report)}, wanted {want}")
    if sorted(n.split(":")[0] for n, c, _, _ in task4_criteria(inter(), "PASS", sound) if c and n.startswith(FAULTS4)) != sorted(FAULTS4):
        failures.append("task 4: the three criteria of the delivered faults are no longer named as FAULTS4 names them")
    px = lambda lit: {"w": 8, "h": 6, "rows": [bytes(v for x in range(8) for v in ((200, 200, 200, 255) if (x, y) in lit else (0, 0, 0, 255))) for y in range(6)]}
    for what, lit, want in (("nothing differs", set(), (0, 0)), ("a difference inside the region", {(2, 2), (3, 3)}, (2, 0)),
                            ("one pixel outside it", {(2, 2), (6, 2)}, (2, 1)), ("the first column past the region", {(4, 2)}, (1, 1)), ("the row above it", {(2, 1)}, (1, 1))):
        if outside_region(px(set()), px(lit), [2, 2, 2, 2]) != want:
            failures.append(f"task 3, {what}: {outside_region(px(set()), px(lit), [2, 2, 2, 2])}, wanted {want}")
    one_code = px(set()); one_code["rows"][5] = bytes([1, 0, 0, 255]) + one_code["rows"][5][4:]
    if outside_region(px(set()), one_code, [2, 2, 2, 2]) != (1, 1):
        failures.append("task 3: a difference of one code outside the region must count")
    try:
        failures.append(f"task 3: captures of two sizes were compared: {outside_region(px(set()), dict(px(set()), w=7), [2, 2, 2, 2])}")
    except Unmeasured:
        pass
    if "exited" in cycle_figures([200, 190, 195, 230, 221, 190], 189) or "nothing held at the end" not in cycle_figures([200, 190, 195, 230, 221, 190], 189) \
            or "+31.0 MB" not in cycle_figures([200, 190, 195, 230, 221, 190], 189) or "still held" not in cycle_figures([200, 190, 195, 230, 221, 260], 250):
        failures.append("the figures beside a cycles verdict")
    for got, want in ((dict(verdict="MEASURED", exit=3), "MEASURED"), (dict(verdict="MEASURED", exit=0), "UNEXPECTED"), (dict(verdict="PASS", exit=0), "PASS"), (dict(verdict="FAIL", exit=1), "FAIL"), (dict(verdict="REVIEW", exit=3), "REVIEW"),
                      (dict(verdict="PASS", exit=1), "UNEXPECTED"), (dict(verdict="FAIL", exit=0), "UNEXPECTED"), (dict(verdict="", exit=2), "UNEXPECTED"),
                      (dict(verdict="PASS", exit=2), "UNEXPECTED"), (dict(verdict="NOT MEASURED", exit="-"), "NOT MEASURED"), (dict(verdict="PASS", exit=-9), "UNEXPECTED")):
        if not outcome(got).startswith(want):
            failures.append(f"outcome of {got}: {outcome(got)}")
    if TASKS[4]["runtimes"] != ("wkwebview",) or TASKS[3]["oracle"] != ("front", "A") or available("chromium", None) is None:
        failures.append("task 4 is scored in the WebView only, task 3 compares the front views, and a browser that was not given is not available")
    if limits()["editors_mb"].get("2") is None or not table(HERE / "expectations.tsv"):
        failures.append("limits.tsv or expectations.tsv cannot be read")
    for line in failures:
        print("FAIL", line)
    print("qualify.py self-test:", "FAILED" if failures else "ok")
    return 1 if failures else 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser(prog="qualify.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch-three", allow_abbrev=False)
    f.add_argument("--work", type=Path, required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    r.add_argument("--work", type=Path, required=True, help="a folder outside the repository for three.js, the shell and all evidence")
    r.add_argument("--browser", help="a Chromium-family binary, for the chromium runtime")
    r.add_argument("--runtime", action="append", choices=("wkwebview", "chromium"), help="default: both, the WebView first")
    r.add_argument("--part", action="append", choices=("interaction", "oracle", "renderer"), help="default: all three")
    s = sub.add_parser("score", allow_abbrev=False)
    s.add_argument("--task", type=int, choices=(2, 3, 4), required=True)
    s.add_argument("--folder", type=Path, required=True, help="the task folder as the session left it")
    s.add_argument("--reference", type=Path, required=True, help="the folder `reference` froze before the sessions: the same one for both conditions")
    s.add_argument("--anchors", type=Path, required=True, help="a file holding the REFERENCE lines `reference` printed, kept outside that folder")
    s.add_argument("--work", type=Path, required=True)
    s.add_argument("--browser")
    e = sub.add_parser("reference", allow_abbrev=False)
    e.add_argument("--work", type=Path, required=True, dest="work", metavar="OUT", help="a new folder outside the repository for the frozen reference")
    e.add_argument("--browser")
    e.add_argument("--runtime", action="append", choices=("wkwebview", "chromium"), help="default: both")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    if REPO in [work, *work.parents]:
        ap.error("--work must be outside the repository: nothing a run produces is committed")
    if args.command == "fetch-three":
        print(fetch_three(work))
        return 0
    if args.command == "score":
        try:
            return score(args.task, args.folder.resolve(), args.reference.resolve(), args.anchors.resolve(), work, args.browser)
        except Exception:                                        # the scoring itself broke: never the status of an editor that did not pass
            import traceback
            traceback.print_exc()
            print(f"SCORE task {args.task} INCOMPLETE: the scoring stopped on an error of its own. This is not a result for the session")
            return 2
    if args.command == "reference":
        if work.exists():
            ap.error(f"{work} exists: a reference is frozen once, into a new folder")
        return freeze_reference(work, args.browser, args.runtime or ["wkwebview", "chromium"])
    runtimes = args.runtime or ["wkwebview", "chromium"]
    if "chromium" in runtimes and not args.browser:
        ap.error("--browser BINARY is needed for the chromium runtime")
    return qualify(work, args.browser, [r for r in ("wkwebview", "chromium") if r in runtimes], args.part or ["interaction", "oracle", "renderer"])


if __name__ == "__main__":
    sys.exit(main())
