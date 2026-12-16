#!/usr/bin/env python3
"""Run the graphics fixture in a browser harness and in a macOS WebView, hand its evidence to the skills' checkers,
and compare what they say with expectations.tsv.

  qualify.py fetch-three --work DIR                     download the pinned three.js release and verify its digest
  qualify.py run --work DIR [--browser BINARY] [--runtime chromium|wkwebview] [--part interaction|oracle|renderer]
  qualify.py score --task 2|3|4 --folder TASK_DIR --work DIR [--browser BINARY]     an editor delivered by an agent session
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
            stdout, stderr = process.communicate(timeout=240)
        except subprocess.TimeoutExpired:
            process.terminate()                                  # this script's own child, and only it
            stdout, stderr = process.communicate()
            stderr += "\n(timed out)"
        httpd.shutdown()
        (out / "shell.log").write_text(f"exit {process.returncode}\n{stdout}\n{stderr}", encoding="utf-8")
        (out / "served.json").write_text(json.dumps(run.served, indent=1), encoding="utf-8")
        shutil.rmtree(out / "profile", ignore_errors=True)      # the browser's throwaway profile
        if (out / "failure.json").is_file():
            raise SystemExit(f"{out}: the page's scenario failed: {(out / 'failure.json').read_text()[:600]}")
        for record in sorted(out.glob("*.json")):                # what the page wrote: errors and a hidden page void the run
            data = load(record)
            if isinstance(data, dict) and data.get("visible_at_end") is False:
                raise SystemExit(f"{record}: the page was hidden before the run ended (locked screen, covered window): nothing in it is evidence")
            if isinstance(data, dict) and data.get("errors"):
                self.page_errors.append(f"{record}: {data['errors'][:3]}")
        if footprint:                                            # the footprint is of this shell's processes, all of them, and no others
            series = Series(out)
            if set(series.pids) != series.own:
                raise SystemExit(f"{out}: of the shell's processes {sorted(series.own)} only {series.pids} were sampled: the footprint is incomplete")
            if series.others:
                self.notes.append(f"{out.name}: left out of the footprint, not named by the shell as its own: "
                                  + ", ".join(f"process {pid} (peak {mb:g} MB)" for pid, mb in sorted(series.others.items())))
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

class Series:
    """A sampled series, reduced to the shell's own processes: the shell, and the WebKit helpers it names."""

    def __init__(self, out: Path):
        data, own = load(out / "series.json"), load(out / "shell.json")["processes"]
        self.own = {own["shell"], own["gpu"], own["networking"], *own["web_content"]} - {0}
        self.rows, self.others = [], {}
        for r in data["rows"]:
            if r["total_mb"] is None:
                continue
            mine = [p for p in r["processes"] if p["pid"] in self.own]
            for p in r["processes"]:
                if p["pid"] not in self.own:                    # another WebKit helper: kept out of the sum, and said
                    self.others[p["pid"]] = max(self.others.get(p["pid"], 0), p["mb"])
            self.rows.append(dict(r, processes=mine, total_mb=round(sum(p["mb"] for p in mine), 3)))
        self.marks = {m["label"]: m["t_s"] for m in data["marks"]}
        self.pids = sorted({p["pid"] for r in self.rows for p in r["processes"]})

    def between(self, a: str, b: str) -> list:
        return [r for r in self.rows if self.marks[a] <= r["t_s"] <= self.marks[b]]

    def at(self, label: str) -> dict:
        return [r for r in self.rows if r["t_s"] <= self.marks[label]][-1]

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
    rows = series.between("idle start", "idle end")
    return {"instances": instances, "load_1m": series.load(), "t_s": [round(r["t_s"] - rows[0]["t_s"], 2) for r in rows], "mb": [r["total_mb"] for r in rows]}


def renderer_reports(session: Session, notes: list, broken: bool = True) -> dict:
    """Measure once with the sound fixture; then the two broken lifecycles. Returns {variant: report path}."""
    from image_compare import read_png
    floor = session.run("floor", footprint=True)
    one = session.run("memory", footprint=True)
    two = session.run("idle", pages=2, footprint=True)
    runs = {"cycles": {v: session.run("cycles", v, query="&n=10", footprint=True) for v in ("good", "no-dispose")[:1 + broken]},
            "context-loss": {v: session.run("context-loss", v, query="&n=5", footprint=True) for v in ("good", "no-context-recovery")[:1 + broken]}}
    s_floor, s_one, s_two = Series(floor), Series(one), Series(two)
    memory, shell = load(one / "memory.json"), load(one / "shell.json")
    notes.append(f"{session.runtime}: every footprint is the sum of the shell's own processes, checked by process id in each run")

    def cycles_entry(out: Path) -> dict:
        s, page = Series(out), load(out / "cycles.json")
        marks = [f"cycle {i + 1}" for i in range(page["completed"])]
        return {"kind": "open-close", "completed": page["completed"], "after_mb": [s.at(m)["total_mb"] for m in marks],
                "helpers_after": [len(s.at(m)["processes"]) for m in marks]}

    def loss_entry(out: Path) -> dict:
        s, page = Series(out), load(out / "context-loss.json")
        before = [read_png(out / f)["pixel_sha256"] for f in page["before"]]
        marks = [f"loss {i + 1}" for i in range(page["completed"])]
        return {"kind": "context-loss", "completed": page["completed"], "after_mb": [s.at(m)["total_mb"] for m in marks],
                "helpers_after": [len(s.at(m)["processes"]) for m in marks],
                "recovery": {"views_compared": [len(r["after"]) for r in page["rounds"]],
                             "views_matching": [sum(read_png(out / f)["pixel_sha256"] == b for f, b in zip(r["after"], before)) for r in page["rounds"]],
                             "parameters_compared": [r["parameters_compared"] for r in page["rounds"]],
                             "parameters_matching": [r["parameters_matching"] for r in page["rounds"]]}}
    classes = [{"class": c["class"], "estimated_mb": c["estimated_mb"], "held_s": c["held_s"],
                "freed_mb": round(s_one.at(f"before {c['class']}")["total_mb"] - s_one.at(f"freed {c['class']}")["total_mb"], 1)} for c in memory["classes"]]
    startup = []
    for out, name in ((one, "memory.json"), (runs["cycles"]["good"], "cycles.json"), (runs["context-loss"]["good"], "context-loss.json")):
        startup += [dict(r, load_1m=Series(out).load()) for r in load(out / name)["startup"] if r["cold"]]    # one cold start per fresh process
    base = {"plan": {"instances": [1, 2], "cycles": {"open-close": 10, "context-loss": 5},
                     "startup_stages": ["module load", "scene build", "environment", "first frame"], "pacing": ["orbit"], "limits": limits()},
            "environment": {"webview": f"{shell['runtime']['name']}, {shell['runtime']['version']}", "visible": memory["visible"], "refresh_hz": shell["refresh_hz"]},
            "memory": {"idle": [idle_entry(s_one, 1), idle_entry(s_two, 2)], "floor_mb": round(statistics.median(r["total_mb"] for r in s_floor.between("floor start", "floor end")), 1),
                       "classes": classes},
            "startup": {"runs": startup},
            "pacing": [dict({k: v for k, v in p.items() if k not in ("inputs", "longest_input_gap_ms")}, load_1m=s_one.load()) for p in memory["pacing"]]}
    notes += [f"pacing, {p['scenario']}: the page received {p['inputs']} pointer moves, the longest gap between two {p['longest_input_gap_ms']:g} ms; "
              "a frame gap no longer than that is the input's, not the editor's" for p in memory["pacing"]]
    reports = {}
    for variant, c, k in (("good", "good", "good"), ("no-dispose", "no-dispose", "good"), ("no-context-recovery", "good", "no-context-recovery"))[:1 + 2 * broken]:
        report = dict(base, cycles=[cycles_entry(runs["cycles"][c]), loss_entry(runs["context-loss"][k])])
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
    for variant, report in renderer_reports(session, notes).items():
        results.append((variant, "renderer_check", tool(JUCE / "renderer_check.py", report, "--json", report.with_suffix(".result.json"))))


def qualify(work: Path, browser: str | None, runtimes: list, parts: list) -> int:
    expected = {(r["variant"], r["runtime"], r["tool"]): r for r in table(HERE / "expectations.tsv")}
    rows, notes, plans = [], [], {}
    if "wkwebview" in runtimes:                                  # the display stays awake for as long as this script runs
        subprocess.Popen(["caffeinate", "-d", "-w", str(os.getpid())])
    for runtime in runtimes:                                     # the WebView first: its plan is what a browser run is held against
        session, results = Session(work, runtime, browser), []
        if "interaction" in parts:
            part_interaction(session, results, notes)
        if "oracle" in parts:
            other = work / "runs" / "wkwebview" / "plan.json"            # this run's, or an earlier run's in the same work folder
            webview_plan = plans.get("wkwebview") or (load(other) if other.is_file() else None)
            plans[runtime] = part_oracle(session, results, notes, webview_plan if runtime == "chromium" else None)
        if "renderer" in parts and runtime == "wkwebview":
            part_renderer(session, results, notes)
        notes += [f"page error, {runtime}: {e}" for e in session.page_errors] + session.notes
        for variant, name, got in results:
            want = expected.get((variant, runtime, name))
            if want is None:
                rows.append((variant, runtime, name, "-", got["verdict"], got["exit"], "NOT EXPECTED"))
                continue
            met = got["verdict"] == want["verdict"] and matches(name, want["text"], got["text"])
            rows.append((variant, runtime, name, want["verdict"], got["verdict"], got["exit"], "as expected" if met else "DIFFERENT"))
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


def score(task: int, folder: Path, work: Path, browser: str | None) -> int:
    """What the checkers say about the editor in an agent task folder. Prints; decides nothing. The measuring page
    and the sound editor it is compared with are this repository's; only the editor under test is the session's."""
    overlay = folder / "fixture"
    if not (overlay / "fixture.js").is_file():
        raise SystemExit(f"{overlay}: no fixture.js: not a task folder of tasks 2 to 4")
    results, notes = [], []
    runtimes = (["wkwebview"] if sys.platform == "darwin" else []) + (["chromium"] if browser else [])
    for runtime in runtimes if task != 4 else runtimes[:1]:      # memory and pacing are measured in the WebView only
        under_test = Session(work / "delivered", runtime, browser, overlay)
        if task in (3, 4):
            out = under_test.run("interaction", "task")
            report = interaction_report(out)
            results.append((runtime, "interaction_check", tool(QA / "interaction_check.py", report, "--expected", out / "expected.json")))
        if task in (2, 4):                                       # against a baseline frozen now from the sound editor
            oracle, sound, root = QA / "oracle_check.py", Session(work / "sound", runtime, browser), work / "sound" / "runs" / runtime
            plan = make_plan(sound)
            (root / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
            first, second = (capture_run(sound, plan, "good", None, f"oracle-run{i}") for i in (1, 2))
            baseline = root / "baseline"
            if baseline.exists():                                # an earlier scoring's baseline, in this work folder
                subprocess.run(["chmod", "-R", "u+w", str(baseline)], check=True)
                shutil.rmtree(baseline)
            frozen = tool(oracle, "freeze", root / "plan.json", first, "--repeat", second, "--out", baseline)
            if frozen["exit"] != 0:
                raise SystemExit(f"the sound editor's baseline was not frozen: {frozen['text'][-400:]}")
            anchor = hashlib.sha256((baseline / "SHA256SUMS").read_bytes()).hexdigest()
            cls = "B" if task == 2 else "A"                      # task 2 restores a look; task 4 must not change a pixel
            declaration = root / "declaration.json"
            declaration.unlink(missing_ok=True)
            made = tool(oracle, "declare", baseline, "--sha256", anchor, "--class", cls, "--changed", "fixture.js", "--out", declaration)
            if made["exit"] != 0:
                raise SystemExit(f"declare: {made['text']}")
            digest = hashlib.sha256(declaration.read_bytes()).hexdigest()
            run = capture_run(under_test, plan, "good", digest, "delivered")     # the same variant file: only the editor differs
            results.append((runtime, f"oracle_check compare (class {cls})", tool(oracle, "compare", baseline, run, "--sha256", anchor, "--declaration", declaration,
                                                                                 "--declared", digest, "--crops", work / f"crops-{runtime}")))
        if task == 4:
            for variant, report in renderer_reports(under_test, notes, broken=False).items():
                results.append((runtime, "renderer_check", tool(JUCE / "renderer_check.py", report)))
        notes += [f"page error, {runtime}: {e}" for e in under_test.page_errors] + under_test.notes
    for runtime, name, got in results:
        print(f"== task {task}, {runtime}, {name}: {got['verdict']} (exit {got['exit']})\n{got['text']}\n")
    for note in notes:
        print("note:", note)
    return 0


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
    s.add_argument("--work", type=Path, required=True)
    s.add_argument("--browser")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    if REPO in [work, *work.parents]:
        ap.error("--work must be outside the repository: nothing a run produces is committed")
    if args.command == "fetch-three":
        print(fetch_three(work))
        return 0
    if args.command == "score":
        return score(args.task, args.folder.resolve(), work, args.browser)
    runtimes = args.runtime or ["wkwebview", "chromium"]
    if "chromium" in runtimes and not args.browser:
        ap.error("--browser BINARY is needed for the chromium runtime")
    return qualify(work, args.browser, [r for r in ("wkwebview", "chromium") if r in runtimes], args.part or ["interaction", "oracle", "renderer"])


if __name__ == "__main__":
    sys.exit(main())
