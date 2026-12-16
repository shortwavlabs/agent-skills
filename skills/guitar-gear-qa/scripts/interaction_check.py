#!/usr/bin/env python3
"""Judge the numbers a real-time editor's test harness records about interaction: displays, hit regions, rotation
direction, gestures, frames, focus and tooltips.

  interaction_check.py REPORT.json [--skip SECTION=REASON ...] [--json OUT.json] [thresholds]
  interaction_check.py --example      print a small report that passes, as a starting point
  interaction_check.py --self-test

The harness (a page script, or the plug-in's own test host) measures; this tool does the arithmetic and refuses to
call a thin report a pass. It renders nothing and never looks at a picture: the owner still judges the look.

REPORT.json holds six sections. Screen positions are CSS pixels of the editor window, y down.

  display   one entry per camera pose, for each dynamic display (preset name, meter, tuner):
            {"pose": "right34", "perspective": true, "off_axis_deg": 38,
             "surface_px": [[x, y] x 4],        the display surface's four corners, projected by the camera in use
             "content_box_px": [x, y, w, h],    measured from the screen: the bounding box of the pixels that differ
                                                between two captures of this pose, one with a test pattern filling
                                                the display and one blank; null when no pixel differs
             "occluded_px": 1200, "occluded_px_changed": 0}   optional: pixels of the surface that a nearer part
                                                covers, and how many of them are among the differing pixels
            FAIL when nothing is drawn in a pose, when the content's box leaves the surface's box by more than
            --display-px (content that is not on the surface: an overlay registered in one camera), when it does
            not reach the surface's edges although no part covers the display, or when more than --occlusion-share
            of the covered pixels changed (content drawn over the part in front of it). Corners computed from the
            mesh that carries the texture would always agree with the surface: measure the screen.
  hits      one entry per pose: {"pose", "perspective", "off_axis_deg", "points": [[page, ray], ...]}. Each point of
            a grid over the stage gives the control the page's own hit testing returns there and the control whose
            hit proxy a raycast from the same point reaches first; null for none. FAIL when the page reaches less
            than --hit-cover of a control's raycast points in a pose (a region left where another camera put it).
            WARNING when more than --hit-tolerance of the points that hit anything disagree: outlines differ by a
            pixel by construction, so the share is a reading, not a verdict.
  rotation  one entry per rotary or lever: {"control", "clockwise_increases": true, "sweep_deg": 270,
            "mark_deg": [a0, ..., a1]}: the screen angle of the pointer mark (clockwise from 12 o'clock, from the
            layout camera) at increasing values, at least at 0, 0.5 and 1. clockwise_increases and sweep_deg come
            from the product's panel or manual, never from the exported rotation_sign: that is what is under test. FAIL when a step turns the other way,
            when the total is more than --sweep-deg from sweep_deg, or when a step would be 180 degrees or more
            (sample more values). This is the test of direction: metadata and geometry cannot give it.
  gestures  one entry per scenario: {"scenario", "ended_by": "release", "trusted": true,
            "events": [{"event": "begin" | "set" | "end", "param": "gain", "from": "ui" | "host"}, ...],
            "expect": {"gain": 1}}. The events are the host's own (the processor's parameter listener), in order.
            FAIL on a begin inside an open gesture, an end without a begin, a ui set outside a gesture, a gesture
            still open when the scenario ends, or a count of gestures different from expect. ended_by is one of
            release, cancel, lost-capture, blur, view-change, teardown. INSUFFICIENT without a scenario for each
            ending in --endings (default release, cancel, blur, teardown); the others are listed when absent.
  frames    one entry per step: {"step", "kind": "idle" | "change" | "burst", "frames": n} and for a burst (host
            automation, a preset load) "changes": n and "final_matches": true. FAIL when an idle step drew a frame
            ("allowed": n states an intended animation), a change drew none, or a burst did not end on the
            authoritative state. At least one idle step is required.
  focus     one entry per control and pose, with keyboard focus on it: {"pose", "perspective", "off_axis_deg",
            "control", "control_px": [x, y, w, h], "ring_px": [x, y, w, h] or null, "tooltip_px": [x, y, w, h] or
            null, "tooltip_hit_testable": false, "window": [w, h]}. FAIL when there is no focus indicator, when it
            is more than --focus-px from the control's box, when a tooltip leaves the window or takes pointer events.

display, hits and focus need at least one pose with "perspective": true and off_axis_deg >= --oblique-deg (the angle
between the view direction and the layout camera's). Checked from the layout camera alone they are INSUFFICIENT: a
page overlay and a region placed for one camera both pass there.

Results per section: PASS, FAIL, INSUFFICIENT, or NOT CHECKED when the section is absent or empty. --skip names a
section this product does not have (no display, no rotary) with the reason, which is printed and kept in the JSON.
Exit status: 0 every section passed or was skipped with a reason; 1 any FAIL, INSUFFICIENT or NOT CHECKED; 2 usage
or a report that cannot be read. Thresholds are defaults to start from, not acceptance criteria of a product.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SECTIONS = ("display", "hits", "rotation", "gestures", "frames", "focus")
ENDINGS = ("release", "cancel", "lost-capture", "blur", "view-change", "teardown")
REQUIRED_ENDINGS = "release,cancel,blur,teardown"
DEFAULTS = dict(display_px=2.0, occlusion_share=0.01, hit_cover=0.5, hit_tolerance=0.02, sweep_deg=3.0, focus_px=4.0, oblique_deg=20.0)

EXAMPLE = {
    "display": [
        {"pose": "front", "perspective": False, "off_axis_deg": 0, "surface_px": [[100, 50], [300, 50], [300, 80], [100, 80]],
         "content_box_px": [100, 50, 200, 30]},
        {"pose": "right34", "perspective": True, "off_axis_deg": 38, "surface_px": [[120, 60], [290, 48], [292, 76], [121, 92]],
         "content_box_px": [120.4, 48.3, 171.3, 43.5], "occluded_px": 400, "occluded_px_changed": 0}],
    "hits": [{"pose": "right34", "perspective": True, "off_axis_deg": 38,
              "points": [["gain", "gain"], ["gain", "gain"], [None, None], ["tone", "tone"], ["tone", "tone"]]}],
    "rotation": [{"control": "gain", "clockwise_increases": True, "sweep_deg": 270, "mark_deg": [225, 0, 135]}],
    "gestures": [{"scenario": f"drag, then {ending}", "ended_by": ending, "trusted": ending == "release", "expect": {"gain": 1},
                  "events": [{"event": "begin", "param": "gain", "from": "ui"}, {"event": "set", "param": "gain", "from": "ui"},
                             {"event": "end", "param": "gain", "from": "ui"}]} for ending in REQUIRED_ENDINGS.split(",")],
    "frames": [{"step": "3 s after a drag", "kind": "idle", "frames": 0}, {"step": "a view chosen", "kind": "change", "frames": 1},
               {"step": "3 s of automation", "kind": "burst", "changes": 600, "frames": 80, "final_matches": True}],
    "focus": [{"pose": "right34", "perspective": True, "off_axis_deg": 38, "control": "gain", "control_px": [40, 40, 30, 30],
               "ring_px": [38, 38, 34, 34], "tooltip_px": [30, 76, 60, 18], "tooltip_hit_testable": False, "window": [720, 480]}],
}


class ReportError(ValueError):
    """The report cannot be judged as written; the message names the entry and the field."""


def need(entry: dict, section: str, index: int, *fields) -> None:
    if not isinstance(entry, dict):
        raise ReportError(f"{section}[{index}] is not an object")
    for f in fields:
        if f not in entry:
            raise ReportError(f"{section}[{index}] has no {f!r}")


def numbers(value, n: int, what: str) -> list:
    if not isinstance(value, list) or len(value) != n or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value):
        raise ReportError(f"{what} must be {n} finite numbers")
    return value


def oblique(entries: list, limit: float) -> bool:
    return any(e.get("perspective") is True and isinstance(e.get("off_axis_deg"), (int, float)) and e["off_axis_deg"] >= limit for e in entries)


def thin(limit: float) -> str:
    return (f"no pose is a perspective view at least {limit:g} degrees off the layout camera: "
            "from the layout camera alone an overlay or a region placed for that camera passes")


def check_display(entries, t):
    fails, notes, covered = [], [], 0
    for i, e in enumerate(entries):
        need(e, "display", i, "pose", "surface_px", "content_box_px")
        if not isinstance(e["surface_px"], list) or len(e["surface_px"]) != 4:
            raise ReportError(f"display[{i}].surface_px must be four [x, y] corners")
        xs, ys = zip(*(numbers(c, 2, f"display[{i}].surface_px corner") for c in e["surface_px"]))
        occluded = e.get("occluded_px", 0)
        if e["content_box_px"] is None:
            fails.append(f"{e['pose']}: no pixel changes with the display's content: it is not drawn in this pose")
        else:
            x, y, w, h = numbers(e["content_box_px"], 4, f"display[{i}].content_box_px")
            out = max(min(xs) - x, min(ys) - y, x + w - max(xs), y + h - max(ys))
            short = max(x - min(xs), y - min(ys), max(xs) - x - w, max(ys) - y - h)
            if out > t["display_px"]:
                fails.append(f"{e['pose']}: the content leaves the display surface by {out:.1f} px (limit {t['display_px']:g}): it is not drawn on it")
            elif short > t["display_px"] and not occluded:
                fails.append(f"{e['pose']}: the test pattern stops {short:.1f} px short of the surface's edge and nothing covers the display")
        if occluded:
            covered += 1
            share = e.get("occluded_px_changed", 0) / occluded
            if share > t["occlusion_share"]:
                fails.append(f"{e['pose']}: {share:.1%} of the pixels a nearer part covers changed with the content: it is drawn over that part")
    if not covered:
        notes.append("no pose has a part in front of the display: occlusion NOT CHECKED")
    return fails, [] if oblique(entries, t["oblique_deg"]) else [thin(t["oblique_deg"])], [], notes


def check_hits(entries, t):
    fails, warnings = [], []
    for i, e in enumerate(entries):
        need(e, "hits", i, "pose", "points")
        if not isinstance(e["points"], list) or not e["points"]:
            raise ReportError(f"hits[{i}].points is empty")
        ray, both, hit, disagree = {}, {}, 0, 0
        for p in e["points"]:
            if not isinstance(p, list) or len(p) != 2:
                raise ReportError(f"hits[{i}].points holds [page, ray] pairs")
            page, r = p
            if page is None and r is None:
                continue
            hit += 1
            disagree += page != r
            if r is not None:
                ray[r] = ray.get(r, 0) + 1
                both[r] = both.get(r, 0) + (page == r)
        if not ray:
            fails.append(f"{e['pose']}: the raycast reached no control at any point: nothing was compared")
        for control, n in sorted(ray.items()):
            if both[control] < t["hit_cover"] * n:
                fails.append(f"{e['pose']}: the page reaches {control} at {both[control]} of the {n} points where its proxy is hit")
        if hit and disagree / hit > t["hit_tolerance"]:
            warnings.append(f"{e['pose']}: page and raycast disagree at {disagree / hit:.1%} of {hit} points (reading aid {t['hit_tolerance']:.0%})")
    return fails, [] if oblique(entries, t["oblique_deg"]) else [thin(t["oblique_deg"])], warnings, []


def check_rotation(entries, t):
    fails = []
    for i, e in enumerate(entries):
        need(e, "rotation", i, "control", "clockwise_increases", "mark_deg")
        marks = e["mark_deg"]
        if not isinstance(marks, list) or len(marks) < 3:
            raise ReportError(f"rotation[{i}].mark_deg needs the angle at three values or more (0, 0.5, 1)")
        numbers(marks, len(marks), f"rotation[{i}].mark_deg")
        steps = [(b - a + 180.0) % 360.0 - 180.0 for a, b in zip(marks, marks[1:])]
        sign = 1 if e["clockwise_increases"] else -1
        if any(abs(abs(s) - 180.0) < 1e-9 for s in steps):
            fails.append(f"{e['control']}: a step of 180 degrees has no direction: sample more values")
        elif any(abs(s) < 1e-9 for s in steps):
            fails.append(f"{e['control']}: the mark does not move between two values")
        elif any(s * sign < 0 for s in steps):
            fails.append(f"{e['control']}: turns {'anticlockwise' if sign > 0 else 'clockwise'} on screen as the value rises "
                         f"(steps {', '.join(f'{s:+.0f}' for s in steps)} degrees)")
        elif "sweep_deg" in e and abs(sum(steps) * sign - e["sweep_deg"]) > t["sweep_deg"]:
            fails.append(f"{e['control']}: sweeps {sum(steps) * sign:.1f} degrees on screen, expected {e['sweep_deg']:g}")
    return fails, [], [], []


def check_gestures(entries, t):
    fails, notes, endings, trusted = [], [], set(), False
    for i, e in enumerate(entries):
        need(e, "gestures", i, "scenario", "events")
        name = e["scenario"]
        if e.get("ended_by") is not None and e["ended_by"] not in ENDINGS:
            raise ReportError(f"gestures[{i}].ended_by is one of: {', '.join(ENDINGS)}")
        endings.add(e.get("ended_by"))
        trusted = trusted or e.get("trusted") is True
        opened, count = set(), {}
        if not isinstance(e["events"], list):
            raise ReportError(f"gestures[{i}].events must be a list")
        for j, ev in enumerate(e["events"]):
            if not isinstance(ev, dict) or ev.get("event") not in ("begin", "set", "end") or "param" not in ev:
                raise ReportError(f"gestures[{i}].events[{j}] needs an event (begin, set, end) and a param")
            if ev["event"] == "set" and ev.get("from") not in ("ui", "host"):
                raise ReportError(f"gestures[{i}].events[{j}]: a set says where it comes from, \"from\": \"ui\" or \"host\"")
            p = ev["param"]
            if ev["event"] == "begin":
                if p in opened:
                    fails.append(f"{name}: {p} begins a gesture inside its own open gesture")
                opened.add(p)
                count[p] = count.get(p, 0) + 1
            elif ev["event"] == "end":
                if p not in opened:
                    fails.append(f"{name}: {p} ends a gesture that never began")
                opened.discard(p)
            elif ev.get("from") == "ui" and p not in opened:
                fails.append(f"{name}: {p} is set from the page outside a gesture")
        for p in sorted(opened):
            fails.append(f"{name}: the gesture on {p} is still open at the end" + (f" (ended by {e['ended_by']})" if e.get("ended_by") else ""))
        for p, n in sorted(e.get("expect", {}).items()):
            if count.get(p, 0) != n:
                fails.append(f"{name}: {count.get(p, 0)} gestures on {p}, expected {n}")
    required = [x for x in t.get("endings", REQUIRED_ENDINGS).split(",") if x]
    if any(x not in ENDINGS for x in required):
        raise ReportError(f"--endings is a comma-separated list of: {', '.join(ENDINGS)}")
    missing = [x for x in ENDINGS if x not in endings and x not in required]
    if missing:
        notes.append("endings NOT CHECKED: " + ", ".join(missing))
    lacking = [x for x in required if x not in endings]
    insufficient = [f"no scenario ends by: {', '.join(lacking)}. A gesture that only a release ends is the one that stays open"] if lacking else []
    if not trusted:
        notes.append("no scenario used trusted input: a page-dispatched event may capture no pointer, so capture and drags leaving the window are NOT CHECKED")
    return fails, insufficient, [], notes


def check_frames(entries, t):
    fails, idle = [], 0
    for i, e in enumerate(entries):
        need(e, "frames", i, "step", "kind", "frames")
        frames = numbers([e["frames"]], 1, f"frames[{i}].frames")[0]
        if e["kind"] == "idle":
            idle += 1
            if frames > e.get("allowed", 0):
                fails.append(f"{e['step']}: {frames:g} frames drawn while nothing changed")
        elif e["kind"] == "change":
            if frames < 1:
                fails.append(f"{e['step']}: a visible change drew no frame")
        elif e["kind"] == "burst":
            need(e, "frames", i, "changes", "final_matches")
            if frames < 1 or e["final_matches"] is not True:
                fails.append(f"{e['step']}: the picture does not end on the authoritative state (frames {frames:g}, final_matches {e['final_matches']!r}): no trailing render")
        else:
            raise ReportError(f"frames[{i}].kind is idle, change or burst")
    return fails, [] if idle else ["no idle step: whether the editor stops drawing was not measured"], [], []


def check_focus(entries, t):
    fails = []
    for i, e in enumerate(entries):
        need(e, "focus", i, "pose", "control", "control_px", "ring_px")
        where = f"{e['pose']}, {e['control']}"
        box = numbers(e["control_px"], 4, f"focus[{i}].control_px")
        if e["ring_px"] is None:
            fails.append(f"{where}: no focus indicator is drawn")
        else:
            ring = numbers(e["ring_px"], 4, f"focus[{i}].ring_px")
            gap = max(abs(ring[0] - box[0]), abs(ring[1] - box[1]), abs(ring[0] + ring[2] - box[0] - box[2]), abs(ring[1] + ring[3] - box[1] - box[3]))
            if gap > t["focus_px"]:
                fails.append(f"{where}: the focus indicator is {gap:.0f} px from the control's box (limit {t['focus_px']:g})")
        if e.get("tooltip_px") is not None:
            tip, window = numbers(e["tooltip_px"], 4, f"focus[{i}].tooltip_px"), numbers(e.get("window"), 2, f"focus[{i}].window")
            if tip[0] < 0 or tip[1] < 0 or tip[0] + tip[2] > window[0] or tip[1] + tip[3] > window[1]:
                fails.append(f"{where}: the tooltip leaves the window")
            if e.get("tooltip_hit_testable") is not False:
                fails.append(f"{where}: the tooltip takes pointer events (or the report does not say): it can cover the control it names")
    return fails, [] if oblique(entries, t["oblique_deg"]) else [thin(t["oblique_deg"])], [], []


CHECKS = dict(display=check_display, hits=check_hits, rotation=check_rotation, gestures=check_gestures, frames=check_frames, focus=check_focus)


def judge(report: dict, skips: dict = None, thresholds: dict = None) -> dict:
    """{section: {status, fails, insufficient, warnings, notes}} and passed. Pure: tested without a harness."""
    if not isinstance(report, dict):
        raise ReportError("the report is not a JSON object")
    t, skips = {**DEFAULTS, **(thresholds or {})}, skips or {}
    for name in skips:
        if name not in SECTIONS:
            raise ReportError(f"--skip names an unknown section {name!r}; the sections are: {', '.join(SECTIONS)}")
        if report.get(name):
            raise ReportError(f"--skip {name}: the report has that section. Remove one of the two")
    sections = {}
    for name in SECTIONS:
        entries = report.get(name)
        if name in skips:
            sections[name] = dict(status="SKIPPED", reason=skips[name])
        elif not entries:
            sections[name] = dict(status="NOT CHECKED")
        else:
            if not isinstance(entries, list):
                raise ReportError(f"{name} must be a list of entries")
            fails, insufficient, warnings, notes = CHECKS[name](entries, t)
            sections[name] = dict(status="FAIL" if fails else "INSUFFICIENT" if insufficient else "PASS", entries=len(entries),
                                  fails=fails, insufficient=insufficient, warnings=warnings, notes=notes)
    return dict(tool="interaction_check.py", thresholds=t, sections=sections,
                passed=all(s["status"] in ("PASS", "SKIPPED") for s in sections.values()))


def describe(result: dict) -> str:
    lines = []
    for name, s in result["sections"].items():
        lines.append(f"{name:9s} {s['status']}" + (f" by the caller: {s['reason']}" if s["status"] == "SKIPPED" else f" ({s['entries']} entries)" if "entries" in s else ""))
        for key, label in (("fails", "FAIL"), ("insufficient", "INSUFFICIENT"), ("warnings", "WARNING"), ("notes", "note")):
            lines += [f"  {label}: {text}" for text in s.get(key, [])]
    left = [n for n, s in result["sections"].items() if s["status"] not in ("PASS", "SKIPPED")]
    lines.append("INTERACTION_CHECK " + ("PASS" if result["passed"] else "FAIL: " + ", ".join(f"{n} {result['sections'][n]['status']}" for n in left)))
    return "\n".join(lines)


# ---- self-test --------------------------------------------------------------------------------------------------

def self_test() -> int:
    import copy
    import contextlib
    import io
    import tempfile
    failures = []

    def status(report, section, skips=None, **thresholds):
        return judge(report, skips, thresholds)["sections"][section]

    def case(name, change, section, want, text=None):
        report = copy.deepcopy(EXAMPLE)
        change(report)
        s = status(report, section)
        said = " | ".join(s.get("fails", []) + s.get("insufficient", []) + s.get("warnings", []) + s.get("notes", []))
        if s["status"] != want or (text and text not in said):
            failures.append(f"{name}: {s['status']} ({said}), expected {want}" + (f" with {text!r}" if text else ""))

    def refused(name, change, text, skips=None):
        report = copy.deepcopy(EXAMPLE)
        change(report)
        try:
            judge(report, skips)
            failures.append(f"{name}: accepted")
        except ReportError as e:
            if text not in str(e):
                failures.append(f"{name}: refused with {e}")

    if not judge(EXAMPLE)["passed"]:
        failures.append("the example does not pass: " + describe(judge(EXAMPLE)))
    for section in SECTIONS:
        case(f"{section} absent", lambda r, s=section: r.pop(s), section, "NOT CHECKED")
        case(f"{section} empty", lambda r, s=section: r.update({s: []}), section, "NOT CHECKED")
    if judge({k: v for k, v in EXAMPLE.items() if k != "focus"})["passed"]:
        failures.append("a report without a section passed")
    if not judge({k: v for k, v in EXAMPLE.items() if k != "display"}, {"display": "the product has no display"})["passed"]:
        failures.append("a skipped section with a reason did not pass")
    refused("skip of a section that is present", lambda r: None, "has that section", {"display": "x"})
    refused("skip of an unknown section", lambda r: None, "unknown section", {"sound": "x"})

    # display: an overlay registered at the front only; the layout camera alone; content over a nearer part
    case("an overlay left at its front-view place", lambda r: r["display"][1].update(content_box_px=[100, 50, 200, 30]), "display", "FAIL", "leaves the display surface")
    case("content not drawn in the oblique pose", lambda r: r["display"][1].update(content_box_px=None), "display", "FAIL", "not drawn in this pose")
    case("a pattern that stops short of the surface", lambda r: r["display"][0].update(content_box_px=[100, 50, 120, 30]), "display", "FAIL", "short of the surface's edge")
    case("short of the edge behind a knob is not a failure", lambda r: r["display"][1].update(content_box_px=[120.4, 48.3, 140, 43.5]), "display", "PASS")
    case("display from the layout camera alone", lambda r: r["display"].pop(1), "display", "INSUFFICIENT", "layout camera alone")
    case("an orthographic oblique pose is not enough", lambda r: r["display"][1].update(perspective=False), "display", "INSUFFICIENT")
    case("a pose under the oblique limit is not enough", lambda r: r["display"][1].update(off_axis_deg=5), "display", "INSUFFICIENT")
    case("content drawn over a nearer part", lambda r: r["display"][1].update(occluded_px_changed=120), "display", "FAIL", "drawn over")
    case("no occluding part is said", lambda r: r["display"][1].pop("occluded_px"), "display", "PASS", "occlusion NOT CHECKED")
    refused("three corners", lambda r: r["display"][0].update(surface_px=[[0, 0]] * 3), "four [x, y] corners")
    refused("a corner that is not a number", lambda r: r["display"][0]["surface_px"].__setitem__(0, [0, float("nan")]), "finite numbers")
    refused("no content field", lambda r: r["display"][0].pop("content_box_px"), "has no 'content_box_px'")

    # hits
    case("a region left where the front camera put it", lambda r: r["hits"][0].update(points=[["gain", "tone"]] * 6 + [[None, "gain"]] * 6),
         "hits", "FAIL", "the page reaches gain at 0 of the 6")
    case("outline disagreement is a warning", lambda r: r["hits"][0].update(points=[["gain", "gain"]] * 9 + [[None, "gain"]]), "hits", "PASS", "disagree at 10.0%")
    case("the same under the reading aid has no warning", lambda r: r["hits"][0].update(points=[["gain", "gain"]] * 99 + [[None, "gain"]]), "hits", "PASS")
    case("a raycast that reaches nothing", lambda r: r["hits"][0].update(points=[[None, None], ["gain", None]]), "hits", "FAIL", "nothing was compared")
    case("hits from the layout camera alone", lambda r: r["hits"][0].update(perspective=False, off_axis_deg=0), "hits", "INSUFFICIENT")
    refused("no points", lambda r: r["hits"][0].update(points=[]), "points is empty")

    # rotation
    case("a knob that turns the wrong way", lambda r: r["rotation"][0].update(mark_deg=[135, 0, 225]), "rotation", "FAIL", "anticlockwise")
    case("anticlockwise by contract", lambda r: r["rotation"][0].update(mark_deg=[135, 0, 225], clockwise_increases=False), "rotation", "PASS")
    case("a short sweep", lambda r: r["rotation"][0].update(mark_deg=[240, 0, 120]), "rotation", "FAIL", "sweeps 240.0")
    case("a step with no direction", lambda r: r["rotation"][0].update(mark_deg=[0, 180, 0]), "rotation", "FAIL", "no direction")
    case("a lever with three states", lambda r: r["rotation"][0].update(mark_deg=[-20, 0, 20], sweep_deg=40), "rotation", "PASS")
    case("a control that does not move", lambda r: r["rotation"][0].update(mark_deg=[10, 10, 10]), "rotation", "FAIL", "does not move")
    refused("two values only", lambda r: r["rotation"][0].update(mark_deg=[225, 135]), "three values")

    # gestures
    def events(*pairs):
        return [{"event": e, "param": p, "from": "ui"} for e, p in pairs]

    case("a gesture left open by a view change", lambda r: r["gestures"][0].update(events=events(("begin", "gain"), ("set", "gain")), ended_by="view-change"),
         "gestures", "FAIL", "still open at the end (ended by view-change)")
    case("a nested begin", lambda r: r["gestures"][0].update(events=events(("begin", "gain"), ("begin", "gain"), ("end", "gain")), expect={}), "gestures", "FAIL", "inside its own open gesture")
    case("an end without a begin", lambda r: r["gestures"][0].update(events=events(("end", "gain")), expect={}), "gestures", "FAIL", "never began")
    case("a page set outside a gesture", lambda r: r["gestures"][0].update(events=events(("set", "gain")), expect={}), "gestures", "FAIL", "outside a gesture")
    case("a host set outside a gesture is automation", lambda r: r["gestures"][0].update(events=[{"event": "set", "param": "gain", "from": "host"}], expect={}), "gestures", "PASS")
    case("two gestures where one was expected", lambda r: r["gestures"][0].update(events=events(("begin", "gain"), ("end", "gain"), ("begin", "gain"), ("end", "gain"))),
         "gestures", "FAIL", "2 gestures on gain, expected 1")
    case("optional endings never exercised are listed", lambda r: None, "gestures", "PASS", "endings NOT CHECKED: lost-capture, view-change")
    case("release alone is not enough", lambda r: r.update(gestures=r["gestures"][:1]), "gestures", "INSUFFICIENT", "no scenario ends by: cancel, blur, teardown")
    if status({**EXAMPLE, "gestures": EXAMPLE["gestures"][:1]}, "gestures", endings="release")["status"] != "PASS":
        failures.append("--endings release did not accept a report with a release only")
    case("synthetic input is said", lambda r: r["gestures"][0].update(trusted=False), "gestures", "PASS", "no scenario used trusted input")
    refused("an unknown ending", lambda r: r["gestures"][0].update(ended_by="magic"), "ended_by is one of")
    refused("an unknown event", lambda r: r["gestures"][0]["events"][0].update(event="touch"), "needs an event")
    refused("a set that does not say where it comes from", lambda r: r["gestures"][0]["events"][1].pop("from"), "says where it comes from")

    # frames
    case("frames while idle", lambda r: r["frames"][0].update(frames=3), "frames", "FAIL", "while nothing changed")
    case("a declared animation while idle", lambda r: r["frames"][0].update(frames=3, allowed=3), "frames", "PASS")
    case("a change that draws nothing", lambda r: r["frames"][1].update(frames=0), "frames", "FAIL", "drew no frame")
    case("a burst one step behind", lambda r: r["frames"][2].update(final_matches=False), "frames", "FAIL", "no trailing render")
    case("no idle step", lambda r: r["frames"].pop(0), "frames", "INSUFFICIENT", "no idle step")
    refused("a burst without its final state", lambda r: r["frames"][2].pop("final_matches"), "final_matches")
    refused("an unknown kind", lambda r: r["frames"][1].update(kind="draw"), "idle, change or burst")

    # focus and tooltips
    case("no focus indicator in the rotated view", lambda r: r["focus"][0].update(ring_px=None), "focus", "FAIL", "no focus indicator")
    case("a ring left at the front position", lambda r: r["focus"][0].update(ring_px=[200, 38, 34, 34]), "focus", "FAIL", "from the control's box")
    case("a tooltip outside the window", lambda r: r["focus"][0].update(tooltip_px=[700, 76, 60, 18]), "focus", "FAIL", "leaves the window")
    case("a tooltip that takes pointer events", lambda r: r["focus"][0].update(tooltip_hit_testable=True), "focus", "FAIL", "takes pointer events")
    case("a tooltip whose hit testing is not reported", lambda r: r["focus"][0].pop("tooltip_hit_testable"), "focus", "FAIL", "does not say")
    case("focus from the layout camera alone", lambda r: r["focus"][0].update(perspective=False), "focus", "INSUFFICIENT")
    case("no tooltip is not a failure", lambda r: r["focus"][0].update(tooltip_px=None), "focus", "PASS")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "ok.json").write_text(json.dumps(EXAMPLE))
        (tmp / "thin.json").write_text(json.dumps({k: v for k, v in EXAMPLE.items() if k != "rotation"}))
        (tmp / "bad.json").write_text("{not json")
        (tmp / "list.json").write_text("[]")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            codes = [main([str(tmp / "ok.json"), "--json", str(tmp / "r.json")]), main([str(tmp / "thin.json")]),
                     main([str(tmp / "thin.json"), "--skip", "rotation=no rotary control"]), main([str(tmp / "bad.json")]),
                     main([str(tmp / "absent.json")]), main([str(tmp / "list.json")]), main([str(tmp / "thin.json"), "--skip", "rotation"]),
                     main(["--example"])]
        if codes != [0, 1, 0, 2, 2, 2, 2, 0]:
            failures.append(f"exit codes {codes}")
        if "rotation  NOT CHECKED" not in out.getvalue() or "SKIPPED by the caller: no rotary control" not in out.getvalue():
            failures.append("the text report does not name the unchecked or skipped section")
        if json.loads((tmp / "r.json").read_text())["passed"] is not True:
            failures.append("the JSON result")
    for line in failures:
        print("FAIL", line)
    print("interaction_check.py self-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="interaction_check.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", nargs="?", help="the harness's JSON report")
    ap.add_argument("--self-test", action="store_true", help="run the built-in cases and exit")
    ap.add_argument("--example", action="store_true", help="print a small passing report and exit")
    ap.add_argument("--skip", action="append", default=[], metavar="SECTION=REASON", help="a section this product does not have, and why")
    ap.add_argument("--json", help="also write the result here")
    for key, value in DEFAULTS.items():
        ap.add_argument("--" + key.replace("_", "-"), type=float, default=value, help=f"default {value:g}")
    ap.add_argument("--endings", default=REQUIRED_ENDINGS, help=f"endings the gestures section must exercise (default {REQUIRED_ENDINGS})")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.example:
        print(json.dumps(EXAMPLE, indent=1))
        return 0
    if not args.report:
        ap.print_usage(sys.stderr)
        return 2
    try:
        skips = {}
        for item in args.skip:
            name, sep, reason = item.partition("=")
            if not sep or not reason.strip():
                raise ReportError(f"--skip is SECTION=REASON, and the reason is recorded: {item}")
            skips[name] = reason.strip()
        try:
            report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        except OSError as e:
            raise ReportError(f"cannot read {args.report}: {type(e).__name__}") from None
        except ValueError as e:
            raise ReportError(f"{args.report} is not JSON: {e}") from None
        result = judge(report, skips, {**{k: getattr(args, k) for k in DEFAULTS}, "endings": args.endings})
        print(describe(result))
        if args.json:
            Path(args.json).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    except ReportError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: cannot write the result: {type(e).__name__}", file=sys.stderr)
        return 2
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
