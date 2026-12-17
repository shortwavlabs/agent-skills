#!/usr/bin/env python3
"""Judge the numbers a real-time editor's test harness records about interaction: displays, hit regions, rotation
direction, gestures, frames, focus and tooltips.

  interaction_check.py REPORT.json [--expected FILE] [--not-applicable ITEM=REASON ...] [--json OUT.json]
  interaction_check.py --example      print a small report that passes, as a starting point
  interaction_check.py --self-test

The harness (a page script, or the plug-in's own test host) measures; this tool does the arithmetic and refuses to
call a thin report a pass. It renders nothing and never looks at a picture: the owner still judges the look.

REPORT.json holds "expected" and six sections. Screen positions are CSS pixels of the editor window, y down.

  expected  what had to be tested, written from the product's control contract before measuring, not from what the
            harness happened to record:
            {"displays": ["preset"],
             "controls": {"gain": {"param": "gain", "rotary": true, "keyboard": true}, ...}}
            Every declared display, control, rotary and keyboard-adjustable control must be covered below. A section
            the declaration leaves nothing for (no display, no rotary, no keyboard control) is NOT APPLICABLE, and
            the declaration is the recorded reason. Keep it in a file beside the control contract and pass it
            with --expected FILE, so that the harness does not write its own; a report without one is refused.
  display   one entry per display and camera pose:
            {"display": "preset", "pose": "right34", "perspective": true, "off_axis_deg": 38,
             "surface_px": [[x, y] x 4],        the display surface's four corners, projected by the camera in use
             "content_box_px": [x, y, w, h],    measured from the screen: the bounding box of the pixels that differ
                                                between two captures of this pose, one with a test pattern filling
                                                the display and one blank; null when no pixel differs
             "occluded_px": 1200, "occluded_px_changed": 0}   pixels of the surface that a nearer part covers in
                                                this pose, and how many of them are among the differing pixels.
                                                Count only pixels wholly inside the covering part: on its
                                                antialiased edge a pixel shows some of the display and differs.
                                                occluded_px_changed is required whenever occluded_px is positive.
            FAIL when nothing is drawn in a pose, when the content's box leaves the surface's box by more than
            --display-px (content that is not on the surface: an overlay registered in one camera), when it does
            not reach the surface's edges although no part covers the display, or when more than --occlusion-share
            of the covered pixels changed (content drawn over the part in front of it). INSUFFICIENT when no pose
            has a part in front of a display (item: occlusion). Agreement of two boxes does not establish that
            the content is attached to the surface: a flat overlay can match a box. The oblique perspective pose,
            the occlusion count and a person looking at the captures are all still needed.
  hits      one entry per pose: {"pose", "perspective", "off_axis_deg", "points": [[page, ray], ...]}. Each point of
            a grid over the stage gives the control the page's own hit testing returns there and the control whose
            hit proxy a raycast from the same point reaches first; null for none. FAIL when the page reaches less
            than --hit-cover of a control's raycast points in a pose (a region left where another camera put it).
            WARNING when more than --hit-tolerance of the points that hit anything disagree: outlines differ by a
            pixel by construction, so the share is a reading, not a verdict. INSUFFICIENT when a declared control
            is reached by no raycast in an oblique perspective pose.
  rotation  one entry per declared rotary or lever: {"control", "clockwise_increases": true, "sweep_deg": 270,
            "mark_deg": [a0, ..., a1]}: the screen angle of the pointer mark (clockwise from 12 o'clock, from the
            layout camera) at increasing values, at least at 0, 0.5 and 1. clockwise_increases and sweep_deg come
            from the product's panel or manual, never from the exported rotation_sign: that is what is under
            test. FAIL when a step turns the other way, when the total is more than --sweep-deg from sweep_deg,
            or when a step would be 180 degrees or more (sample more values).
  gestures  one entry per scenario: {"scenario", "input": "pointer" | "keyboard" | "host", "trusted": true,
            "ended_by": "release", "expect": {"gain": 1},
            "events": [{"event": "begin" | "set" | "end", "param": "gain", "from": "ui" | "host"}, ...]}.
            The events are the host's own (the processor's parameter listener), in order. trusted says whether the
            input went through the window (true) or was dispatched in the page (false); pointer and keyboard
            scenarios must say. FAIL on a begin inside an open gesture, an end without a begin, a ui set outside a
            gesture, a gesture still open when the scenario ends, or a count of gestures different from expect.
            INSUFFICIENT without: a completed pointer gesture on every declared control's param; for every
            keyboard-adjustable control a keyboard scenario with begin, a ui set and end on its param; a scenario
            in which a gesture began for each ending (items ending:release, ending:cancel, ending:lost-capture,
            ending:blur, ending:view-change, ending:teardown); and one pointer scenario with trusted input in which
            a gesture began. A scenario
            that names an ending but records no gesture shows nothing and is INSUFFICIENT.
  frames    one entry per step: {"step", "kind": "idle" | "change" | "burst", "frames": n}; an idle step also
            "seconds": how long was watched, and a burst (host automation, a preset load) "changes": n and
            "final_matches": true or false. Counts are non-negative integers. FAIL when an idle step drew a frame
            ("allowed": n with "allowed_reason" states an intended animation), a change drew none, or a burst did not end on the
            authoritative state. INSUFFICIENT without at least one step of each kind (item: frames:burst).
  focus     one entry per keyboard-adjustable control and pose, with keyboard focus on it: {"pose", "perspective",
            "off_axis_deg", "control", "control_px": [x, y, w, h], "ring_px": [x, y, w, h] or null,
            "tooltip_px": [x, y, w, h] or null, "tooltip_hit_testable": false, "window": [w, h]}. tooltip_px is
            required: null says the control shows no tooltip and needs "tooltip_absent": "the reason". FAIL when
            there is no focus indicator, when it is more than --focus-px from the control's box, when a tooltip
            leaves the window or takes pointer events.

display, hits and focus need a pose with "perspective": true and off_axis_deg >= --oblique-deg (the angle between
the view direction and the layout camera's), for each display and each control. From the layout camera alone they are INSUFFICIENT:
a page overlay and a region placed for one camera both pass there.

--not-applicable ITEM=REASON records that the product cannot have ITEM: occlusion (nothing can stand in front of a
display in any allowed pose), ending:view-change (no view control), another ending, or frames:burst. The reason is
printed and kept in the JSON. It is for what does not exist, not for what was not tested: trusted input cannot be
declared away, and an item that is not applicable must not also be measured.

Section results: PASS, FAIL, INSUFFICIENT, NOT CHECKED (absent or empty) or NOT APPLICABLE. Verdict: PASS when
every applicable section passed and at least one section was checked; FAIL when a defect was found; INCOMPLETE
when nothing failed but coverage is missing. Exit status: 0 PASS; 1 FAIL or INCOMPLETE; 2 usage or a report that
cannot be read. Thresholds are defaults to start from, not acceptance criteria of a product. A PASS covers the
harness and WebView that produced the numbers, nothing else.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SECTIONS = ("display", "hits", "rotation", "gestures", "frames", "focus")
ENDINGS = ("release", "cancel", "lost-capture", "blur", "view-change", "teardown")
ITEMS = ("occlusion", "frames:burst") + tuple("ending:" + e for e in ENDINGS)
DEFAULTS = dict(display_px=2.0, occlusion_share=0.01, hit_cover=0.5, hit_tolerance=0.02, sweep_deg=3.0, focus_px=4.0, oblique_deg=20.0)
BOXES = ("agreement of boxes alone does not establish that the content is attached to the surface: "
         "look at the oblique and occluded captures as well")


def _drag(param, ending, trusted=False, name=None):
    return {"scenario": name or f"drag {param}, then {ending}", "input": "pointer", "trusted": trusted, "ended_by": ending, "expect": {param: 1},
            "events": [{"event": "begin", "param": param, "from": "ui"}, {"event": "set", "param": param, "from": "ui"},
                       {"event": "end", "param": param, "from": "ui"}]}


EXAMPLE = {
    "expected": {"displays": ["preset"],
                 "controls": {"gain": {"param": "gain", "rotary": True, "keyboard": True},
                              "bypass": {"param": "bypass", "rotary": False, "keyboard": False}}},
    "display": [
        {"display": "preset", "pose": "front", "perspective": False, "off_axis_deg": 0,
         "surface_px": [[100, 50], [300, 50], [300, 80], [100, 80]], "content_box_px": [100, 50, 200, 30], "occluded_px": 0},
        {"display": "preset", "pose": "right34", "perspective": True, "off_axis_deg": 38,
         "surface_px": [[120, 60], [290, 48], [292, 76], [121, 92]], "content_box_px": [120.4, 48.3, 171.3, 43.5],
         "occluded_px": 400, "occluded_px_changed": 0}],
    "hits": [{"pose": "right34", "perspective": True, "off_axis_deg": 38,
              "points": [["gain", "gain"], ["gain", "gain"], [None, None], ["bypass", "bypass"], ["bypass", "bypass"]]}],
    "rotation": [{"control": "gain", "clockwise_increases": True, "sweep_deg": 270, "mark_deg": [225, 0, 135]}],
    "gestures": [_drag("gain", e, trusted=e == "release") for e in ENDINGS] + [
        _drag("bypass", "release", name="click bypass"),
        {**_drag("gain", None, trusted=True, name="arrow key on gain"), "input": "keyboard"}],
    "frames": [{"step": "after a drag", "kind": "idle", "seconds": 3, "frames": 0}, {"step": "a view chosen", "kind": "change", "frames": 1},
               {"step": "3 s of automation", "kind": "burst", "changes": 600, "frames": 80, "final_matches": True}],
    "focus": [{"pose": "right34", "perspective": True, "off_axis_deg": 38, "control": "gain", "control_px": [40, 40, 30, 30],
               "ring_px": [38, 38, 34, 34], "tooltip_px": [30, 76, 60, 18], "tooltip_hit_testable": False, "window": [720, 480]}],
}
EXAMPLE["gestures"][-1].pop("ended_by")


class ReportError(ValueError):
    """The report cannot be judged as written; the message names the entry and the field."""


def need(entry: dict, section: str, index, *fields) -> None:
    if not isinstance(entry, dict):
        raise ReportError(f"{section}[{index}] is not an object")
    for f in fields:
        if f not in entry:
            raise ReportError(f"{section}[{index}] has no {f!r}")


def numbers(value, n: int, what: str) -> list:
    if not isinstance(value, list) or len(value) != n or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value):
        raise ReportError(f"{what} must be {n} finite numbers")
    return value


def count(value, what: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ReportError(f"{what} must be a non-negative integer, not {value!r}")
    return value


def flag(value, what: str) -> bool:
    if not isinstance(value, bool):
        raise ReportError(f"{what} must be true or false, as measured, not {value!r}")
    return value


def is_oblique(e: dict, limit: float) -> bool:
    angle = e.get("off_axis_deg")
    if angle is not None and (isinstance(angle, bool) or not isinstance(angle, (int, float)) or not math.isfinite(angle) or not 0 <= angle <= 180):
        raise ReportError(f"off_axis_deg must be an angle from 0 to 180 degrees, not {angle!r}")
    return e.get("perspective") is True and angle is not None and angle >= limit


def thin(limit: float, what: str = "") -> str:
    return (f"{what}no pose is a perspective view at least {limit:g} degrees off the layout camera: "
            "from the layout camera alone an overlay or a region placed for that camera passes")


def expectation(report: dict) -> dict:
    """The declared coverage, checked for shape: {displays: [names], controls: {name: {param, rotary, keyboard}}}."""
    if "expected" not in report:
        raise ReportError('the report has no "expected": declare the displays and controls from the product\'s control contract '
                          "(see --example), so that the measurements do not define what had to be tested")
    x = report["expected"]
    need(x, "expected", "", "displays", "controls")
    if not isinstance(x["displays"], list) or not all(isinstance(d, str) and d for d in x["displays"]) or len(set(x["displays"])) != len(x["displays"]):
        raise ReportError("expected.displays is a list of distinct display names (empty when the product has none)")
    if not isinstance(x["controls"], dict):
        raise ReportError("expected.controls maps each control to {param, rotary, keyboard}")
    for name, c in x["controls"].items():
        need(c, "expected.controls", name, "param", "rotary", "keyboard")
        if not isinstance(c["param"], str) or not c["param"]:
            raise ReportError(f"expected.controls[{name}].param names the host parameter")
        flag(c["rotary"], f"expected.controls[{name}].rotary")
        flag(c["keyboard"], f"expected.controls[{name}].keyboard")
    return x


def check_display(entries, t, x, na):
    fails, lacking, covered, seen = [], [], 0, {}
    for i, e in enumerate(entries):
        need(e, "display", i, "display", "pose", "surface_px", "content_box_px", "occluded_px")
        if e["display"] not in x["displays"]:
            raise ReportError(f"display[{i}] names {e['display']!r}, which expected.displays does not declare")
        seen.setdefault(e["display"], []).append(e)
        where = f"{e['display']}, {e['pose']}"
        if not isinstance(e["surface_px"], list) or len(e["surface_px"]) != 4:
            raise ReportError(f"display[{i}].surface_px must be four [x, y] corners")
        xs, ys = zip(*(numbers(c, 2, f"display[{i}].surface_px corner") for c in e["surface_px"]))
        occluded = count(e["occluded_px"], f"display[{i}].occluded_px")
        if e["content_box_px"] is None:
            fails.append(f"{where}: no pixel changes with the display's content: it is not drawn in this pose")
        else:
            bx, by, w, h = numbers(e["content_box_px"], 4, f"display[{i}].content_box_px")
            out = max(min(xs) - bx, min(ys) - by, bx + w - max(xs), by + h - max(ys))
            short = max(bx - min(xs), by - min(ys), max(xs) - bx - w, max(ys) - by - h)
            if out > t["display_px"]:
                fails.append(f"{where}: the content leaves the display surface by {out:.1f} px (limit {t['display_px']:g}): it is not drawn on it")
            elif short > t["display_px"] and not occluded:
                fails.append(f"{where}: the test pattern stops {short:.1f} px short of the surface's edge and nothing covers the display")
        if occluded:
            need(e, "display", i, "occluded_px_changed")
            changed = count(e["occluded_px_changed"], f"display[{i}].occluded_px_changed")
            if changed > occluded:
                raise ReportError(f"display[{i}].occluded_px_changed is larger than occluded_px")
            covered += 1
            if changed / occluded > t["occlusion_share"]:
                fails.append(f"{where}: {changed / occluded:.1%} of the pixels a nearer part covers changed with the content: it is drawn over that part")
    for d in x["displays"]:
        if d not in seen:
            lacking.append(f"{d}: declared, and no pose was measured")
        elif not any(is_oblique(e, t["oblique_deg"]) for e in seen[d]):
            lacking.append(thin(t["oblique_deg"], f"{d}: "))
    if covered and "occlusion" in na:
        raise ReportError("--not-applicable occlusion: the report measures a covered display. Remove one of the two")
    if not covered and "occlusion" not in na:
        lacking.append("occlusion: no pose has a part in front of a display, so content drawn over a nearer part would pass. "
                       "Add such a pose, or record --not-applicable occlusion=REASON if none can exist")
    return fails, lacking, [], [BOXES]


def check_hits(entries, t, x, na):
    fails, warnings, reached = [], [], set()
    for i, e in enumerate(entries):
        need(e, "hits", i, "pose", "points")
        if not isinstance(e["points"], list) or not e["points"]:
            raise ReportError(f"hits[{i}].points is empty")
        ray, both, hit, disagree = {}, {}, 0, 0
        for p in e["points"]:
            if not isinstance(p, list) or len(p) != 2:
                raise ReportError(f"hits[{i}].points holds [page, ray] pairs")
            page, r = p
            for name in p:
                if name is not None and name not in x["controls"]:
                    raise ReportError(f"hits[{i}] names {name!r}, which expected.controls does not declare")
            if page is None and r is None:
                continue
            hit += 1
            disagree += page != r
            if r is not None:
                ray[r] = ray.get(r, 0) + 1
                both[r] = both.get(r, 0) + (page == r)
        if not ray:
            fails.append(f"{e['pose']}: the raycast reached no control at any point: nothing was compared")
        if is_oblique(e, t["oblique_deg"]):
            reached |= set(ray)
        for control, n in sorted(ray.items()):
            if both[control] < t["hit_cover"] * n:
                fails.append(f"{e['pose']}: the page reaches {control} at {both[control]} of the {n} points where its proxy is hit")
        if hit and disagree / hit > t["hit_tolerance"]:
            warnings.append(f"{e['pose']}: page and raycast disagree at {disagree / hit:.1%} of {hit} points (reading aid {t['hit_tolerance']:.0%})")
    lacking = [] if any(is_oblique(e, t["oblique_deg"]) for e in entries) else [thin(t["oblique_deg"])]
    missing = sorted(set(x["controls"]) - reached)
    if missing and not lacking:
        lacking.append(f"no raycast reaches in an oblique perspective pose: {', '.join(missing)}. Their regions were not compared")
    return fails, lacking, warnings, []


def check_rotation(entries, t, x, na):
    fails, seen = [], set()
    rotaries = {n for n, c in x["controls"].items() if c["rotary"]}
    for i, e in enumerate(entries):
        need(e, "rotation", i, "control", "clockwise_increases", "mark_deg")
        if e["control"] not in rotaries:
            raise ReportError(f"rotation[{i}] names {e['control']!r}, which expected.controls does not declare as rotary")
        seen.add(e["control"])
        flag(e["clockwise_increases"], f"rotation[{i}].clockwise_increases")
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
        elif "sweep_deg" in e and abs(sum(steps) * sign - numbers([e["sweep_deg"]], 1, f"rotation[{i}].sweep_deg")[0]) > t["sweep_deg"]:
            fails.append(f"{e['control']}: sweeps {sum(steps) * sign:.1f} degrees on screen, expected {e['sweep_deg']:g}")
    missing = sorted(rotaries - seen)
    return fails, [f"declared rotary, and no direction was measured: {', '.join(missing)}"] if missing else [], [], []


def check_gestures(entries, t, x, na):
    fails, lacking, endings, trusted, done = [], [], set(), False, {"pointer": set(), "keyboard": set()}
    params = {c["param"] for c in x["controls"].values()}
    for i, e in enumerate(entries):
        need(e, "gestures", i, "scenario", "input", "events")
        name = e["scenario"]
        if e["input"] not in ("pointer", "keyboard", "host"):
            raise ReportError(f"gestures[{i}].input is pointer, keyboard or host")
        if e["input"] != "host":
            need(e, "gestures", i, "trusted")
            flag(e["trusted"], f"gestures[{i}].trusted")
        if e.get("ended_by") is not None and e["ended_by"] not in ENDINGS:
            raise ReportError(f"gestures[{i}].ended_by is one of: {', '.join(ENDINGS)}")
        if not isinstance(e["events"], list):
            raise ReportError(f"gestures[{i}].events must be a list")
        if not isinstance(e.get("expect", {}), dict):
            raise ReportError(f"gestures[{i}].expect maps a param to a number of gestures")
        opened, begun, set_inside = set(), {}, set()
        for j, ev in enumerate(e["events"]):
            if not isinstance(ev, dict) or ev.get("event") not in ("begin", "set", "end") or "param" not in ev:
                raise ReportError(f"gestures[{i}].events[{j}] needs an event (begin, set, end) and a param")
            if ev["event"] == "set" and ev.get("from") not in ("ui", "host"):
                raise ReportError(f"gestures[{i}].events[{j}]: a set says where it comes from, \"from\": \"ui\" or \"host\"")
            p = ev["param"]
            if p not in params:
                raise ReportError(f"gestures[{i}].events[{j}] names the param {p!r}, which no control of expected.controls has")
            if ev["event"] == "begin":
                if p in opened:
                    fails.append(f"{name}: {p} begins a gesture inside its own open gesture")
                opened.add(p)
                begun[p] = begun.get(p, 0) + 1
            elif ev["event"] == "end":
                if p not in opened:
                    fails.append(f"{name}: {p} ends a gesture that never began")
                elif e["input"] in done and (e["input"] == "pointer" or p in set_inside):
                    done[e["input"]].add(p)
                opened.discard(p)
            elif ev["from"] == "ui":
                if p not in opened:
                    fails.append(f"{name}: {p} is set from the page outside a gesture")
                set_inside.add(p)
        for p in sorted(opened):
            fails.append(f"{name}: the gesture on {p} is still open at the end" + (f" (ended by {e['ended_by']})" if e.get("ended_by") else ""))
        for p, n in sorted(e.get("expect", {}).items()):
            if begun.get(p, 0) != count(n, f"gestures[{i}].expect[{p}]"):
                fails.append(f"{name}: {begun.get(p, 0)} gestures on {p}, expected {n}")
        trusted = trusted or (e["input"] == "pointer" and e.get("trusted") is True and bool(begun))
        if e.get("ended_by") is not None:
            if begun:
                endings.add(e["ended_by"])
            else:
                lacking.append(f"{name}: no gesture began, so it shows nothing about an ending by {e['ended_by']}")
    for ending in ENDINGS:
        item = "ending:" + ending
        if ending in endings and item in na:
            raise ReportError(f"--not-applicable {item}: the report has such a scenario. Remove one of the two")
        if ending not in endings and item not in na:
            lacking.append(f"{item}: no scenario in which a gesture began ends this way")
    missing = sorted(params - done["pointer"])
    if missing:
        lacking.append(f"no completed pointer gesture on: {', '.join(missing)}")
    missing = sorted({c["param"] for c in x["controls"].values() if c["keyboard"]} - done["keyboard"])
    if missing:
        lacking.append(f"keyboard-adjustable, and no keyboard scenario with begin, a set and end on: {', '.join(missing)}")
    if not trusted:
        lacking.append("trusted input: no pointer scenario in which a gesture began went through the window. Events dispatched in the page "
                       "may capture no pointer, so capture and drags leaving the window were not exercised")
    return fails, lacking, [], []


def check_frames(entries, t, x, na):
    fails, notes, kinds = [], [], set()
    for i, e in enumerate(entries):
        need(e, "frames", i, "step", "kind", "frames")
        frames = count(e["frames"], f"frames[{i}].frames")
        kinds.add(e["kind"])
        if e["kind"] == "idle":
            need(e, "frames", i, "seconds")
            if numbers([e["seconds"]], 1, f"frames[{i}].seconds")[0] <= 0:
                raise ReportError(f"frames[{i}].seconds must be positive: an idle step of no duration measures nothing")
            allowed = count(e.get("allowed", 0), f"frames[{i}].allowed")
            if allowed:
                if not isinstance(e.get("allowed_reason"), str) or not e["allowed_reason"].strip():
                    raise ReportError(f"frames[{i}].allowed lets an idle editor draw: say which intended animation in \"allowed_reason\"")
                notes.append(f"{e['step']}: up to {allowed} frames while idle, as recorded: {e['allowed_reason'].strip()}")
            if frames > allowed:
                fails.append(f"{e['step']}: {frames} frames drawn in {e['seconds']:g} s while nothing changed")
        elif e["kind"] == "change":
            if frames < 1:
                fails.append(f"{e['step']}: a visible change drew no frame")
        elif e["kind"] == "burst":
            need(e, "frames", i, "changes", "final_matches")
            if count(e["changes"], f"frames[{i}].changes") < 1:
                raise ReportError(f"frames[{i}].changes must be at least 1: a burst of no change measures nothing")
            if frames < 1 or not flag(e["final_matches"], f"frames[{i}].final_matches"):
                fails.append(f"{e['step']}: the picture does not end on the authoritative state (frames {frames}, final_matches {e['final_matches']!r}): no trailing render")
        else:
            raise ReportError(f"frames[{i}].kind is idle, change or burst")
    if "burst" in kinds and "frames:burst" in na:
        raise ReportError("--not-applicable frames:burst: the report has a burst step. Remove one of the two")
    said = dict(idle="idle: whether the editor stops drawing was not measured", change="change: whether a visible change draws was not measured",
                burst="frames:burst: whether a burst of host changes ends on the final state was not measured")
    return fails, [said[k] for k in ("idle", "change", "burst") if k not in kinds and not (k == "burst" and "frames:burst" in na)], [], notes


def check_focus(entries, t, x, na):
    fails, notes, seen, oblique = [], [], set(), set()
    keyboard = {n for n, c in x["controls"].items() if c["keyboard"]}
    for i, e in enumerate(entries):
        need(e, "focus", i, "pose", "control", "control_px", "ring_px", "tooltip_px")
        if e["control"] not in keyboard:
            raise ReportError(f"focus[{i}] names {e['control']!r}, which expected.controls does not declare as keyboard-adjustable")
        seen.add(e["control"])
        if is_oblique(e, t["oblique_deg"]):
            oblique.add(e["control"])
        where = f"{e['pose']}, {e['control']}"
        box = numbers(e["control_px"], 4, f"focus[{i}].control_px")
        if e["ring_px"] is None:
            fails.append(f"{where}: no focus indicator is drawn")
        else:
            ring = numbers(e["ring_px"], 4, f"focus[{i}].ring_px")
            gap = max(abs(ring[0] - box[0]), abs(ring[1] - box[1]), abs(ring[0] + ring[2] - box[0] - box[2]), abs(ring[1] + ring[3] - box[1] - box[3]))
            if gap > t["focus_px"]:
                fails.append(f"{where}: the focus indicator is {gap:.0f} px from the control's box (limit {t['focus_px']:g})")
        if e["tooltip_px"] is None:
            if not isinstance(e.get("tooltip_absent"), str) or not e["tooltip_absent"].strip():
                raise ReportError(f"focus[{i}].tooltip_px is null: say why the control shows no tooltip in \"tooltip_absent\", or measure it")
            notes.append(f"{where}: no tooltip, as recorded: {e['tooltip_absent'].strip()}")
        else:
            need(e, "focus", i, "tooltip_hit_testable", "window")
            tip, window = numbers(e["tooltip_px"], 4, f"focus[{i}].tooltip_px"), numbers(e["window"], 2, f"focus[{i}].window")
            if tip[0] < 0 or tip[1] < 0 or tip[0] + tip[2] > window[0] or tip[1] + tip[3] > window[1]:
                fails.append(f"{where}: the tooltip leaves the window")
            if flag(e["tooltip_hit_testable"], f"focus[{i}].tooltip_hit_testable"):
                fails.append(f"{where}: the tooltip takes pointer events: it can cover the control it names")
    lacking = [thin(t["oblique_deg"], f"{c}: ") for c in sorted(seen - oblique)]
    missing = sorted(keyboard - seen)
    if missing:
        lacking.append(f"keyboard-adjustable, and focus was not measured on: {', '.join(missing)}")
    return fails, lacking, [], notes


CHECKS = dict(display=check_display, hits=check_hits, rotation=check_rotation, gestures=check_gestures, frames=check_frames, focus=check_focus)
OWNER = dict(occlusion="display", **{"frames:burst": "frames"}, **{"ending:" + e: "gestures" for e in ENDINGS})


def judge(report: dict, not_applicable: dict = None, thresholds: dict = None, expected: dict = None) -> dict:
    """{sections: {name: {status, fails, insufficient, warnings, notes}}, exceptions, verdict, passed}. Pure."""
    if not isinstance(report, dict):
        raise ReportError("the report is not a JSON object")
    if expected is not None:
        if "expected" in report and report["expected"] != expected:
            raise ReportError("--expected and the report's own \"expected\" differ: the harness measured against another declaration")
        report = {**report, "expected": expected}
    t, na = {**DEFAULTS, **(thresholds or {})}, not_applicable or {}
    for item in na:
        if item not in ITEMS:
            raise ReportError(f"--not-applicable names {item!r}; the items are: {', '.join(ITEMS)}. What was simply not tested stays INCOMPLETE")
    x = expectation(report)
    controls = x["controls"].values()
    absent = dict(display=None if x["displays"] else "expected declares no display",
                  hits=None if x["controls"] else "expected declares no control",
                  rotation=None if any(c["rotary"] for c in controls) else "expected declares no rotary control",
                  gestures=None if x["controls"] else "expected declares no control",
                  frames=None if x["controls"] or x["displays"] else "expected declares nothing that draws",
                  focus=None if any(c["keyboard"] for c in controls) else "expected declares no keyboard-adjustable control")
    sections, exceptions = {}, [f"{item}: not applicable, as recorded: {reason}" for item, reason in na.items()]
    for name in SECTIONS:
        entries = report.get(name)
        if absent[name]:
            if entries:
                raise ReportError(f"the report has a {name} section, and {absent[name]}. Correct one of the two")
            if any(OWNER[item] == name for item in na):
                raise ReportError(f"--not-applicable names an item of {name}, and {absent[name]}")
            sections[name] = dict(status="NOT APPLICABLE", reason=absent[name])
            exceptions.append(f"{name}: not applicable: {absent[name]}")
        elif not entries:
            sections[name] = dict(status="NOT CHECKED")
        else:
            if not isinstance(entries, list):
                raise ReportError(f"{name} must be a list of entries")
            fails, insufficient, warnings, notes = CHECKS[name](entries, t, x, na)
            sections[name] = dict(status="FAIL" if fails else "INSUFFICIENT" if insufficient else "PASS", entries=len(entries),
                                  fails=fails, insufficient=insufficient, warnings=warnings, notes=notes)
            exceptions += [f"{name}: {n}" for n in notes if ", as recorded: " in n]
    states = [s["status"] for s in sections.values()]
    verdict = ("FAIL" if "FAIL" in states else
               "INCOMPLETE" if "INSUFFICIENT" in states or "NOT CHECKED" in states or "PASS" not in states else "PASS")
    return dict(tool="interaction_check.py", thresholds=t, expected=x, sections=sections, exceptions=exceptions,
                verdict=verdict, passed=verdict == "PASS")


def describe(result: dict) -> str:
    lines = []
    for name, s in result["sections"].items():
        lines.append(f"{name:9s} {s['status']}" + (f": {s['reason']}" if "reason" in s else f" ({s['entries']} entries)" if "entries" in s else ""))
        for key, label in (("fails", "FAIL"), ("insufficient", "INSUFFICIENT"), ("warnings", "WARNING"), ("notes", "note")):
            lines += [f"  {label}: {text}" for text in s.get(key, [])]
    lines += [f"exception: {text}" for text in result["exceptions"]]
    left = [f"{n} {s['status']}" for n, s in result["sections"].items() if s["status"] not in ("PASS", "NOT APPLICABLE")]
    lines.append("INTERACTION_CHECK " + result["verdict"] + (": " + ", ".join(left) if left else ": nothing was checked" if not result["passed"] else
                                                               f" with {len(result['exceptions'])} recorded exceptions" if result["exceptions"] else ""))
    return "\n".join(lines)


# ---- self-test --------------------------------------------------------------------------------------------------

def self_test() -> int:
    import copy
    import contextlib
    import io
    import tempfile
    failures = []

    def changed(change):
        report = copy.deepcopy(EXAMPLE)
        change(report)
        return report

    def case(name, change, section, want, text=None, na=None, verdict=None):
        result = judge(changed(change), na)
        s = result["sections"][section]
        said = " | ".join(s.get("fails", []) + s.get("insufficient", []) + s.get("warnings", []) + s.get("notes", []))
        if s["status"] != want or (text and text not in said):
            failures.append(f"{name}: {s['status']} ({said}), expected {want}" + (f" with {text!r}" if text else ""))
        want_verdict = verdict or {"PASS": None, "FAIL": "FAIL"}.get(want, "INCOMPLETE")
        if want_verdict and result["verdict"] != want_verdict:
            failures.append(f"{name}: verdict {result['verdict']}, expected {want_verdict}")
        if result["passed"] != (result["verdict"] == "PASS"):
            failures.append(f"{name}: passed disagrees with the verdict")

    def refused(name, change, text, na=None):
        try:
            judge(changed(change), na)
            failures.append(f"{name}: accepted")
        except ReportError as e:
            if text not in str(e):
                failures.append(f"{name}: refused with {e}")

    def events(*pairs):
        return [{"event": e, "param": p, "from": "ui"} for e, p in pairs]

    def gesture(r, i=0):
        return r["gestures"][i]

    whole = judge(EXAMPLE)
    if whole["verdict"] != "PASS" or whole["exceptions"]:
        failures.append("the example does not pass cleanly: " + describe(whole))
    for section in SECTIONS:
        case(f"{section} absent", lambda r, s=section: r.pop(s), section, "NOT CHECKED")
        case(f"{section} empty", lambda r, s=section: r.update({s: []}), section, "NOT CHECKED")

    # the declaration decides what had to be tested; the observations do not
    refused("no declaration", lambda r: r.pop("expected"), 'no "expected"')
    refused("a declaration without controls", lambda r: r["expected"].pop("controls"), "has no 'controls'")
    refused("a control whose keyboard use is not said", lambda r: r["expected"]["controls"]["gain"].pop("keyboard"), "has no 'keyboard'")
    refused("a control whose rotary flag is a word", lambda r: r["expected"]["controls"]["gain"].update(rotary="yes"), "true or false")
    refused("a display named twice", lambda r: r["expected"].update(displays=["preset", "preset"]), "distinct display names")
    case("a second declared display never measured", lambda r: r["expected"]["displays"].append("meter"), "display", "INSUFFICIENT", "meter: declared, and no pose was measured")
    case("a second display measured from the front only",
         lambda r: (r["expected"]["displays"].append("meter"), r["display"].append({**r["display"][0], "display": "meter"})), "display", "INSUFFICIENT", "meter: no pose is a perspective")
    case("a declared control no raycast reaches", lambda r: r["expected"]["controls"].update(tone={"param": "tone", "rotary": False, "keyboard": False}),
         "hits", "INSUFFICIENT", "no raycast reaches in an oblique perspective pose: tone")
    case("a declared rotary without a direction test", lambda r: r["expected"]["controls"]["bypass"].update(rotary=True), "rotation", "INSUFFICIENT", "no direction was measured: bypass")
    case("a keyboard control without a keyboard scenario", lambda r: r["expected"]["controls"]["bypass"].update(keyboard=True),
         "gestures", "INSUFFICIENT", "no keyboard scenario with begin, a set and end on: bypass")
    case("a keyboard control whose focus was not measured", lambda r: r["expected"]["controls"]["bypass"].update(keyboard=True), "focus", "INSUFFICIENT", "focus was not measured on: bypass")
    case("a control never operated by pointer", lambda r: r["gestures"].pop(6), "gestures", "INSUFFICIENT", "no completed pointer gesture on: bypass")
    case("a keyboard scenario that sets nothing", lambda r: gesture(r, 7).update(events=events(("begin", "gain"), ("end", "gain"))),
         "gestures", "INSUFFICIENT", "no keyboard scenario with begin, a set and end on: gain")
    case("a keyboard scenario removed", lambda r: r["gestures"].pop(7), "gestures", "INSUFFICIENT", "keyboard-adjustable")
    for angle in (float("inf"), float("nan"), 1000, -1, "38"):          # an infinite angle is not an oblique pose
        refused(f"an off-axis angle of {angle}", lambda r, angle=angle: r["display"][0].update(perspective=True, off_axis_deg=angle), "off_axis_deg must be an angle")
        refused(f"a hit pose at {angle}", lambda r, angle=angle: r["hits"][0].update(off_axis_deg=angle), "off_axis_deg must be an angle")
        refused(f"a focus pose at {angle}", lambda r, angle=angle: r["focus"][0].update(off_axis_deg=angle), "off_axis_deg must be an angle")
    refused("a display the declaration does not have", lambda r: r["display"][0].update(display="tuner"), "expected.displays does not declare")
    refused("a hit on an undeclared control", lambda r: r["hits"][0]["points"].append(["tone", "tone"]), "expected.controls does not declare")
    refused("a rotation test of a control that is not rotary", lambda r: r["rotation"][0].update(control="bypass"), "does not declare as rotary")
    refused("an event on an undeclared param", lambda r: gesture(r)["events"][0].update(param="tone"), "which no control of expected.controls has")
    refused("focus on a control that is not keyboard-adjustable", lambda r: r["focus"][0].update(control="bypass"), "keyboard-adjustable")

    # nothing checked is never a pass; what the declaration leaves out is not applicable, and said
    nothing = judge({"expected": {"displays": [], "controls": {}}})
    if nothing["passed"] or nothing["verdict"] != "INCOMPLETE" or "nothing was checked" not in describe(nothing):
        failures.append("a report that checks nothing: " + describe(nothing))
    if judge({"expected": EXAMPLE["expected"]})["verdict"] != "INCOMPLETE":
        failures.append("a declaration with no measurement is not INCOMPLETE")

    def no_display(r):
        r["expected"]["displays"] = []
        r.pop("display")
    case("a product without a display", no_display, "display", "NOT APPLICABLE", verdict="PASS")
    if "display: not applicable: expected declares no display" not in judge(changed(no_display))["exceptions"]:
        failures.append("a section not applicable by declaration is not listed as an exception")
    refused("a display section although none is declared", lambda r: r["expected"].update(displays=[]), "expected declares no display")
    refused("an occlusion exception for a product without a display", no_display, "names an item of display", {"occlusion": "x"})

    def no_keyboard(r):
        r["expected"]["controls"]["gain"]["keyboard"] = False
        r.pop("focus")
        r["gestures"].pop(7)
    case("a product without keyboard-adjustable controls", no_keyboard, "focus", "NOT APPLICABLE", verdict="PASS")
    refused("an unknown item", lambda r: None, "the items are", {"sound": "x"})
    refused("trusted input cannot be declared away", lambda r: None, "the items are", {"trusted-input": "the harness cannot"})
    refused("a whole section cannot be declared away", lambda r: None, "the items are", {"gestures": "x"})

    # display
    case("an overlay left at its front-view place", lambda r: r["display"][1].update(content_box_px=[100, 50, 200, 30]), "display", "FAIL", "leaves the display surface")
    case("content not drawn in the oblique pose", lambda r: r["display"][1].update(content_box_px=None), "display", "FAIL", "not drawn in this pose")
    case("a pattern that stops short of the surface", lambda r: r["display"][0].update(content_box_px=[100, 50, 120, 30]), "display", "FAIL", "short of the surface's edge")
    case("short of the edge behind a knob is not a failure", lambda r: r["display"][1].update(content_box_px=[120.4, 48.3, 140, 43.5]), "display", "PASS")
    case("display from the layout camera alone", lambda r: r["display"].pop(1), "display", "INSUFFICIENT", "layout camera alone")
    case("an orthographic oblique pose is not enough", lambda r: r["display"][1].update(perspective=False), "display", "INSUFFICIENT")
    case("a pose under the oblique limit is not enough", lambda r: r["display"][1].update(off_axis_deg=5), "display", "INSUFFICIENT")
    case("content drawn over a nearer part", lambda r: r["display"][1].update(occluded_px_changed=120), "display", "FAIL", "drawn over")
    case("a passing display still says what boxes cannot show", lambda r: None, "display", "PASS", "does not establish that the content is attached")
    case("occlusion never measured is not a pass", lambda r: r["display"][1].update(occluded_px=0), "display", "INSUFFICIENT", "occlusion: no pose has a part in front")
    case("occlusion that cannot exist, with its reason", lambda r: r["display"][1].update(occluded_px=0), "display", "PASS", na={"occlusion": "the display is the nearest part"})
    if "occlusion: not applicable, as recorded: the display is the nearest part" not in describe(judge(changed(lambda r: r["display"][1].update(occluded_px=0)), {"occlusion": "the display is the nearest part"})):
        failures.append("a recorded exception is not printed")
    refused("occlusion not applicable and measured", lambda r: None, "measures a covered display", {"occlusion": "x"})
    refused("a covered display whose covered pixels were not compared", lambda r: r["display"][1].pop("occluded_px_changed"), "has no 'occluded_px_changed'")
    refused("the cover not stated", lambda r: r["display"][0].pop("occluded_px"), "has no 'occluded_px'")
    refused("more changed pixels than covered ones", lambda r: r["display"][1].update(occluded_px_changed=401), "larger than occluded_px")
    refused("a negative cover", lambda r: r["display"][1].update(occluded_px=-4), "non-negative integer")
    refused("three corners", lambda r: r["display"][0].update(surface_px=[[0, 0]] * 3), "four [x, y] corners")
    refused("a corner that is not a number", lambda r: r["display"][0]["surface_px"].__setitem__(0, [0, float("nan")]), "finite numbers")
    refused("no content field", lambda r: r["display"][0].pop("content_box_px"), "has no 'content_box_px'")

    # hits
    case("a region left where the front camera put it", lambda r: r["hits"][0].update(points=[["gain", "bypass"]] * 6 + [[None, "gain"]] * 6),
         "hits", "FAIL", "the page reaches gain at 0 of the 6")
    both = [["bypass", "bypass"]]
    case("outline disagreement is a warning", lambda r: r["hits"][0].update(points=[["gain", "gain"]] * 8 + [[None, "gain"]] + both), "hits", "PASS", "disagree at 10.0%")
    case("the same under the reading aid has no warning", lambda r: r["hits"][0].update(points=[["gain", "gain"]] * 98 + [[None, "gain"]] + both), "hits", "PASS")
    case("a raycast that reaches nothing", lambda r: r["hits"][0].update(points=[[None, None], ["gain", None]]), "hits", "FAIL", "nothing was compared")
    case("hits from the layout camera alone", lambda r: r["hits"][0].update(perspective=False, off_axis_deg=0), "hits", "INSUFFICIENT", "layout camera alone")
    refused("no points", lambda r: r["hits"][0].update(points=[]), "points is empty")

    # rotation
    case("a knob that turns the wrong way", lambda r: r["rotation"][0].update(mark_deg=[135, 0, 225]), "rotation", "FAIL", "anticlockwise")
    case("anticlockwise by contract", lambda r: r["rotation"][0].update(mark_deg=[135, 0, 225], clockwise_increases=False), "rotation", "PASS")
    case("a short sweep", lambda r: r["rotation"][0].update(mark_deg=[240, 0, 120]), "rotation", "FAIL", "sweeps 240.0")
    case("a step with no direction", lambda r: r["rotation"][0].update(mark_deg=[0, 180, 0]), "rotation", "FAIL", "no direction")
    case("a lever with three states", lambda r: r["rotation"][0].update(mark_deg=[-20, 0, 20], sweep_deg=40), "rotation", "PASS")
    case("a control that does not move", lambda r: r["rotation"][0].update(mark_deg=[10, 10, 10]), "rotation", "FAIL", "does not move")
    refused("two values only", lambda r: r["rotation"][0].update(mark_deg=[225, 135]), "three values")
    refused("a direction that is not stated", lambda r: r["rotation"][0].update(clockwise_increases=None), "true or false")

    # gestures
    case("a gesture left open by a view change", lambda r: gesture(r, 4).update(events=events(("begin", "gain"), ("set", "gain"))),
         "gestures", "FAIL", "still open at the end (ended by view-change)")
    case("a nested begin", lambda r: gesture(r).update(events=events(("begin", "gain"), ("begin", "gain"), ("end", "gain")), expect={}), "gestures", "FAIL", "inside its own open gesture")
    case("an end without a begin", lambda r: gesture(r).update(events=events(("end", "gain")), expect={}), "gestures", "FAIL", "never began")
    case("a page set outside a gesture", lambda r: gesture(r).update(events=events(("set", "gain")), expect={}), "gestures", "FAIL", "outside a gesture")
    case("a host set outside a gesture is automation",
         lambda r: r["gestures"].append({"scenario": "automation", "input": "host", "events": [{"event": "set", "param": "gain", "from": "host"}], "expect": {"gain": 0}}), "gestures", "PASS")
    case("two gestures where one was expected", lambda r: gesture(r).update(events=events(("begin", "gain"), ("end", "gain"), ("begin", "gain"), ("end", "gain"))),
         "gestures", "FAIL", "2 gestures on gain, expected 1")
    def only(r, i):      # the click on bypass also ends by release: leave one scenario per ending
        r["gestures"][6].pop("ended_by")
        return gesture(r, i)

    for i, ending in enumerate(ENDINGS):
        case(f"an empty history does not show an ending by {ending}", lambda r, i=i: gesture(r, i).update(events=[], expect={}),
             "gestures", "INSUFFICIENT", f"no gesture began, so it shows nothing about an ending by {ending}")
        case(f"host sets alone do not show an ending by {ending}", lambda r, i=i: only(r, i).update(events=[{"event": "set", "param": "gain", "from": "host"}], expect={}),
             "gestures", "INSUFFICIENT", f"ending:{ending}: no scenario in which a gesture began ends this way")
        case(f"no scenario ends by {ending}", lambda r, i=i: (only(r, i), r["gestures"].pop(i)), "gestures", "INSUFFICIENT", f"ending:{ending}")
    case("release alone is not enough", lambda r: r.update(gestures=[r["gestures"][0]] + r["gestures"][6:]), "gestures", "INSUFFICIENT", "ending:teardown")
    case("no view control, with its reason", lambda r: r["gestures"].pop(4), "gestures", "PASS", na={"ending:view-change": "the editor has one fixed view"})
    refused("an ending not applicable and exercised", lambda r: None, "has such a scenario", {"ending:blur": "x"})
    case("input dispatched in the page only is not a pass", lambda r: [g.update(trusted=False) for g in r["gestures"]], "gestures", "INSUFFICIENT", "trusted input")
    case("a trusted keyboard scenario alone does not show pointer capture", lambda r: gesture(r).update(trusted=False), "gestures", "INSUFFICIENT", "trusted input")
    case("a trusted scenario with no events does not count",
         lambda r: (gesture(r).update(trusted=False), r["gestures"].append({"scenario": "nothing", "input": "pointer", "trusted": True, "events": []})), "gestures", "INSUFFICIENT", "trusted input")
    refused("a scenario that does not say whether its input was trusted", lambda r: gesture(r).pop("trusted"), "has no 'trusted'")
    refused("trusted given as a word", lambda r: gesture(r).update(trusted="yes"), "true or false")
    refused("a scenario without its kind of input", lambda r: gesture(r).pop("input"), "has no 'input'")
    refused("an unknown ending", lambda r: gesture(r).update(ended_by="magic"), "ended_by is one of")
    refused("an unknown event", lambda r: gesture(r)["events"][0].update(event="touch"), "needs an event")
    refused("a set that does not say where it comes from", lambda r: gesture(r)["events"][1].pop("from"), "says where it comes from")
    refused("an expected count that is not a count", lambda r: gesture(r).update(expect={"gain": 1.5}), "non-negative integer")

    # frames
    case("frames while idle", lambda r: r["frames"][0].update(frames=3), "frames", "FAIL", "while nothing changed")
    case("a declared animation while idle", lambda r: r["frames"][0].update(frames=3, allowed=3, allowed_reason="the tuner needle"), "frames", "PASS", "as recorded: the tuner needle")
    if "frames: after a drag: up to 3 frames while idle, as recorded: the tuner needle" not in judge(changed(lambda r: r["frames"][0].update(allowed=3, allowed_reason="the tuner needle")))["exceptions"]:
        failures.append("an idle allowance is not listed as an exception")
    refused("an idle allowance without a reason", lambda r: r["frames"][0].update(frames=3, allowed=1000), "say which intended animation")
    case("a change that draws nothing", lambda r: r["frames"][1].update(frames=0), "frames", "FAIL", "drew no frame")
    case("a burst one step behind", lambda r: r["frames"][2].update(final_matches=False), "frames", "FAIL", "no trailing render")
    case("a burst that drew nothing", lambda r: r["frames"][2].update(frames=0), "frames", "FAIL", "no trailing render")
    case("no idle step", lambda r: r["frames"].pop(0), "frames", "INSUFFICIENT", "idle: whether the editor stops drawing")
    case("no change step", lambda r: r["frames"].pop(1), "frames", "INSUFFICIENT", "change: whether a visible change draws")
    case("no burst step", lambda r: r["frames"].pop(2), "frames", "INSUFFICIENT", "frames:burst")
    case("no host automation, with its reason", lambda r: r["frames"].pop(2), "frames", "PASS", na={"frames:burst": "no parameter is automatable"})
    refused("a burst not applicable and measured", lambda r: None, "has a burst step", {"frames:burst": "x"})
    for bad in (-1, 2.5, True, "3", None):
        refused(f"a frame count of {bad!r}", lambda r, bad=bad: r["frames"][0].update(frames=bad), "non-negative integer")
        refused(f"a number of changes of {bad!r}", lambda r, bad=bad: r["frames"][2].update(changes=bad), "non-negative integer")
        refused(f"an allowance of {bad!r}", lambda r, bad=bad: r["frames"][0].update(allowed=bad, allowed_reason="x"), "non-negative integer")
    refused("a burst of no change", lambda r: r["frames"][2].update(changes=0), "at least 1")
    refused("an idle step of no duration", lambda r: r["frames"][0].update(seconds=0), "must be positive")
    refused("an idle step whose duration is not given", lambda r: r["frames"][0].pop("seconds"), "has no 'seconds'")
    refused("a burst without its final state", lambda r: r["frames"][2].pop("final_matches"), "final_matches")
    refused("a final state that was not compared", lambda r: r["frames"][2].update(final_matches=None), "true or false")
    refused("an unknown kind", lambda r: r["frames"][1].update(kind="draw"), "idle, change or burst")

    # focus and tooltips
    case("no focus indicator in the rotated view", lambda r: r["focus"][0].update(ring_px=None), "focus", "FAIL", "no focus indicator")
    case("a ring left at the front position", lambda r: r["focus"][0].update(ring_px=[200, 38, 34, 34]), "focus", "FAIL", "from the control's box")
    case("a tooltip outside the window", lambda r: r["focus"][0].update(tooltip_px=[700, 76, 60, 18]), "focus", "FAIL", "leaves the window")
    case("a tooltip that takes pointer events", lambda r: r["focus"][0].update(tooltip_hit_testable=True), "focus", "FAIL", "takes pointer events")
    case("focus from the layout camera alone", lambda r: r["focus"][0].update(perspective=False), "focus", "INSUFFICIENT", "gain: no pose is a perspective")

    def second_keyboard_control(r):
        r["expected"]["controls"]["bypass"]["keyboard"] = True
        r["gestures"].append({**copy.deepcopy(r["gestures"][7]), "scenario": "space on bypass", "expect": {"bypass": 1},
                              "events": events(("begin", "bypass"), ("set", "bypass"), ("end", "bypass"))})
        r["focus"].append({**r["focus"][0], "control": "bypass", "perspective": False, "off_axis_deg": 0})
    case("one control's oblique pose does not cover another's", second_keyboard_control, "focus", "INSUFFICIENT", "bypass: no pose is a perspective")
    case("a control without a tooltip, with its reason", lambda r: r["focus"][0].update(tooltip_px=None, tooltip_absent="the value is printed on the panel"),
         "focus", "PASS", "no tooltip, as recorded: the value is printed on the panel")
    if len(judge(changed(lambda r: r["focus"][0].update(tooltip_px=None, tooltip_absent="printed")))["exceptions"]) != 1:
        failures.append("an absent tooltip is not listed as an exception")
    bare = {k: v for k, v in EXAMPLE.items() if k != "expected"}
    if judge(bare, expected=EXAMPLE["expected"])["verdict"] != "PASS" or judge(EXAMPLE, expected=EXAMPLE["expected"])["verdict"] != "PASS":
        failures.append("a declaration given apart from the report")
    try:
        judge(EXAMPLE, expected={"displays": [], "controls": {}})
        failures.append("a report measured against another declaration was accepted")
    except ReportError as e:
        if "differ" not in str(e):
            failures.append(f"another declaration: {e}")
    refused("a tooltip that was not measured", lambda r: r["focus"][0].pop("tooltip_px"), "has no 'tooltip_px'")
    refused("no tooltip and no reason", lambda r: r["focus"][0].update(tooltip_px=None), "say why the control shows no tooltip")
    refused("no tooltip and an empty reason", lambda r: r["focus"][0].update(tooltip_px=None, tooltip_absent=" "), "say why")
    refused("a tooltip whose hit testing is not reported", lambda r: r["focus"][0].pop("tooltip_hit_testable"), "has no 'tooltip_hit_testable'")
    refused("a tooltip whose hit testing is null", lambda r: r["focus"][0].update(tooltip_hit_testable=None), "true or false")
    refused("a tooltip without the window's size", lambda r: r["focus"][0].pop("window"), "has no 'window'")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "ok.json").write_text(json.dumps(EXAMPLE))
        (tmp / "thin.json").write_text(json.dumps({k: v for k, v in EXAMPLE.items() if k != "rotation"}))
        (tmp / "flat.json").write_text(json.dumps(changed(lambda r: r["display"][1].update(occluded_px=0))))
        (tmp / "wrong.json").write_text(json.dumps(changed(lambda r: r["frames"][0].update(frames=9))))
        (tmp / "none.json").write_text(json.dumps({"expected": {"displays": [], "controls": {}}}))
        (tmp / "bare.json").write_text("{}")
        (tmp / "measured.json").write_text(json.dumps(bare))
        (tmp / "expected.json").write_text(json.dumps(EXAMPLE["expected"]))
        (tmp / "bad.json").write_text("{not json")
        (tmp / "list.json").write_text("[]")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            codes = [main([str(tmp / "ok.json"), "--json", str(tmp / "r.json")]), main([str(tmp / "thin.json")]), main([str(tmp / "flat.json")]),
                     main([str(tmp / "flat.json"), "--not-applicable", "occlusion=the display is the nearest part"]), main([str(tmp / "wrong.json")]),
                     main([str(tmp / "none.json")]), main([str(tmp / "bare.json")]), main([str(tmp / "bad.json")]), main([str(tmp / "absent.json")]),
                     main([str(tmp / "list.json")]), main([str(tmp / "flat.json"), "--not-applicable", "occlusion"]),
                     main([str(tmp / "flat.json"), "--not-applicable", "occlusion= "]), main(["--example"]),
                     main([str(tmp / "measured.json"), "--expected", str(tmp / "expected.json")]), main([str(tmp / "measured.json")]),
                     main([str(tmp / "measured.json"), "--expected", str(tmp / "absent.json")])]
        if codes != [0, 1, 1, 0, 1, 1, 2, 2, 2, 2, 2, 2, 0, 0, 2, 2]:
            failures.append(f"exit codes {codes}")
        said = out.getvalue()
        for text in ("INTERACTION_CHECK PASS\n", "INTERACTION_CHECK INCOMPLETE: rotation NOT CHECKED", "INTERACTION_CHECK INCOMPLETE: display INSUFFICIENT",
                     "INTERACTION_CHECK PASS with 1 recorded exceptions", "INTERACTION_CHECK FAIL: frames FAIL", "INTERACTION_CHECK INCOMPLETE: nothing was checked"):
            if text not in said:
                failures.append(f"the text report lacks {text!r}")
        if 'no "expected"' not in err.getvalue() or "the reason is recorded" not in err.getvalue():
            failures.append("the errors do not say what to do")
        written = json.loads((tmp / "r.json").read_text())
        if written["passed"] is not True or written["verdict"] != "PASS" or written["exceptions"] != []:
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
    ap.add_argument("--not-applicable", action="append", default=[], metavar="ITEM=REASON",
                    help="something this product cannot have, and why: " + ", ".join(ITEMS))
    ap.add_argument("--expected", metavar="FILE", help="the declaration ({displays, controls}) kept beside the control contract; preferred to one the harness writes")
    ap.add_argument("--json", help="also write the result here")
    for key, value in DEFAULTS.items():
        ap.add_argument("--" + key.replace("_", "-"), type=float, default=value, help=f"default {value:g}")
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
        na = {}
        for item in args.not_applicable:
            name, sep, reason = item.partition("=")
            if not sep or not reason.strip():
                raise ReportError(f"--not-applicable is ITEM=REASON, and the reason is recorded: {item}")
            na[name] = reason.strip()
        try:
            report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        except OSError as e:
            raise ReportError(f"cannot read {args.report}: {type(e).__name__}") from None
        except ValueError as e:
            raise ReportError(f"{args.report} is not JSON: {e}") from None
        expected = None
        if args.expected:
            try:
                expected = json.loads(Path(args.expected).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise ReportError(f"cannot read --expected {args.expected}: {type(e).__name__}") from None
        result = judge(report, na, {k: getattr(args, k) for k in DEFAULTS}, expected)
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
