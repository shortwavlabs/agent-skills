#!/usr/bin/env python3
"""Judge the measurements of a real-time editor's renderer: memory per editor and per instance, what each class of
resource holds against its estimate, what stays after repeated creation, start-up by stage, and frame pacing.

  renderer_check.py REPORT.json [--json OUT.json] [thresholds]
  renderer_check.py --example      print a small report that is complete, as a starting point
  renderer_check.py --self-test

The harness measures in the target WebView (footprint series from process_footprint.py, marks and frame times from
the page); this tool does the arithmetic and refuses a thin report. It states no ceiling of its own: limits come
from the report's "plan", which the product's owner sets. Without a limit a section is MEASURED, not PASS.

REPORT.json:

  plan         written before measuring, from the product's contract and not from what was convenient to measure:
               {"instances": [1, 2, 4],             editor counts to measure: 1 and at least one more
                "cycles": {"open-close": 10, "context-loss": 5},   repeated lifecycles and how many of each
                "startup_stages": ["fetch", ...],    the stages a start-up is split into
                "pacing": ["orbit", ...],            the interactions whose frames are timed
                "limits": {"editor_mb": null, "editors_mb": null, "cycle_growth_mb": null, "startup_ms": null,
                           "stall_ms": null},        the owner's limits, or null. editors_mb is the budget for
                                                     several editors together, per planned count: {"4": 2000}.
                                                     cycle_growth_mb may be 0: no growth at all
                "not_applicable": {"instances": "the host opens one editor: <how that is known>"}}
               not_applicable (optional) is the only way to leave out several instances ("instances") or
               context-loss cycles ("context-loss"); each needs its reason, is refused beside a measurement of
               the same thing, and is listed in the result as an exception. Nothing else can be declared away.
  environment  {"webview": "WKWebView, macOS 26.1", "visible": true, "refresh_hz": 60}. visible false is refused:
               an occluded or hidden WebView is throttled, and its figures describe the throttle.
  memory       "idle": one entry per planned instance count: {"instances": n, "load_1m": x, "t_s": [...],
               "mb": [...]}: the summed footprint of every process the editors own (process_footprint.py), sampled
               from the moment the last editor is ready. At least --min-samples rows over --min-seconds.
               "floor_mb": the same sum for the page with no scene loaded.
               "classes": free-and-read attribution of ONE editor, each class once: [{"class": "model textures", "estimated_mb": e,
               "freed_mb": f, "held_s": s}, ...]: free one class of resource in the living page, hold for held_s
               seconds, read the step. estimated_mb is what the page's own inventory says the class costs
               (width x height x bytes per texel x 4/3 with mipmaps, x samples for a multisampled target); null
               when no estimate was made.
  cycles       one entry per planned kind: {"kind": "open-close", "completed": 10, "after_mb": [...],
               "helpers_after": [...]}: the footprint and the number of helper processes after each cycle has
               settled, in one living host process. A "context-loss" entry also carries what shows the editor
               came back, one value per cycle: "recovery": {"losses_observed": [...],
               "restorations_observed": [...], "views_compared": [...], "views_matching": [...],
               "parameters_compared": [...], "parameters_matching": [...]}: how many context-lost and
               context-restored events the measuring code itself received in that cycle (its own listeners on
               the canvas, not the editor's word), views captured after the loss against the same views before
               it, and parameter values read from the host against those before it. A cycle is one loss.
  startup      "runs": [{"cold": true, "load_1m": x, "total_ms": t, "stages": [{"name", "start_ms", "end_ms"}]}]:
               from the editor's creation to the first complete frame. At least --min-runs cold runs (a new host
               process each); warm runs (a second editor in the same process) show how much is first-use work.
  pacing       one entry per planned interaction: {"scenario", "load_1m": x, "input_first_ms": a,
               "input_last_ms": b, "frame_t_ms": [...]}: the first and last input of the interaction and every
               frame presented from the first input on, on one clock, at least --min-frames of them.

What is judged:

  memory   settled figure per instance count (median of the last half), peak and transient above it, and the cost
           of each further editor. INSUFFICIENT when a series is short or still moving by more than --settle of
           its median in its last half. Per class, freed against estimate: WARNING beyond --estimate-tolerance.
           The remainder (settled - floor - sum of freed) is what nobody listed: INSUFFICIENT above --unexplained
           of the editor's own memory, because the largest surprises are there (targets kept per camera, copies
           kept beside an upload), and INSUFFICIENT when more was freed than the editor holds (a surface counted
           in two classes or two processes: beyond --over-attributed of the editor's own memory, a threshold of
           its own). FAIL above plan.limits.editor_mb for one editor, or above plan.limits.editors_mb[n] for n
           editors together. PASS needs a limit for every planned count.
  cycles   completed must equal the plan; FAIL when helper processes accumulate, or when the footprint after
           the last cycle exceeds the one after the second (the first cycle pays for caches) by more than
           plan.limits.cycle_growth_mb. Without that limit the growth is a figure. Context loss: footprints and
           cycle counts are not recovery, and neither are matching views after a loss that was never observed.
           INSUFFICIENT without the recovery counts, when a cycle observed no loss or anything other than one
           loss and at most one restoration, or when a cycle compared nothing; FAIL when the context was not
           restored after an observed loss, or when a view or a parameter differs after one.
  startup  median and spread per stage, the largest stage, cold minus warm per stage where warm runs exist. The
           share no stage covers is judged in every run, cold and warm (INSUFFICIENT above --uncovered: the
           decomposition does not explain that run). FAIL when any cold run exceeds plan.limits.startup_ms.
  pacing   intervals from the first input to the first frame and between frames (a stall before the first frame
           counts). INSUFFICIENT when no frame is at or after the last input: the final state is not shown to
           have been presented, and what came after the recording is unknown. Frames may stop once the final
           state is shown. Reported: median, 95th and 99th percentile, longest, the number of stalls (an interval
           over --stall-frames display intervals) and the share of the time spent in them. An average frame rate
           is printed last and never judged. WARNING when the median is over 1.5 display intervals: the run was
           throttled or below the display rate throughout. FAIL when the longest interval exceeds
           plan.limits.stall_ms.

Results per section: PASS (complete and inside its limits), MEASURED (complete, a limit not stated), FAIL,
INSUFFICIENT, NOT MEASURED. Verdict: FAIL; else INCOMPLETE when anything is insufficient or not measured; else
PASS when every section has its limits; else MEASURED. Completeness and acceptance are two things: the result
carries "complete" (every section measured well enough to judge) and "accepted" (true only for PASS, false for
FAIL, null otherwise: nobody stated what is acceptable). Exit status: 0 PASS only; 1 FAIL or INCOMPLETE; 2 usage
or a report that cannot be read; 3 MEASURED, so that a script never reads figures without limits as acceptance. Thresholds are defaults to start from. Figures hold for the WebView, machine and
build that produced them; a desktop browser's memory and start-up do not carry over to an embedded WebView.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

SECTIONS = ("memory", "cycles", "startup", "pacing")
DEFAULTS = dict(min_samples=10, min_seconds=10.0, settle=0.05, estimate_tolerance=0.25, unexplained=0.2, over_attributed=0.05,
                min_hold=3.0, min_runs=3, uncovered=0.2, min_frames=120, stall_frames=3.0)
LIMITS = ("editor_mb", "editors_mb", "cycle_growth_mb", "startup_ms", "stall_ms")
RECOVERY = ("losses_observed", "restorations_observed", "views_compared", "views_matching", "parameters_compared", "parameters_matching")
WAIVABLE = ("instances", "context-loss")

EXAMPLE = {
    "plan": {"instances": [1, 2], "cycles": {"open-close": 5, "context-loss": 3}, "startup_stages": ["fetch and decode", "environment", "first frame"],
             "pacing": ["orbit"], "limits": {"editor_mb": None, "editors_mb": None, "cycle_growth_mb": None, "startup_ms": None, "stall_ms": None}},
    "environment": {"webview": "the product's WebView and its version", "visible": True, "refresh_hz": 60},
    "memory": {
        "idle": [{"instances": 1, "load_1m": 1.4, "t_s": list(range(12)), "mb": [700, 640, 520, 512, 510, 509, 510, 511, 510, 509, 510, 510]},
                 {"instances": 2, "load_1m": 1.5, "t_s": list(range(12)), "mb": [1300, 1100, 960, 955, 951, 950, 950, 951, 949, 950, 950, 950]}],
        "floor_mb": 110,
        "classes": [{"class": "model textures", "estimated_mb": 256, "freed_mb": 262, "held_s": 5},
                    {"class": "reflection probes", "estimated_mb": 24, "freed_mb": 30, "held_s": 5},
                    {"class": "shadow maps", "estimated_mb": 64, "freed_mb": 66, "held_s": 5}]},
    "cycles": [{"kind": "open-close", "completed": 5, "after_mb": [150, 131, 132, 131, 132], "helpers_after": [1, 1, 1, 1, 1]},
               {"kind": "context-loss", "completed": 3, "after_mb": [530, 512, 511], "helpers_after": [3, 3, 3],
                "recovery": {"losses_observed": [1, 1, 1], "restorations_observed": [1, 1, 1], "views_compared": [4, 4, 4], "views_matching": [4, 4, 4], "parameters_compared": [12, 12, 12], "parameters_matching": [12, 12, 12]}}],
    "startup": {"runs": [{"cold": True, "load_1m": 1.4, "total_ms": 900 + d,
                          "stages": [{"name": "fetch and decode", "start_ms": 20, "end_ms": 520 + d},
                                     {"name": "environment", "start_ms": 520 + d, "end_ms": 700 + d},
                                     {"name": "first frame", "start_ms": 700 + d, "end_ms": 900 + d}]} for d in (0, 30, -20)]},
    "pacing": [{"scenario": "orbit", "load_1m": 1.4, "input_first_ms": 0, "input_last_ms": 2900, "frame_t_ms": [round(i * 1000 / 60, 3) for i in range(180)]}],
}


class ReportError(ValueError):
    """The report cannot be judged as written; the message names the entry and the field."""


def need(entry, where: str, *fields) -> None:
    if not isinstance(entry, dict):
        raise ReportError(f"{where} is not an object")
    for f in fields:
        if f not in entry:
            raise ReportError(f"{where} has no {f!r}")


def number(value, what: str, low=0.0, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < low:
        raise ReportError(f"{what} must be a number of at least {low:g}, not {value!r}")
    return float(value)


def count(value, what: str, low=0) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < low:
        raise ReportError(f"{what} must be an integer of at least {low}, not {value!r}")
    return value


def series(values, what: str, low=0.0) -> list:
    if not isinstance(values, list):
        raise ReportError(f"{what} must be a list of numbers")
    return [number(v, f"{what}[{i}]", low) for i, v in enumerate(values)]


def rising(values: list, what: str) -> None:
    if any(b <= a for a, b in zip(values, values[1:])):
        raise ReportError(f"{what} must increase from one entry to the next: time stamps out of order or repeated")


def percentile(values: list, q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))]


def plan_of(report: dict) -> dict:
    need(report, "the report", "plan", "environment")
    p = report["plan"]
    need(p, "plan", "instances", "cycles", "startup_stages", "pacing", "limits")
    if not isinstance(p["instances"], list) or 1 not in p["instances"] or len(set(p["instances"])) != len(p["instances"]):
        raise ReportError("plan.instances is a list of distinct editor counts that includes 1")
    for n in p["instances"]:
        count(n, "plan.instances entry", 1)
    if not isinstance(p["cycles"], dict) or "open-close" not in p["cycles"]:
        raise ReportError('plan.cycles maps a kind of cycle to a count and includes "open-close"')
    waived = p.get("not_applicable", {})
    if not isinstance(waived, dict):
        raise ReportError("plan.not_applicable maps an item to its reason")
    for item, reason in waived.items():
        if item not in WAIVABLE:
            raise ReportError(f"plan.not_applicable: {item!r} cannot be declared away; only {' and '.join(WAIVABLE)} can")
        if not isinstance(reason, str) or len(reason.strip()) < 10:
            raise ReportError(f"plan.not_applicable[{item}] needs its reason in words")
    for item, planned, what in (("instances", len(p["instances"]) > 1, "plan.instances has one editor count: measure a second (each editor can have its own content process)"),
                                ("context-loss", "context-loss" in p["cycles"], 'plan.cycles has no "context-loss": force losses and count them')):
        if planned and item in waived:
            raise ReportError(f"plan.not_applicable[{item}] stands beside a plan that measures it: keep one")
        if not planned and item not in waived:
            raise ReportError(f"{what}, or give the reason in plan.not_applicable[{item!r}]")
    for kind, n in p["cycles"].items():
        count(n, f"plan.cycles[{kind}]", 3)
    for key in ("startup_stages", "pacing"):
        if not isinstance(p[key], list) or not p[key] or not all(isinstance(s, str) and s for s in p[key]) or len(set(p[key])) != len(p[key]):
            raise ReportError(f"plan.{key} is a list of distinct names, at least one")
    need(p["limits"], "plan.limits", *LIMITS)
    for key in ("editor_mb", "startup_ms", "stall_ms"):
        number(p["limits"][key], f"plan.limits.{key}", 1e-9, optional=True)
    number(p["limits"]["cycle_growth_mb"], "plan.limits.cycle_growth_mb", 0.0, optional=True)      # 0 is a budget: no growth
    several = p["limits"]["editors_mb"]
    if several is not None:
        if not isinstance(several, dict) or not several:
            raise ReportError('plan.limits.editors_mb maps an editor count to the budget for that many together, {"4": 2000}, or is null')
        for key, value in several.items():
            if not key.isdigit() or int(key) < 2 or int(key) not in p["instances"]:
                raise ReportError(f"plan.limits.editors_mb[{key!r}]: a budget is for a planned count of two or more editors; one editor is editor_mb")
            number(value, f"plan.limits.editors_mb[{key!r}]", 1e-9)
    e = report["environment"]
    need(e, "environment", "webview", "visible", "refresh_hz")
    if not isinstance(e["webview"], str) or not e["webview"].strip():
        raise ReportError("environment.webview names the WebView and its version: figures from one do not describe another")
    if e["visible"] is not True:
        raise ReportError("environment.visible is not true: a hidden, occluded or locked session throttles the page, and its figures describe "
                          "the throttle. Measure on screen")
    number(e["refresh_hz"], "environment.refresh_hz", 1)
    return p


def settled(mb: list) -> tuple:
    """(median of the last half, its relative spread). The first half holds the load transient."""
    tail = mb[len(mb) // 2:]
    mid = statistics.median(tail)
    return mid, (max(tail) - min(tail)) / mid if mid else 0.0


def check_memory(m, plan, env, t):
    need(m, "memory", "idle", "floor_mb", "classes")
    fails, lacking, warnings, notes, figures = [], [], [], [], {}
    floor = number(m["floor_mb"], "memory.floor_mb")
    if not isinstance(m["idle"], list) or not isinstance(m["classes"], list):
        raise ReportError("memory.idle and memory.classes are lists")
    by_n = {}
    for i, e in enumerate(m["idle"]):
        where = f"memory.idle[{i}]"
        need(e, where, "instances", "load_1m", "t_s", "mb")
        n = count(e["instances"], f"{where}.instances", 1)
        if n not in plan["instances"] or n in by_n:
            raise ReportError(f"{where}: {n} editors is not in plan.instances, or is given twice")
        number(e["load_1m"], f"{where}.load_1m")
        ts, mb = series(e["t_s"], f"{where}.t_s"), series(e["mb"], f"{where}.mb", 1e-9)
        if len(ts) != len(mb):
            raise ReportError(f"{where}: t_s and mb differ in length")
        rising(ts, f"{where}.t_s")
        if len(mb) < t["min_samples"] or ts[-1] - ts[0] < t["min_seconds"]:
            lacking.append(f"{n} editors: {len(mb)} samples over {ts[-1] - ts[0] if ts else 0:g} s; at least {t['min_samples']:g} over {t['min_seconds']:g} s are needed: "
                           "a snapshot can sit inside the load transient")
            continue
        mid, spread = settled(mb)
        if spread > t["settle"]:
            lacking.append(f"{n} editors: the last half still moves by {spread:.0%} of its median: not settled, sample longer")
            continue
        by_n[n] = dict(settled_mb=round(mid, 1), peak_mb=max(mb), transient_mb=round(max(mb) - mid, 1), load_1m=e["load_1m"])
        notes.append(f"{n} editors: {mid:.0f} MB settled, peak {max(mb):.0f} MB ({max(mb) - mid:.0f} MB transient), load {e['load_1m']:g}")
    for n in plan["instances"]:
        if n not in by_n and not any(text.startswith(f"{n} editors") for text in lacking):
            lacking.append(f"{n} editors: planned, and not measured")
    figures["idle"] = by_n
    if 1 in by_n:
        one = by_n[1]["settled_mb"]
        for n in sorted(by_n):
            if n > 1:
                each = (by_n[n]["settled_mb"] - one) / (n - 1)
                notes.append(f"each editor after the first costs {each:.0f} MB at {n} editors ({each / one:.0%} of the first): what is shared is the difference")
        limit = plan["limits"]["editor_mb"]
        if limit is not None and one > limit:
            fails.append(f"one editor holds {one:.0f} MB settled, over the plan's limit of {limit:g} MB")
        for key, budget in (plan["limits"]["editors_mb"] or {}).items():
            if int(key) in by_n and by_n[int(key)]["settled_mb"] > budget:
                fails.append(f"{key} editors hold {by_n[int(key)]['settled_mb']:.0f} MB together, over the plan's budget of {budget:g} MB")
        unlimited = [n for n in plan["instances"] if n > 1 and str(n) not in (plan["limits"]["editors_mb"] or {})]
        if unlimited and (limit is not None or plan["limits"]["editors_mb"]):
            notes.append(f"no budget stated for {', '.join(map(str, unlimited))} editors together: figures, not judged")
        own, freed = one - floor, 0.0
        if own <= 0:
            raise ReportError("memory.floor_mb is not below the one-editor figure: the floor is the page with no scene, measured the same way")
        if not m["classes"]:
            lacking.append("no class of resource was freed and read: the settled figure says how much, not what holds it")
        named = set()
        for i, c in enumerate(m["classes"]):
            where = f"memory.classes[{i}]"
            need(c, where, "class", "estimated_mb", "freed_mb", "held_s")
            if not isinstance(c["class"], str) or not c["class"].strip() or c["class"].strip().lower() in named:
                raise ReportError(f"{where}: the class {c['class']!r} is unnamed or given twice: each class of resource is freed and read once")
            named.add(c["class"].strip().lower())
            f, est = number(c["freed_mb"], f"{where}.freed_mb", -1e12), number(c["estimated_mb"], f"{where}.estimated_mb", optional=True)
            if number(c["held_s"], f"{where}.held_s") < t["min_hold"]:
                lacking.append(f"{c['class']}: the step was held {c['held_s']:g} s; hold at least {t['min_hold']:g} s, or the reading is of a transient")
                continue
            freed += f
            if est is None:
                notes.append(f"{c['class']}: {f:.0f} MB freed, no estimate")
            elif abs(f - est) > t["estimate_tolerance"] * max(est, f, 1.0):
                warnings.append(f"{c['class']}: {f:.0f} MB freed against {est:.0f} MB estimated: the inventory does not describe this class")
            else:
                notes.append(f"{c['class']}: {f:.0f} MB freed, {est:.0f} MB estimated")
        rest = own - freed
        figures.update(editor_own_mb=round(own, 1), attributed_mb=round(freed, 1), unexplained_mb=round(rest, 1))
        if rest < -t["over_attributed"] * own:
            lacking.append(f"{freed:.0f} MB was freed from an editor that holds {own:.0f} MB of its own ({-rest / own:.0%} too much): a surface was counted in "
                           "two classes or two processes, or the floor was measured differently")
        elif m["classes"] and rest > t["unexplained"] * own:
            lacking.append(f"{rest:.0f} MB of the editor's own {own:.0f} MB ({rest / own:.0%}) is held by nothing that was freed: "
                           "find it (render targets kept per camera, environment copies, the drawing buffer) before optimizing what is listed")
        elif m["classes"]:
            notes.append(f"{rest:.0f} MB of the editor's own {own:.0f} MB not attributed ({rest / own:.0%})")
    several = plan["limits"]["editors_mb"] or {}
    return fails, lacking, warnings, notes, figures, plan["limits"]["editor_mb"] is not None and all(str(n) in several for n in plan["instances"] if n > 1)


def check_cycles(entries, plan, env, t):
    fails, lacking, notes, figures, seen = [], [], [], {}, set()
    limit = plan["limits"]["cycle_growth_mb"]
    if not isinstance(entries, list):
        raise ReportError("cycles is a list, one entry per kind")
    for i, e in enumerate(entries):
        where = f"cycles[{i}]"
        need(e, where, "kind", "completed", "after_mb", "helpers_after")
        if e["kind"] not in plan["cycles"] or e["kind"] in seen:
            raise ReportError(f"{where}: the kind {e['kind']!r} is not in plan.cycles, or is given twice")
        seen.add(e["kind"])
        wanted, done = plan["cycles"][e["kind"]], count(e["completed"], f"{where}.completed")
        mb, helpers = series(e["after_mb"], f"{where}.after_mb", 1e-9), e["helpers_after"]
        if not isinstance(helpers, list):
            raise ReportError(f"{where}.helpers_after must be a list of counts")
        for j, h in enumerate(helpers):
            count(h, f"{where}.helpers_after[{j}]")
        if len(mb) != done or len(helpers) != done:
            raise ReportError(f"{where}: after_mb and helpers_after hold one value per completed cycle ({done})")
        if done < wanted:
            lacking.append(f"{e['kind']}: {done} of the {wanted} planned cycles completed")
            continue
        growth = mb[-1] - mb[1]
        figures[e["kind"]] = dict(cycles=done, growth_after_second_mb=round(growth, 1), helpers_first=helpers[0], helpers_last=helpers[-1])
        if helpers[-1] > helpers[1]:
            fails.append(f"{e['kind']}: {helpers[-1]} helper processes after the last cycle against {helpers[1]} after the second: closed editors keep their processes")
        notes.append(f"{e['kind']}: {done} cycles, {growth:+.0f} MB between the second and the last ({growth / (done - 2):+.1f} MB a cycle)")
        if limit is not None and growth > limit:
            fails.append(f"{e['kind']}: {growth:.0f} MB more after cycle {done} than after cycle 2, over the plan's limit of {limit:g} MB: something is kept per cycle")
        if e["kind"] == "context-loss":
            notes.append("context-loss: footprints and cycle counts do not show that the editor came back; the recovery counts do")
            rec = e.get("recovery")
            if rec is None:
                lacking.append("context-loss: no recovery evidence: per cycle, the context-lost and context-restored events observed, views after the loss "
                               "compared with the same views before it, and parameter values read from the host compared with those before it")
                continue
            need(rec, f"{where}.recovery", *RECOVERY)
            for key in RECOVERY:
                if not isinstance(rec[key], list) or len(rec[key]) != done:
                    raise ReportError(f"{where}.recovery.{key} holds one count per completed cycle ({done})")
                for j, v in enumerate(rec[key]):
                    count(v, f"{where}.recovery.{key}[{j}]")
            lost, restored = rec["losses_observed"], rec["restorations_observed"]
            said = lambda cycles: ", ".join(map(str, cycles))
            unseen = [j + 1 for j, a in enumerate(lost) if a == 0]
            odd = [j + 1 for j, (a, b) in enumerate(zip(lost, restored)) if a > 1 or b > a]
            down = [j + 1 for j, (a, b) in enumerate(zip(lost, restored)) if a == 1 and b == 0]
            if unseen:                                           # an editor that was never interrupted matches itself
                lacking.append(f"context-loss: no context loss observed in cycle {said(unseen)}: views and parameters that match there show nothing about recovery")
            if odd:
                lacking.append(f"context-loss: cycle {said(odd)} observed {', '.join(f'{lost[j - 1]} lost and {restored[j - 1]} restored' for j in odd)}: "
                               "a cycle is one loss and its restoration, and these counts are of something else")
            if down:
                fails.append(f"context-loss: the context was not restored after the loss of cycle {said(down)}")
            for what in ("views", "parameters"):
                compared, matching = rec[f"{what}_compared"], rec[f"{what}_matching"]
                if any(b > a for a, b in zip(compared, matching)):
                    raise ReportError(f"{where}.recovery: more {what} matching than compared")
                empty = [j + 1 for j, a in enumerate(compared) if a == 0]
                wrong = [j + 1 for j, (a, b) in enumerate(zip(compared, matching)) if b < a]
                if empty:
                    lacking.append(f"context-loss: no {what} compared after loss {', '.join(map(str, empty))}: recovery is not shown there")
                if wrong:
                    fails.append(f"context-loss: {what} differ after loss {', '.join(map(str, wrong))}: the editor did not come back as it was")
            figures[e["kind"]]["recovery"] = rec
    lacking += [f"{kind}: planned, and not run" for kind in plan["cycles"] if kind not in seen]
    return fails, lacking, [], notes, figures, limit is not None


def check_startup(s, plan, env, t):
    need(s, "startup", "runs")
    fails, lacking, warnings, notes = [], [], [], []
    if not isinstance(s["runs"], list):
        raise ReportError("startup.runs is a list")
    cold, warm = [], []
    for i, r in enumerate(s["runs"]):
        where = f"startup.runs[{i}]"
        need(r, where, "cold", "load_1m", "total_ms", "stages")
        if not isinstance(r["cold"], bool):
            raise ReportError(f"{where}.cold must be true (a new host process) or false (a further editor in the same one)")
        number(r["load_1m"], f"{where}.load_1m")
        total = number(r["total_ms"], f"{where}.total_ms", 1e-9)
        if not isinstance(r["stages"], list):
            raise ReportError(f"{where}.stages is a list")
        spans, covered, edge = {}, 0.0, 0.0
        for j, st in enumerate(r["stages"]):
            need(st, f"{where}.stages[{j}]", "name", "start_ms", "end_ms")
            a, b = number(st["start_ms"], f"{where}.stages[{j}].start_ms"), number(st["end_ms"], f"{where}.stages[{j}].end_ms")
            if st["name"] not in plan["startup_stages"] or st["name"] in spans:
                raise ReportError(f"{where}: the stage {st['name']!r} is not in plan.startup_stages, or is given twice")
            if b < a or a < edge or b > total:
                raise ReportError(f"{where}: stage {st['name']!r} must not end before it starts, overlap the stage before it, or end after total_ms")
            spans[st["name"]], covered, edge = b - a, covered + b - a, b
        missing = [n for n in plan["startup_stages"] if n not in spans]
        if missing:
            raise ReportError(f"{where} lacks the planned stages: {', '.join(missing)}")
        (cold if r["cold"] else warm).append(dict(total=total, spans=spans, uncovered=(total - covered) / total, load=r["load_1m"]))
        if (total - covered) / total > t["uncovered"]:
            lacking.append(f"run {i + 1} ({'cold' if r['cold'] else 'warm'}): {(total - covered) / total:.0%} of its {total:.0f} ms is covered by no stage: "
                           "the decomposition does not explain this run; add marks")
    if len(cold) < t["min_runs"]:
        lacking.append(f"{len(cold)} cold runs; at least {t['min_runs']:g} are needed, each in a new host process: one run is not a figure")
        return fails, lacking, warnings, notes, {}, plan["limits"]["startup_ms"] is not None
    totals = [r["total"] for r in cold]
    mid = statistics.median(totals)
    stages = {n: statistics.median(r["spans"][n] for r in cold) for n in plan["startup_stages"]}
    largest = max(stages, key=stages.get)
    uncovered = statistics.median(r["uncovered"] for r in cold)
    notes.append(f"{len(cold)} cold runs: median {mid:.0f} ms (from {min(totals):.0f} to {max(totals):.0f}), load {min(r['load'] for r in cold):g} to {max(r['load'] for r in cold):g}")
    notes += [f"  {n}: {v:.0f} ms ({v / mid:.0%})" for n, v in stages.items()]
    notes.append(f"largest stage: {largest}; {uncovered:.0%} of the total is covered by no stage")
    figures = dict(cold_runs=len(cold), total_ms=round(mid, 1), stages_ms={n: round(v, 1) for n, v in stages.items()}, uncovered=round(uncovered, 3))
    if (max(totals) - min(totals)) / mid > 0.2:
        warnings.append(f"cold runs differ by {(max(totals) - min(totals)) / mid:.0%} of their median: read them beside the load, and repeat")
    if warm:
        again = {n: statistics.median(r["spans"][n] for r in warm) for n in plan["startup_stages"]}
        figures["first_use_ms"] = {n: round(stages[n] - again[n], 1) for n in stages}
        notes.append("first-use work (cold minus warm): " + ", ".join(f"{n} {stages[n] - again[n]:+.0f} ms" for n in stages) +
                     ". Removing a stage can only move that part to the next one")
    else:
        notes.append("no warm run: how much of each stage is first-use work (shader compilation, uploads) is not known")
    limit = plan["limits"]["startup_ms"]
    if limit is not None and max(totals) > limit:
        fails.append(f"slowest cold start-up {max(totals):.0f} ms (median {mid:.0f}), over the plan's limit of {limit:g} ms: the limit holds for every run")
    return fails, lacking, warnings, notes, figures, limit is not None


def check_pacing(entries, plan, env, t):
    fails, lacking, warnings, notes, figures, seen = [], [], [], [], {}, set()
    if not isinstance(entries, list):
        raise ReportError("pacing is a list, one entry per interaction")
    display = 1000.0 / env["refresh_hz"]
    for i, e in enumerate(entries):
        where = f"pacing[{i}]"
        need(e, where, "scenario", "load_1m", "input_first_ms", "input_last_ms", "frame_t_ms")
        if e["scenario"] not in plan["pacing"] or e["scenario"] in seen:
            raise ReportError(f"{where}: the scenario {e['scenario']!r} is not in plan.pacing, or is given twice")
        seen.add(e["scenario"])
        number(e["load_1m"], f"{where}.load_1m")
        ts = series(e["frame_t_ms"], f"{where}.frame_t_ms")
        rising(ts, f"{where}.frame_t_ms")
        first, last = number(e["input_first_ms"], f"{where}.input_first_ms"), number(e["input_last_ms"], f"{where}.input_last_ms")
        if last < first or (ts and ts[0] < first):
            raise ReportError(f"{where}: input_first_ms is the first input, on the frames' clock: not after input_last_ms, and no frame before it")
        if len(ts) < t["min_frames"]:
            lacking.append(f"{e['scenario']}: {len(ts)} frames; at least {t['min_frames']:g} are needed to see a stall")
            continue
        if ts[-1] < last:
            lacking.append(f"{e['scenario']}: no frame at or after the last input ({last:g} ms; last frame {ts[-1]:g}): the final state is not shown to have been "
                           "presented, and a stall after the recording would not be seen")
            continue
        ts = [first] + ts                                           # the wait for the first frame is an interval too
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        stalls = [g for g in gaps if g > t["stall_frames"] * display]
        span = ts[-1] - ts[0]
        f = dict(frames=len(ts) - 1, first_frame_ms=round(gaps[0], 2), median_ms=round(statistics.median(gaps), 2), p95_ms=round(percentile(gaps, 0.95), 2), p99_ms=round(percentile(gaps, 0.99), 2),
                 longest_ms=round(max(gaps), 2), stalls=len(stalls), stall_share=round(sum(stalls) / span, 4), mean_fps=round(1000.0 * len(gaps) / span, 1), load_1m=e["load_1m"])
        figures[e["scenario"]] = f
        notes.append(f"{e['scenario']}: first frame {f['first_frame_ms']:g} ms after the first input; interval median {f['median_ms']:g} ms, p95 {f['p95_ms']:g}, p99 {f['p99_ms']:g}, longest {f['longest_ms']:g}; "
                     f"{f['stalls']} stalls over {t['stall_frames'] * display:.0f} ms ({f['stall_share']:.1%} of the time); mean {f['mean_fps']:g} fps, load {e['load_1m']:g}")
        if f["median_ms"] > 1.5 * display:
            warnings.append(f"{e['scenario']}: the median interval is {f['median_ms'] / display:.1f} display intervals: throttled, or below the display rate throughout")
        limit = plan["limits"]["stall_ms"]
        if limit is not None and f["longest_ms"] > limit:
            fails.append(f"{e['scenario']}: longest interval {f['longest_ms']:g} ms, over the plan's limit of {limit:g} ms (mean {f['mean_fps']:g} fps hides it)")
    lacking += [f"{name}: planned, and not timed" for name in plan["pacing"] if name not in seen]
    return fails, lacking, warnings, notes, figures, plan["limits"]["stall_ms"] is not None


CHECKS = dict(memory=check_memory, cycles=check_cycles, startup=check_startup, pacing=check_pacing)


def judge(report: dict, thresholds: dict = None) -> dict:
    """{sections: {name: {status, fails, insufficient, warnings, notes, figures}}, verdict, complete, accepted}. Pure."""
    if not isinstance(report, dict):
        raise ReportError("the report is not a JSON object")
    t = {**DEFAULTS, **(thresholds or {})}
    plan, sections = plan_of(report), {}
    for name in SECTIONS:
        if not report.get(name):
            sections[name] = dict(status="NOT MEASURED")
            continue
        fails, lacking, warnings, notes, figures, limited = CHECKS[name](report[name], plan, report["environment"], t)
        status = "FAIL" if fails else "INSUFFICIENT" if lacking else "PASS" if limited else "MEASURED"
        sections[name] = dict(status=status, fails=fails, insufficient=lacking, warnings=warnings, notes=notes, figures=figures)
    states = [s["status"] for s in sections.values()]
    verdict = ("FAIL" if "FAIL" in states else "INCOMPLETE" if "INSUFFICIENT" in states or "NOT MEASURED" in states else
               "PASS" if all(s == "PASS" for s in states) else "MEASURED")
    exceptions = [f"{item} not measured: {reason.strip()}" for item, reason in plan.get("not_applicable", {}).items()]
    return dict(tool="renderer_check.py", thresholds=t, environment=report["environment"], plan=plan, sections=sections,
                exceptions=exceptions, verdict=verdict, complete=not ({"INSUFFICIENT", "NOT MEASURED"} & set(states)),
                accepted={"PASS": True, "FAIL": False}.get(verdict))


def describe(result: dict) -> str:
    lines = [f"measured in: {result['environment']['webview']}, {result['environment']['refresh_hz']:g} Hz"]
    for name, s in result["sections"].items():
        lines.append(f"{name:8s} {s['status']}")
        for key, label in (("fails", "FAIL"), ("insufficient", "INSUFFICIENT"), ("warnings", "WARNING"), ("notes", "note")):
            lines += [f"  {label}: {text}" for text in s.get(key, [])]
    lines += [f"EXCEPTION: {text}" for text in result["exceptions"]]
    left = [f"{n} {s['status']}" for n, s in result["sections"].items() if s["status"] not in ("PASS", "MEASURED")]
    said = {"MEASURED": ": complete, and not accepted: sections without their limits in the plan are figures; the owner states the limits", "PASS": ""}
    lines.append("RENDERER_CHECK " + result["verdict"] + (": " + ", ".join(left) if left else said[result["verdict"]]))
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

    def case(name, change, section, want, text=None, verdict=None, **thresholds):
        result = judge(changed(change), thresholds)
        s = result["sections"][section]
        said = " | ".join(s.get("fails", []) + s.get("insufficient", []) + s.get("warnings", []) + s.get("notes", []))
        if s["status"] != want or (text and text not in said):
            failures.append(f"{name}: {s['status']} ({said}), expected {want}" + (f" with {text!r}" if text else ""))
        want_verdict = verdict or {"FAIL": "FAIL", "INSUFFICIENT": "INCOMPLETE", "NOT MEASURED": "INCOMPLETE"}.get(want)
        if want_verdict and result["verdict"] != want_verdict:
            failures.append(f"{name}: verdict {result['verdict']}, expected {want_verdict}")

    def refused(name, change, text):
        try:
            judge(changed(change))
            failures.append(f"{name}: accepted")
        except ReportError as e:
            if text not in str(e):
                failures.append(f"{name}: refused with {e}")

    def limits(r, **kw):
        r["plan"]["limits"].update(kw)

    whole = judge(EXAMPLE)
    if (whole["verdict"] != "MEASURED" or whole["complete"] is not True or whole["accepted"] is not None or whole["exceptions"]
            or any(s["status"] != "MEASURED" for s in whole["sections"].values())):
        failures.append("the example is complete and not accepted: " + describe(whole))
    all_limits = dict(editor_mb=600, editors_mb={"2": 1000}, cycle_growth_mb=20, startup_ms=1000, stall_ms=50)
    inside = judge(changed(lambda r: limits(r, **all_limits)))
    if inside["verdict"] != "PASS" or inside["accepted"] is not True or not inside["complete"]:
        failures.append("the example inside the owner's limits is not a PASS")
    for section in SECTIONS:
        case(f"{section} absent", lambda r, s=section: r.pop(s), section, "NOT MEASURED")
        case(f"{section} empty", lambda r, s=section: r.update({s: {} if s in ("memory", "startup") else []}), section, "NOT MEASURED")
    nothing = judge({"plan": EXAMPLE["plan"], "environment": EXAMPLE["environment"]})
    if nothing["complete"] or nothing["accepted"] is not None or nothing["verdict"] != "INCOMPLETE":
        failures.append("a plan with no measurement is incomplete and not accepted")
    over = judge(changed(lambda r: (limits(r, editor_mb=400), r.pop("pacing"))))
    if over["verdict"] != "FAIL" or over["accepted"] is not False or over["complete"]:
        failures.append("a failure in an incomplete report is not accepted and not complete")

    # plan and environment
    refused("no plan", lambda r: r.pop("plan"), "has no 'plan'")
    refused("a plan without one editor", lambda r: r["plan"].update(instances=[2, 4]), "includes 1")
    refused("a plan without open and close cycles", lambda r: r["plan"].update(cycles={"context-loss": 5}), 'includes "open-close"')

    def one_editor(r, reason=None):
        r["plan"].update(instances=[1])
        r["memory"]["idle"].pop(1)
        if reason is not None:
            r["plan"]["not_applicable"] = {"instances": reason}

    def no_loss(r, reason=None):
        r["plan"]["cycles"].pop("context-loss")
        r["cycles"].pop(1)
        if reason is not None:
            r["plan"]["not_applicable"] = {"context-loss": reason}
    refused("a plan that leaves out several instances", one_editor, "measure a second")
    refused("a plan that leaves out context loss", no_loss, "force losses and count them")
    refused("an exception without its reason", lambda r: one_editor(r, " "), "needs its reason in words")
    refused("an exception beside its measurement", lambda r: r["plan"].update(not_applicable={"instances": "the host opens one editor"}), "keep one")
    refused("something that cannot be declared away", lambda r: r["plan"].update(not_applicable={"pacing": "no time for it"}), "cannot be declared away")
    for name, change, item in (("one editor, with its reason", lambda r: one_editor(r, "the host opens one editor per session"), "instances"),
                               ("no recovery, with its reason", lambda r: no_loss(r, "the editor documents a loss as unrecoverable"), "context-loss")):
        result = judge(changed(change))
        if result["verdict"] != "MEASURED" or len(result["exceptions"]) != 1 or item not in result["exceptions"][0]:
            failures.append(f"{name}: {result['verdict']}, exceptions {result['exceptions']}")
    refused("two cycles are not a series", lambda r: r["plan"]["cycles"].update({"open-close": 2}), "at least 3")
    refused("no stages", lambda r: r["plan"].update(startup_stages=[]), "at least one")
    refused("a limit left out", lambda r: r["plan"]["limits"].pop("stall_ms"), "has no 'stall_ms'")
    refused("a limit of zero", lambda r: limits(r, editor_mb=0), "plan.limits.editor_mb")
    refused("a hidden session", lambda r: r["environment"].update(visible=False), "Measure on screen")
    refused("visibility not recorded", lambda r: r["environment"].pop("visible"), "has no 'visible'")
    refused("the WebView not named", lambda r: r["environment"].update(webview=" "), "names the WebView")
    refused("no refresh rate", lambda r: r["environment"].pop("refresh_hz"), "has no 'refresh_hz'")

    # memory
    idle = lambda r, i=0: r["memory"]["idle"][i]
    case("a snapshot", lambda r: idle(r).update(t_s=[0], mb=[510]), "memory", "INSUFFICIENT", "a snapshot can sit inside the load transient")
    case("many samples in two seconds", lambda r: idle(r).update(t_s=[i / 6 for i in range(12)]), "memory", "INSUFFICIENT", "at least 10 over 10 s")
    case("a series still falling", lambda r: idle(r).update(mb=[900 - 30 * i for i in range(12)]), "memory", "INSUFFICIENT", "not settled")
    case("a planned instance count not measured", lambda r: r["memory"]["idle"].pop(1), "memory", "INSUFFICIENT", "2 editors: planned, and not measured")
    case("the transient is reported apart", lambda r: None, "memory", "MEASURED", "510 MB settled, peak 700 MB (190 MB transient)")
    case("the cost of a further editor", lambda r: None, "memory", "MEASURED", "each editor after the first costs 440 MB at 2 editors")
    case("over the owner's limit", lambda r: limits(r, editor_mb=400), "memory", "FAIL", "over the plan's limit of 400 MB")
    case("inside the owner's limits for one and for two", lambda r: limits(r, editor_mb=600, editors_mb={"2": 1000}), "memory", "PASS")
    case("a limit for one editor does not judge two", lambda r: limits(r, editor_mb=600), "memory", "MEASURED", "no budget stated for 2 editors together")
    case("two editors over their budget together", lambda r: limits(r, editor_mb=600, editors_mb={"2": 900}), "memory", "FAIL", "2 editors hold 950 MB together, over the plan's budget of 900 MB")
    case("a budget for several without one for one", lambda r: limits(r, editors_mb={"2": 900}), "memory", "FAIL", "over the plan's budget of 900 MB")
    refused("a budget for a count that is not planned", lambda r: limits(r, editors_mb={"4": 2000}), "a planned count of two or more")
    refused("a budget for one editor in the wrong place", lambda r: limits(r, editors_mb={"1": 600}), "one editor is editor_mb")
    refused("a budget that is not a map", lambda r: limits(r, editors_mb=2000), "maps an editor count")
    case("490 MB attributed to an editor that holds 400", lambda r: r["memory"]["classes"][0].update(freed_mb=394, estimated_mb=394), "memory", "INSUFFICIENT", "490 MB was freed from an editor that holds 400 MB")
    case("attribution a little over, inside its own threshold", lambda r: r["memory"]["classes"][0].update(freed_mb=320, estimated_mb=320), "memory", "MEASURED")
    refused("a class given twice", lambda r: r["memory"]["classes"][1].update({"class": "Model textures "}), "given twice")
    refused("a class without a name", lambda r: r["memory"]["classes"][1].update({"class": ""}), "unnamed")
    case("memory nobody listed", lambda r: r["memory"]["classes"].pop(0), "memory", "INSUFFICIENT", "is held by nothing that was freed")
    case("more freed than the editor holds", lambda r: r["memory"]["classes"][0].update(freed_mb=600, estimated_mb=600), "memory", "INSUFFICIENT", "counted in two classes or two processes")
    case("no attribution at all", lambda r: r["memory"].update(classes=[]), "memory", "INSUFFICIENT", "not what holds it")
    case("a step read too soon", lambda r: r["memory"]["classes"][0].update(held_s=0.5), "memory", "INSUFFICIENT", "hold at least 3 s")
    case("an estimate that does not describe its class", lambda r: r["memory"]["classes"][1].update(freed_mb=90, estimated_mb=24), "memory", "MEASURED", "90 MB freed against 24 MB estimated")
    case("a class without an estimate", lambda r: r["memory"]["classes"][1].update(estimated_mb=None), "memory", "MEASURED", "30 MB freed, no estimate")
    refused("a floor above the editor", lambda r: r["memory"].update(floor_mb=900), "not below the one-editor figure")
    refused("time stamps out of order", lambda r: idle(r).update(t_s=[0, 2, 1] + list(range(3, 12))), "must increase")
    refused("series of different lengths", lambda r: idle(r)["mb"].pop(), "differ in length")
    refused("an unknown figure written as zero", lambda r: idle(r)["mb"].__setitem__(3, 0), "must be a number of at least")
    refused("an unknown figure written as null", lambda r: idle(r)["mb"].__setitem__(3, None), "must be a number")
    refused("no load beside the figure", lambda r: idle(r).pop("load_1m"), "has no 'load_1m'")
    refused("an instance count outside the plan", lambda r: idle(r, 1).update(instances=8), "not in plan.instances")

    # cycles
    cyc = lambda r: r["cycles"][0]
    growing = lambda r: cyc(r).update(after_mb=[150, 160, 172, 181, 195])
    case("growth per cycle is a figure without a limit", growing, "cycles", "MEASURED", "+35 MB between the second and the last (+11.7 MB a cycle)")
    case("growth per cycle over the owner's limit", lambda r: (growing(r), limits(r, cycle_growth_mb=20)), "cycles", "FAIL", "35 MB more after cycle 5 than after cycle 2")
    case("the first cycle may cost more", lambda r: (cyc(r).update(after_mb=[400, 131, 132, 131, 132]), limits(r, cycle_growth_mb=20)), "cycles", "PASS")
    case("a budget of no growth, with growth", lambda r: limits(r, cycle_growth_mb=0), "cycles", "FAIL", "over the plan's limit of 0 MB")
    case("a budget of no growth, with none", lambda r: (cyc(r).update(after_mb=[150, 131, 131, 131, 131]), limits(r, cycle_growth_mb=0)), "cycles", "PASS")
    loss = lambda r: r["cycles"][1]
    case("context loss counted, recovery not shown", lambda r: loss(r).pop("recovery"), "cycles", "INSUFFICIENT", "no recovery evidence")
    case("context loss says what counts are not", lambda r: None, "cycles", "MEASURED", "do not show that the editor came back")
    case("matching views after a loss nobody observed", lambda r: loss(r)["recovery"].update(losses_observed=[1, 0, 1], restorations_observed=[1, 0, 1]), "cycles", "INSUFFICIENT", "no context loss observed in cycle 2")
    case("no loss observed in any cycle", lambda r: loss(r)["recovery"].update(losses_observed=[0, 0, 0], restorations_observed=[0, 0, 0]), "cycles", "INSUFFICIENT", "no context loss observed in cycle 1, 2, 3")
    case("a restoration without a loss", lambda r: loss(r)["recovery"].update(losses_observed=[1, 0, 1], restorations_observed=[1, 1, 1]), "cycles", "INSUFFICIENT", "cycle 2 observed 0 lost and 1 restored")
    case("two losses counted as one cycle", lambda r: loss(r)["recovery"].update(losses_observed=[1, 2, 1], restorations_observed=[1, 2, 1]), "cycles", "INSUFFICIENT", "cycle 2 observed 2 lost and 2 restored")
    case("more restorations than losses", lambda r: loss(r)["recovery"].update(restorations_observed=[1, 1, 2]), "cycles", "INSUFFICIENT", "cycle 3 observed 1 lost and 2 restored")
    case("a loss the context did not come back from", lambda r: (loss(r)["recovery"].update(restorations_observed=[1, 1, 0]), limits(r, cycle_growth_mb=20)), "cycles", "FAIL", "not restored after the loss of cycle 3")
    refused("recovery without the observed events", lambda r: loss(r)["recovery"].pop("losses_observed"), "losses_observed")
    refused("recovery without the observed restorations", lambda r: loss(r)["recovery"].pop("restorations_observed"), "restorations_observed")
    refused("observed events for fewer cycles", lambda r: loss(r)["recovery"].update(losses_observed=[1, 1]), "one count per completed cycle")
    refused("an observed loss that is true", lambda r: loss(r)["recovery"].update(losses_observed=[True, 1, 1]), "must be an integer")
    case("a loss after which no view was compared", lambda r: loss(r)["recovery"].update(views_compared=[4, 0, 4], views_matching=[4, 0, 4]), "cycles", "INSUFFICIENT", "no views compared after loss 2")
    case("a loss after which no parameter was compared", lambda r: loss(r)["recovery"].update(parameters_compared=[0, 0, 0], parameters_matching=[0, 0, 0]), "cycles", "INSUFFICIENT", "no parameters compared after loss 1, 2, 3")
    case("parameters lost with the context", lambda r: loss(r)["recovery"].update(parameters_matching=[12, 12, 9]), "cycles", "FAIL", "parameters differ after loss 3")
    case("a black editor after a loss", lambda r: (loss(r)["recovery"].update(views_matching=[0, 4, 4]), limits(r, cycle_growth_mb=20)), "cycles", "FAIL", "views differ after loss 1")
    refused("more matching than compared", lambda r: loss(r)["recovery"].update(views_matching=[5, 4, 4]), "more views matching than compared")
    refused("recovery counts for fewer cycles", lambda r: loss(r)["recovery"].update(views_compared=[4, 4]), "one count per completed cycle")
    refused("a recovery count that is true", lambda r: loss(r)["recovery"].update(views_matching=[True, 4, 4]), "must be an integer")
    case("growth after a context loss", lambda r: (r["cycles"][1].update(after_mb=[530, 560, 610]), limits(r, cycle_growth_mb=20)), "cycles", "FAIL", "context-loss: 50 MB more")
    case("helpers kept by closed editors", lambda r: cyc(r).update(helpers_after=[1, 2, 3, 4, 5]), "cycles", "FAIL", "closed editors keep their processes")
    case("fewer cycles than planned", lambda r: cyc(r).update(completed=3, after_mb=[150, 131, 132], helpers_after=[1, 1, 1]), "cycles", "INSUFFICIENT", "3 of the 5 planned")
    case("a planned kind not run", lambda r: r["cycles"].pop(1), "cycles", "INSUFFICIENT", "context-loss: planned, and not run")
    refused("a kind outside the plan", lambda r: cyc(r).update(kind="reload"), "not in plan.cycles")
    refused("fewer readings than cycles", lambda r: cyc(r)["after_mb"].pop(), "one value per completed cycle")
    refused("a helper count that is not a count", lambda r: cyc(r)["helpers_after"].__setitem__(0, 1.5), "must be an integer")

    # start-up
    run = lambda r, i=0: r["startup"]["runs"][i]
    case("one run is not a figure", lambda r: r["startup"].update(runs=r["startup"]["runs"][:1]), "startup", "INSUFFICIENT", "1 cold runs")
    case("warm runs do not count as cold", lambda r: [x.update(cold=False) for x in r["startup"]["runs"][1:]], "startup", "INSUFFICIENT", "1 cold runs")
    case("the stages are reported, largest named", lambda r: None, "startup", "MEASURED", "largest stage: fetch and decode")
    case("a decomposition that does not explain the total", lambda r: [x.update(total_ms=x["total_ms"] + 600) for x in r["startup"]["runs"]], "startup", "INSUFFICIENT", "covered by no stage")
    case("over the owner's limit", lambda r: limits(r, startup_ms=500), "startup", "FAIL", "over the plan's limit of 500 ms")

    def slower(r, i, extra):
        run(r, i)["total_ms"] += extra
        run(r, i)["stages"][2]["end_ms"] += extra
    case("runs that disagree", lambda r: slower(r, 1, 470), "startup", "MEASURED", "read them beside the load")
    case("one slow run over a limit the median meets", lambda r: (slower(r, 1, 470), limits(r, startup_ms=1000)), "startup", "FAIL", "slowest cold start-up 1400 ms (median 900)")
    case("one cold run nobody explained", lambda r: run(r, 0).update(total_ms=2900), "startup", "INSUFFICIENT", "run 1 (cold): 70% of its 2900 ms is covered by no stage")
    case("the same, inside the owner's limit", lambda r: (run(r, 0).update(total_ms=2900), limits(r, startup_ms=5000)), "startup", "INSUFFICIENT", "run 1 (cold)")
    case("no warm run is said", lambda r: None, "startup", "MEASURED", "no warm run")

    def with_warm(r):
        r["startup"]["runs"].append({"cold": False, "load_1m": 1.4, "total_ms": 500, "stages": [
            {"name": "fetch and decode", "start_ms": 20, "end_ms": 320}, {"name": "environment", "start_ms": 320, "end_ms": 340},
            {"name": "first frame", "start_ms": 340, "end_ms": 500}]})
    case("first-use work from a warm run", with_warm, "startup", "MEASURED", "environment +160 ms")
    case("a warm run nobody explained", lambda r: (with_warm(r), run(r, 3).update(total_ms=4000)), "startup", "INSUFFICIENT", "run 4 (warm): 88% of its 4000 ms")
    refused("a stage outside the plan", lambda r: run(r)["stages"][0].update(name="magic"), "not in plan.startup_stages")
    refused("a planned stage missing", lambda r: run(r)["stages"].pop(1), "lacks the planned stages: environment")
    refused("overlapping stages", lambda r: run(r)["stages"][1].update(start_ms=100), "overlap the stage before it")
    refused("a stage that ends after the total", lambda r: run(r)["stages"][2].update(end_ms=5000), "end after total_ms")
    refused("cold not stated", lambda r: run(r).update(cold=None), "must be true")
    refused("no load beside a start-up", lambda r: run(r).pop("load_1m"), "has no 'load_1m'")

    # pacing
    pace = lambda r: r["pacing"][0]
    smooth = [round(i * 1000 / 60, 3) for i in range(180)]
    stalled = smooth[:90] + [x + 400 for x in smooth[90:]]
    case("a stall the mean hides", lambda r: pace(r).update(frame_t_ms=stalled), "pacing", "MEASURED", "longest 416.67; 1 stalls over 50 ms")
    case("the same over the owner's limit", lambda r: (pace(r).update(frame_t_ms=stalled), limits(r, stall_ms=100)), "pacing", "FAIL", "hides it")
    if judge(changed(lambda r: pace(r).update(frame_t_ms=stalled)))["sections"]["pacing"]["figures"]["orbit"]["mean_fps"] < 50:
        failures.append("the stalled example should still average above 50 fps: that is the point of the test")
    late = [x + 500 for x in smooth]
    case("a stall before the first frame", lambda r: pace(r).update(frame_t_ms=late, input_last_ms=3400), "pacing", "MEASURED", "first frame 500 ms after the first input")
    case("the same over the owner's limit", lambda r: (pace(r).update(frame_t_ms=late, input_last_ms=3400), limits(r, stall_ms=100)), "pacing", "FAIL", "longest interval 500 ms")
    case("frames end before the interaction does", lambda r: pace(r).update(input_last_ms=5000), "pacing", "INSUFFICIENT", "no frame at or after the last input")
    case("frames may stop once the final state is shown", lambda r: pace(r).update(input_last_ms=2983), "pacing", "MEASURED")
    refused("no interaction boundary", lambda r: pace(r).pop("input_first_ms"), "has no 'input_first_ms'")
    refused("no end of the interaction", lambda r: pace(r).pop("input_last_ms"), "has no 'input_last_ms'")
    refused("a frame before the first input", lambda r: pace(r).update(input_first_ms=100), "no frame before it")
    refused("an interaction that ends before it starts", lambda r: pace(r).update(input_first_ms=0, input_last_ms=-0.0) or pace(r).update(input_first_ms=50, input_last_ms=10, frame_t_ms=[x + 50 for x in smooth]), "not after input_last_ms")
    case("a throttled run", lambda r: pace(r).update(frame_t_ms=[i * 100.0 for i in range(180)]), "pacing", "MEASURED", "throttled, or below the display rate")
    case("too few frames", lambda r: pace(r).update(frame_t_ms=smooth[:30]), "pacing", "INSUFFICIENT", "30 frames")
    case("a planned interaction not timed", lambda r: r["plan"]["pacing"].append("knob drag"), "pacing", "INSUFFICIENT", "knob drag: planned, and not timed")
    case("inside the owner's limit", lambda r: limits(r, stall_ms=50), "pacing", "PASS")
    refused("frame times out of order", lambda r: pace(r).update(frame_t_ms=[0, 16, 16] + smooth[3:]), "must increase")
    refused("a scenario outside the plan", lambda r: pace(r).update(scenario="zoom"), "not in plan.pacing")
    refused("no load beside the frames", lambda r: pace(r).pop("load_1m"), "has no 'load_1m'")
    refused("a negative time", lambda r: pace(r)["frame_t_ms"].__setitem__(0, -5), "at least 0")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "ok.json").write_text(json.dumps(EXAMPLE))
        (tmp / "pass.json").write_text(json.dumps(changed(lambda r: limits(r, **all_limits))))
        (tmp / "thin.json").write_text(json.dumps({k: v for k, v in EXAMPLE.items() if k != "pacing"}))
        (tmp / "over.json").write_text(json.dumps(changed(lambda r: limits(r, editor_mb=100))))
        (tmp / "bad.json").write_text("{not json")
        (tmp / "list.json").write_text("[]")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            codes = [main([str(tmp / "ok.json"), "--json", str(tmp / "r.json")]), main([str(tmp / "thin.json")]), main([str(tmp / "over.json")]),
                     main([str(tmp / "bad.json")]), main([str(tmp / "absent.json")]), main([str(tmp / "list.json")]), main(["--example"]),
                     main([str(tmp / "ok.json"), "--unexplained", "0.01"]), main([str(tmp / "pass.json")])]
        if codes != [3, 1, 1, 2, 2, 2, 0, 1, 0]:
            failures.append(f"exit codes {codes}")
        for text in ("RENDERER_CHECK MEASURED: complete, and not accepted", "RENDERER_CHECK PASS", "RENDERER_CHECK INCOMPLETE: pacing NOT MEASURED", "RENDERER_CHECK FAIL: memory FAIL", "measured in: the product's WebView"):
            if text not in out.getvalue():
                failures.append(f"the text report lacks {text!r}")
        written = json.loads((tmp / "r.json").read_text())
        if written["verdict"] != "MEASURED" or written["complete"] is not True or written["accepted"] is not None or "passed" in written:
            failures.append("the JSON result")
    for line in failures:
        print("FAIL", line)
    print("renderer_check.py self-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="renderer_check.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", nargs="?", help="the measurements, as JSON")
    ap.add_argument("--self-test", action="store_true", help="run the built-in cases and exit")
    ap.add_argument("--example", action="store_true", help="print a small complete report and exit")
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
        try:
            report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        except OSError as e:
            raise ReportError(f"cannot read {args.report}: {type(e).__name__}") from None
        except ValueError as e:
            raise ReportError(f"{args.report} is not JSON: {e}") from None
        result = judge(report, {k: getattr(args, k) for k in DEFAULTS})
        print(describe(result))
        if args.json:
            Path(args.json).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    except ReportError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: cannot write the result: {type(e).__name__}", file=sys.stderr)
        return 2
    return {"PASS": 0, "MEASURED": 3}.get(result["verdict"], 1)


if __name__ == "__main__":
    sys.exit(main())
