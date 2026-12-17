#!/usr/bin/env python3
"""Hold a visual oracle to its declaration: which captures must exist and in what state, a baseline that is frozen
once and verified before every use, and comparisons whose class, thresholds and regions were declared beforehand.

  oracle_check.py captures PLAN.json RUN_DIR [--json OUT.json]
  oracle_check.py freeze   PLAN.json RUN_DIR --repeat RUN_DIR [--repeat RUN_DIR ...] --out BASELINE_DIR
  oracle_check.py declare  BASELINE_DIR --sha256 DIGEST --class A|B (--changed ASSET ... | --repeat) --out DECLARATION.json
  oracle_check.py compare  BASELINE_DIR RUN_DIR --sha256 DIGEST --declaration DECLARATION.json --declared DIGEST
                           [--crops DIR] [--json OUT.json]
  oracle_check.py --example-plan | --example-run     print a small plan, or the record a harness writes
  oracle_check.py --self-test

PLAN.json is written before anything is captured, from the product's cameras, controls and editor sizes. The
captures never define what was expected.

  {"oracle": "pedal editor",
   "evidence": "browser-harness" | "target-webview" | "real-host",
   "controls": ["gain", "bypass"],                     every control and state of the product
   "views": [{"name": "front_default",                 letters, digits, - and _
              "camera": "front",                       any JSON value: a preset name, or position and target
              "controls": {"gain": 0.5, "bypass": false},     EVERY declared control, in every view
              "editor": [720, 540], "pixel_ratio": 2,  the capture is editor x pixel_ratio pixels
              "regions": [{"name": "led", "box": [x, y, w, h]}],     capture pixels; each gets its own verdict
              "same_pixels_as": "other_view"}],        only where two states must look alike
   "class_b": {"max_share": 0.1, "code": 8, "max_patch": 16, "max_p999": 8, "review": 2} | null,
   "regions_not_needed": "reason",                     only when no view has a region and class B is used
   "background": {"colour": "#45484a", "tolerance": 3}}        optional: class B does not count pixels of this colour
                                                       add "mask_from": "reference-only" and a "reason" to mask from
                                                       the baseline alone (see compare)

evidence says where the captures come from, and it is part of the oracle: a desktop browser harness, the
product's WebView in a test host, or the plug-in in a real host. One never stands for another. class_b holds the
bounded-difference thresholds of image_compare.py (its --help defines them); none has a default here, and null
means only identical comparisons can be made against this oracle.

RUN_DIR holds the PNGs of one capture run and captures.json, written by the harness as it captures:

  {"evidence": "target-webview",
   "runtime": {"name": "WKWebView", "version": "..."},
   "renderer": {"library": "three.js 0.187", "gl": "the WebGL renderer string"},
   "assets": {"model.glb": "<sha256>", "page bundle": "<sha256>", ...},    what the rendering depends on
   "session": {"visible": true},
   "captures": [{"view": "front_default", "file": "front_default.png", "camera": "front",
                 "controls": {"gain": 0.5, "bypass": false}, "editor": [720, 540], "pixel_ratio": 2,
                 "errors": []}],
   "declaration": "<sha256 of the declaration>"}       only in a run that will be compared (see declare)

camera, controls, editor and pixel_ratio are what the harness READ BACK from the page when it captured, not a
copy of the plan; errors are the page's console errors and failed requests during that capture.

Everything in captures.json is the harness's own statement. This tool checks that the statements are complete,
agree with the plan and with the pixels, and match between runs; it cannot see which browser or WebView made a
PNG, or whether a digest is that of the file that was loaded. A harness that computes them itself, from the
running page and the files it served, is what makes them worth having.

captures  judges one run against the plan.
  INCOMPLETE  an expected view has no capture.
  FAIL        a view captured twice, or two records with one file; a capture the plan does not have, or a PNG no
              record names; a record whose camera, controls, editor or pixel_ratio differ from the plan's; another
              evidence level than the plan's; page errors; an unreadable PNG; a size that is not editor x
              pixel_ratio; an image of one colour; a hidden session; a runtime, renderer or asset not identified;
              two views with different declared state and identical pixels (the state was not applied, or the
              previous view's state was kept), unless the plan says same_pixels_as; and the reverse.

freeze    makes the baseline, once. RUN_DIR and every --repeat run must pass `captures`, come from the same
          runtime, renderer and assets, and be pixel-identical view by view: a capture that does not repeat
          cannot be a reference. A repeat is another run from a fresh process, in another folder; the same
          folder twice is refused, and a copied folder cannot be told from a real repeat: do not make one.
          BASELINE_DIR must not exist; there is no option to overwrite, and the folder and its files are
          written read-only. It holds the plan, captures.json, the PNGs and SHA256SUMS (the format milestone.py
          reads). The digest of SHA256SUMS is printed: record it where the baseline cannot rewrite it (the
          milestone manifest's oracle entry, the owner's acceptance record). A changed oracle is a new directory
          and a new digest, never an update.

declare   writes, once, what a candidate is and how it will be judged: the comparison class (A: must not touch
          pixels; B: may move them, inside the frozen plan's thresholds) and the assets it changes, or that it is
          a repeat that changes nothing. It prints the declaration's digest. BEFORE capturing the candidate,
          record that digest where the run cannot rewrite it: as file evidence in the phase's milestone manifest
          (milestone.py), in a commit, or in the review. The harness copies it into captures.json.
          What this establishes: `compare` judges by the declaration whose digest you give it, and refuses a run
          that cites another. Editing the class in the run's record or in the declaration file changes nothing or
          is detected. What it does not establish: WHEN the digest was recorded. A second declaration with a
          second digest is a second candidate, and only the place where you recorded the first one shows it.

compare   judges a candidate run against the baseline.
  1. The baseline is verified first: SHA256SUMS against --sha256, every file against SHA256SUMS, nothing extra.
     A failure is INCOMPLETE "baseline not verified", and nothing is compared.
  2. The candidate run must pass `captures` against the FROZEN plan: thresholds and regions cannot change after
     the freeze.
  3. The declaration is verified against --declared, must name this baseline, and must be the one the run
     cites. Otherwise INCOMPLETE or FAIL, and nothing is compared.
  4. The comparison must be matched: same evidence level, runtime and renderer. Assets must be identical except
     those the declaration names as changed, and each of those must really differ: a candidate that was not
     applied is not a pass.
  5. A: every view and region pixel-identical. B: the plan's class_b thresholds, for the whole view and for each
     region on its own, so a small defect is not averaged away; INCOMPLETE when the plan has neither regions nor
     regions_not_needed.
     With plan.background, the whole-view figures of class B leave out pixels that are background in the
     baseline AND in the candidate: content that appears over the background is counted. A region is always
     judged whole, without the mask. "mask_from": "reference-only", with its reason, masks from the baseline
     alone and cannot see such content. A view in which the mask leaves nothing to count is INCOMPLETE.
     Class A ignores the mask.
  PASS: inside the declared class, and no view over the review threshold.
  REVIEW: inside the figures, with views over the review threshold: their crop sheets (--crops) must be looked
  at, 1:1, before anything is concluded. Neither is the owner's acceptance of a visible change.
  The baseline is never written: no output (--json, --crops, --out) may be inside a baseline or a run folder,
  whatever path leads there, and the baseline is verified again after the comparison.

Exit status: 0 PASS; 1 FAIL or INCOMPLETE; 2 usage, or a plan or record that cannot be read; 3 REVIEW. PNGs as
image_compare.py reads them (8-bit, non-interlaced); standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import sys
import zlib
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_compare import PNGError, colour, compare_pair, png_bytes, read_png  # noqa: E402

EVIDENCE = ("browser-harness", "target-webview", "real-host")
THRESHOLDS = ("max_share", "code", "max_patch", "max_p999", "review")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.png$")
HEX = re.compile(r"^[0-9a-f]{64}$")
LIMITS = dict(max_share=100, code=255, max_patch=None, max_p999=255, review=255)       # percent; codes; pixels
IDENTICAL = dict(max_share=0, code=0, max_patch=0, max_p999=0, review=0)

EXAMPLE_PLAN = {
    "oracle": "example editor", "evidence": "browser-harness", "controls": ["gain", "bypass"],
    "views": [
        {"name": "front_default", "camera": "front", "controls": {"gain": 0.5, "bypass": False}, "editor": [40, 30], "pixel_ratio": 2,
         "regions": [{"name": "led", "box": [60, 10, 10, 10]}]},
        {"name": "front_gain_max", "camera": "front", "controls": {"gain": 1.0, "bypass": False}, "editor": [40, 30], "pixel_ratio": 2,
         "regions": [{"name": "led", "box": [60, 10, 10, 10]}]},
        {"name": "front_bypassed", "camera": "front", "controls": {"gain": 0.5, "bypass": True}, "editor": [40, 30], "pixel_ratio": 2,
         "regions": [{"name": "led", "box": [60, 10, 10, 10]}]}],
    "class_b": {"max_share": 0.1, "code": 8, "max_patch": 16, "max_p999": 8, "review": 2},
}


def example_run(plan: dict) -> dict:
    plan = json.loads(json.dumps(plan))                              # the record never shares objects with the plan
    return {"evidence": plan["evidence"], "runtime": {"name": "the browser or WebView", "version": "its version"},
            "renderer": {"library": "the 3D library and version", "gl": "the WebGL renderer string"},
            "assets": {"model.glb": "0" * 64, "page bundle": "1" * 64}, "session": {"visible": True},
            "captures": [{"view": v["name"], "file": v["name"] + ".png", "camera": v["camera"], "controls": v["controls"],
                          "editor": v["editor"], "pixel_ratio": v["pixel_ratio"], "errors": []} for v in plan["views"]]}


class Unreadable(ValueError):
    """The plan or the run's record cannot be judged as written."""


def load(path: Path, what: str) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise Unreadable(f"cannot read {what} {path}: {type(e).__name__}") from None
    except ValueError as e:
        raise Unreadable(f"{what} {path} is not JSON: {e}") from None
    if not isinstance(data, dict):
        raise Unreadable(f"{what} {path} is not a JSON object")
    stack = [data]
    while stack:                                                     # 1e999 loads as infinity without the word
        node = stack.pop()
        if isinstance(node, float) and not math.isfinite(node):
            raise Unreadable(f"{what} {path} holds a number that is not finite")
        stack += node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
    return data


def keep_out(outputs, inputs) -> None:
    """Refuse an output that would land in a baseline or in a folder being read, whatever path leads there."""
    for what, target in outputs:
        if target is None:
            continue
        target = Path(target).resolve()
        chain = [target, *target.parents]
        for folder in inputs:
            if Path(folder).resolve() in chain:
                raise Unreadable(f"{what} {target} is inside {folder}, which this command reads: nothing is ever written there")
        for folder in chain[what == "--out":]:                      # an --out that exists is refused by its command, in its own words
            if (folder / "SHA256SUMS").is_file() and (folder / "plan.json").is_file():
                raise Unreadable(f"{what} {target} is inside the frozen baseline {folder}: nothing is ever written there")


def need(entry, where: str, *fields) -> None:
    if not isinstance(entry, dict):
        raise Unreadable(f"{where} is not an object")
    for f in fields:
        if f not in entry:
            raise Unreadable(f"{where} has no {f!r}")


def positive(value, what: str, whole=False, top=None) -> None:
    if (isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or not math.isfinite(value) or value <= 0
            or (top is not None and value > top)):
        raise Unreadable(f"{what} must be a positive {'integer' if whole else 'number'}{'' if top is None else f' of at most {top}'}, not {value!r}")


def pixels_of(view: dict) -> tuple:
    return tuple(round(n * view["pixel_ratio"]) for n in view["editor"])


def state_of(view: dict) -> str:
    return json.dumps([view["camera"], view["controls"], view["editor"], view["pixel_ratio"]], sort_keys=True)


def check_plan(plan: dict) -> dict:
    """Refuse a plan that could not hold a run to anything. Returns {view name: view}."""
    need(plan, "the plan", "oracle", "evidence", "controls", "views", "class_b")
    if plan["evidence"] not in EVIDENCE:
        raise Unreadable(f"plan.evidence must be one of {', '.join(EVIDENCE)}")
    controls = plan["controls"]
    if not isinstance(controls, list) or not controls or not all(isinstance(c, str) and c for c in controls) or len(set(controls)) != len(controls):
        raise Unreadable("plan.controls lists every control and state of the product by name, each once")
    if not isinstance(plan["views"], list) or not plan["views"]:
        raise Unreadable("plan.views lists the expected captures: at least one")
    views, states = {}, {}
    for i, v in enumerate(plan["views"]):
        where = f"plan.views[{i}]"
        need(v, where, "name", "camera", "controls", "editor", "pixel_ratio")
        if not isinstance(v["name"], str) or not NAME.match(v["name"]) or v["name"] in views:
            raise Unreadable(f"{where}.name {v['name']!r} is not a plain name, or is given twice")
        if v["camera"] in (None, "", {}, []):
            raise Unreadable(f"{where}.camera is empty: every view states its camera")
        if not isinstance(v["controls"], dict) or set(v["controls"]) != set(controls):
            given = set(v["controls"]) if isinstance(v["controls"], dict) else set()
            missing, extra = sorted(set(controls) - given), sorted(given - set(controls))
            raise Unreadable(f"{where} ({v['name']}) must state every declared control and no other: missing {missing}, undeclared {extra}. "
                             "A view that leaves a control out inherits whatever the previous capture left")
        if not isinstance(v["editor"], list) or len(v["editor"]) != 2:
            raise Unreadable(f"{where}.editor is [width, height] in CSS pixels")
        for n in v["editor"]:
            positive(n, f"{where}.editor", whole=True, top=16384)
        positive(v["pixel_ratio"], f"{where}.pixel_ratio", top=8)
        w, h = pixels_of(v)
        seen = set()
        if not isinstance(v.get("regions", []), list):
            raise Unreadable(f"{where}.regions is a list")
        for j, r in enumerate(v.get("regions", [])):
            need(r, f"{where}.regions[{j}]", "name", "box")
            box = r["box"]
            if not isinstance(r["name"], str) or not NAME.match(r["name"]) or r["name"] in seen:
                raise Unreadable(f"{where}.regions[{j}].name is not a plain name, or is given twice in this view")
            seen.add(r["name"])
            if (not isinstance(box, list) or len(box) != 4 or any(isinstance(n, bool) or not isinstance(n, int) for n in box)
                    or box[0] < 0 or box[1] < 0 or box[2] <= 0 or box[3] <= 0 or box[0] + box[2] > w or box[1] + box[3] > h):
                raise Unreadable(f"{where}.regions[{j}].box must be [x, y, w, h] in whole capture pixels inside {w} x {h}")
        state = state_of(v)
        if state in states:
            raise Unreadable(f"{where} ({v['name']}) declares the same camera, controls, editor and pixel_ratio as {states[state]}: one view, once")
        states[state] = v["name"]
        views[v["name"]] = v
    for v in views.values():
        twin = v.get("same_pixels_as")
        if twin is not None and (not isinstance(twin, str) or twin not in views or twin == v["name"]):
            raise Unreadable(f"plan view {v['name']}: same_pixels_as names no other view")
    b = plan["class_b"]
    if b is not None:
        need(b, "plan.class_b", *THRESHOLDS)
        if set(b) != set(THRESHOLDS):
            raise Unreadable(f"plan.class_b holds exactly {', '.join(THRESHOLDS)}")
        for key in THRESHOLDS:
            top = LIMITS[key]
            if (isinstance(b[key], bool) or not isinstance(b[key], (int, float)) or not math.isfinite(b[key]) or b[key] < 0
                    or (top is not None and b[key] > top)):
                raise Unreadable(f"plan.class_b.{key} must be a number from 0{'' if top is None else f' to {top}'}: thresholds are declared, "
                                 "never defaulted, and one outside its range can fail nothing")
    reason = plan.get("regions_not_needed")
    if reason is not None and (not isinstance(reason, str) or len(reason.strip()) < 10 or any(v.get("regions") for v in views.values())):
        raise Unreadable("plan.regions_not_needed is a reason in words, and only for a plan in which no view has a region")
    bg = plan.get("background")
    if bg is not None:
        need(bg, "plan.background", "colour", "tolerance")
        try:
            colour(bg["colour"])
        except (argparse.ArgumentTypeError, ValueError, AttributeError):
            raise Unreadable("plan.background.colour must be #rrggbb") from None
        if isinstance(bg["tolerance"], bool) or not isinstance(bg["tolerance"], int) or not 0 <= bg["tolerance"] <= 255:
            raise Unreadable("plan.background.tolerance must be a whole number of codes, 0 to 255")
        if bg.get("mask_from", "both") not in ("both", "reference-only"):
            raise Unreadable('plan.background.mask_from is "reference-only", or absent')
        if (bg.get("mask_from") == "reference-only") != (isinstance(bg.get("reason"), str) and len(bg["reason"].strip()) >= 10):
            raise Unreadable('plan.background: "mask_from": "reference-only" hides content that appears over the background, so it needs a '
                             '"reason" in words; a reason belongs only to it')
    return views


def uniform(image: dict) -> bool:
    first = image["rows"][0]
    return first == first[:4] * image["w"] and all(row == first for row in image["rows"])


def check_run(plan: dict, run_dir: Path) -> dict:
    """{verdict, fails, missing, notes, images: {view: decoded PNG}, record}. Reads only; pure otherwise."""
    views = check_plan(plan)
    run_dir = Path(run_dir)
    record = load(run_dir / "captures.json", "the run's record")
    need(record, "captures.json", "evidence", "runtime", "renderer", "assets", "session", "captures")
    fails, missing, notes, images = [], [], [], {}
    if record["evidence"] not in EVIDENCE:
        raise Unreadable(f"captures.json evidence must be one of {', '.join(EVIDENCE)}")
    if record["evidence"] != plan["evidence"]:
        fails.append(f"mismatched evidence: the run is {record['evidence']}, the plan's oracle is {plan['evidence']}: one does not stand for the other")
    for part, fields in (("runtime", ("name", "version")), ("renderer", ("library", "gl"))):
        for f in fields:
            value = record[part].get(f) if isinstance(record[part], dict) else None
            if not isinstance(value, str) or not value.strip():
                fails.append(f"invalid run: {part}.{f} is not recorded: captures without their {part} cannot be matched with any other")
    assets = record["assets"]
    if not isinstance(assets, dict) or not assets or not all(isinstance(d, str) and HEX.match(d) for d in assets.values()):
        fails.append("invalid run: assets must name what the rendering depends on (model, page bundle, environment), each with its sha256")
    if not isinstance(record["session"], dict) or record["session"].get("visible") is not True:
        fails.append("invalid run: session.visible is not true: a hidden or locked session does not render what a user sees")
    if not isinstance(record["captures"], list):
        raise Unreadable("captures.json captures is a list")
    by_view, files = {}, {}
    for i, c in enumerate(record["captures"]):
        need(c, f"captures[{i}]", "view", "file", "camera", "controls", "editor", "pixel_ratio", "errors")
        if not isinstance(c["file"], str) or not FILE.match(c["file"]):
            raise Unreadable(f"captures[{i}].file must be a plain PNG file name inside the run's folder, not {c['file']!r}")
        if not isinstance(c["view"], str):
            raise Unreadable(f"captures[{i}].view is the name of a view")
        by_view.setdefault(c["view"], []).append(c)
        files.setdefault(c["file"], []).append(c["view"])
    for name in sorted(set(by_view) - set(views)):
        fails.append(f"unexpected capture: {name} is not a view of the plan; the plan defines the set, the run does not add to it")
    for file, owners in sorted(files.items()):
        if len(owners) > 1:
            fails.append(f"duplicate capture: {file} is the file of {len(owners)} records ({', '.join(map(str, owners))})")
    for stray in sorted(p.name for p in run_dir.glob("*.png") if p.name not in files):
        fails.append(f"unexpected capture: {stray} is in the run's folder and no record names it")
    for name, view in views.items():
        got = by_view.get(name, [])
        if not got:
            missing.append(f"missing capture: {name}")
            continue
        if len(got) > 1:
            fails.append(f"duplicate capture: {name} was captured {len(got)} times; which one is the view?")
            continue
        c = got[0]
        differs = [k for k in ("camera", "controls", "editor", "pixel_ratio") if c[k] != view[k]]
        if differs:
            fails.append(f"mismatched capture: {name} was captured with another {', '.join(differs)} than the plan declares "
                         f"({'; '.join(f'{k}: {json.dumps(c[k])} against {json.dumps(view[k])}' for k in differs)})")
        if not isinstance(c["errors"], list):
            raise Unreadable(f"capture {name}: errors is the list of page errors during the capture (empty when there were none)")
        if c["errors"]:
            fails.append(f"invalid capture: {name} was taken with {len(c['errors'])} page error(s): {str(c['errors'][0])[:120]}")
        try:
            image = read_png(run_dir / c["file"])
        except (PNGError, OSError, zlib.error, ValueError) as e:
            fails.append(f"invalid capture: {name} ({c['file']}) cannot be read: {str(e) or type(e).__name__}")
            continue
        if (image["w"], image["h"]) != pixels_of(view):
            fails.append(f"mismatched capture: {name} is {image['w']} x {image['h']} pixels; editor x pixel_ratio is {' x '.join(map(str, pixels_of(view)))}")
        elif uniform(image):
            fails.append(f"invalid capture: {name} is one colour: nothing was rendered")
        else:
            images[name] = image
    by_pixels = {}
    for name, image in images.items():
        by_pixels.setdefault(image["pixel_sha256"], []).append(name)
    group = {name: name for name in views}                           # views declared alike, directly or through another

    def root(name):
        while group[name] != name:
            name = group[name]
        return name
    for name, view in views.items():
        if view.get("same_pixels_as"):
            group[root(name)] = root(view["same_pixels_as"])
    for names in by_pixels.values():
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if root(a) != root(b):
                    fails.append(f"duplicate capture: {a} and {b} declare different states and have identical pixels: a state was not applied, or the "
                                 "previous view's state was kept. If they must look alike, the plan says same_pixels_as")
    for name, view in views.items():
        twin = view.get("same_pixels_as")
        if twin and name in images and twin in images and images[name]["pixel_sha256"] != images[twin]["pixel_sha256"]:
            fails.append(f"mismatched capture: {name} is declared same_pixels_as {twin}, and differs")
    notes.append(f"{len(images)} of {len(views)} expected views captured and valid; evidence {record['evidence']}")
    verdict = "FAIL" if fails else "INCOMPLETE" if missing else "PASS"
    return dict(verdict=verdict, fails=fails, missing=missing, notes=notes, images=images, record=record)


def identity(record: dict) -> dict:
    return dict(evidence=record["evidence"], runtime=record["runtime"], renderer=record["renderer"])


def digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def freeze(plan_path: Path, run_dir: Path, repeats: list, out: Path) -> dict:
    plan = load(plan_path, "the plan")
    out = Path(out)
    keep_out([("--out", out)], [run_dir, *repeats])
    if out.exists() or out.is_symlink():
        return dict(verdict="FAIL", fails=[f"{out} exists: a baseline is frozen once and never overwritten or regenerated. A changed oracle is a new "
                                           "folder with a new digest, accepted again"], missing=[], notes=[])
    first = check_run(plan, run_dir)
    fails, missing = list(first["fails"]), list(first["missing"])
    if not repeats:
        fails.append("no --repeat run: a capture that was not shown to repeat cannot be a reference")
    folders = [Path(f).resolve() for f in (run_dir, *repeats)]
    if len(set(folders)) != len(folders):
        fails.append("a --repeat is the same folder as the run or as another repeat: a run repeats nothing by being read twice")
    for n, folder in enumerate(repeats, 2):
        again = check_run(plan, folder)
        fails += [f"run {n}: {t}" for t in again["fails"]]
        missing += [f"run {n}: {t}" for t in again["missing"]]
        if identity(again["record"]) != identity(first["record"]) or again["record"]["assets"] != first["record"]["assets"]:
            fails.append(f"run {n} comes from another runtime, renderer or assets than the first: a repeat repeats everything")
        for name, image in first["images"].items():
            other = again["images"].get(name)
            if other is not None and other["pixel_sha256"] != image["pixel_sha256"]:
                fails.append(f"not repeatable: {name} differs between run 1 and run {n}; find what varies (time, animation, load order) before freezing")
    if fails or missing:
        return dict(verdict="FAIL" if fails else "INCOMPLETE", fails=fails, missing=missing, notes=first["notes"])
    out.mkdir(parents=True)
    names = ["plan.json", "captures.json"] + sorted(c["file"] for c in first["record"]["captures"])
    shutil.copyfile(plan_path, out / "plan.json")
    for name in names[1:]:
        shutil.copyfile(Path(run_dir) / name, out / name)
    (out / "SHA256SUMS").write_text("".join(f"{digest(out / name)}  {name}\n" for name in names), encoding="utf-8")
    for name in names + ["SHA256SUMS"]:
        (out / name).chmod(0o444)
    out.chmod(0o555)
    return dict(verdict="PASS", fails=[], missing=[], sha256=digest(out / "SHA256SUMS"), baseline=str(out),
                notes=first["notes"] + [f"{len(repeats) + 1} runs pixel-identical; {len(names)} files frozen"])


def verify_baseline(baseline: Path, expected: str) -> list:
    """Reasons the baseline cannot be trusted; empty when it is the one that was frozen."""
    baseline = Path(baseline)
    sums = baseline / "SHA256SUMS"
    if not sums.is_file():
        return [f"{sums} is missing"]
    if not HEX.match(expected or ""):
        return ["--sha256 is not a sha256 digest: give the digest printed by `freeze`, from where it was recorded"]
    if digest(sums) != expected:
        return ["SHA256SUMS is not the file whose digest was recorded at the freeze: the baseline was changed or regenerated"]
    listed, problems = {}, []
    for line in sums.read_text(encoding="utf-8").splitlines():
        parts = line.split(None, 1)
        if len(parts) != 2 or not HEX.match(parts[0]):
            return ["SHA256SUMS has a line that is not '<sha256>  <name>'"]
        listed[parts[1].strip()] = parts[0]
    for name, want in listed.items():
        target = baseline / name
        if "/" in name or not target.is_file():
            problems.append(f"{name} is listed and missing")
        elif digest(target) != want:
            problems.append(f"{name} changed since the freeze")
    problems += [f"{p.name} is in the baseline and was not frozen" for p in sorted(baseline.iterdir()) if p.name != "SHA256SUMS" and p.name not in listed]
    if "plan.json" not in listed or "captures.json" not in listed:
        problems.append("the frozen plan or record is not listed")
    return problems


def declare(baseline: Path, expected: str, cls: str, changed: list, repeat: bool, out: Path) -> dict:
    """Write the declaration of one candidate, once. Returns its digest."""
    out = Path(out)
    keep_out([("--out", out)], [baseline])
    if cls not in ("A", "B"):
        raise Unreadable("--class is A (must not touch pixels) or B (may move pixels, inside the plan's thresholds)")
    if not all(isinstance(n, str) and n for n in changed) or len(set(changed)) != len(changed):
        raise Unreadable("--changed names an asset the candidate changes, each once, by the name used in assets")
    if bool(changed) == bool(repeat):
        raise Unreadable("name the changed assets with --changed, or declare a run that changes nothing with --repeat; not both, not neither")
    if repeat and cls != "A":
        raise Unreadable("a repeat changes nothing, so its class is A")
    broken = verify_baseline(baseline, expected)
    if broken:
        return dict(verdict="INCOMPLETE", fails=[], missing=[f"baseline not verified: {t}" for t in broken] + ["nothing was declared"], notes=[])
    if cls == "B" and load(Path(baseline) / "plan.json", "the frozen plan")["class_b"] is None:
        raise Unreadable("the frozen plan declares no class_b thresholds: only class A can be judged against this oracle")
    if out.exists() or out.is_symlink():
        return dict(verdict="FAIL", fails=[f"{out} exists: a declaration is written once. Another class or another change is another candidate, "
                                           "with its own declaration and its own digest"], missing=[], notes=[])
    out.write_text(json.dumps({"kind": "oracle-declaration", "baseline": expected, "class": cls, "changed": sorted(changed), "repeat": bool(repeat)},
                              indent=1) + "\n", encoding="utf-8")
    out.chmod(0o444)
    return dict(verdict="PASS", fails=[], missing=[], notes=[], declaration=str(out), declared=digest(out))


def declared(path: Path, expected: str, baseline_digest: str) -> tuple:
    """(reasons the declaration cannot be used, class, changed assets)."""
    if path is None or not Path(path).is_file():
        return [f"the declaration {path} is missing: a candidate is declared before it is captured (`declare`)"], None, []
    if not HEX.match(expected or ""):
        return ["--declared is not a sha256 digest: give the digest printed by `declare`, from where it was recorded before the capture"], None, []
    if digest(path) != expected:
        return ["the declaration is not the file whose digest was recorded: its class or its changed assets were edited, or it is another declaration"], None, []
    d = load(path, "the declaration")
    need(d, "the declaration", "kind", "baseline", "class", "changed", "repeat")
    if (d["kind"] != "oracle-declaration" or d["class"] not in ("A", "B") or not isinstance(d["changed"], list)
            or not all(isinstance(n, str) and n for n in d["changed"]) or not isinstance(d["repeat"], bool) or bool(d["changed"]) == d["repeat"]
            or (d["repeat"] and d["class"] != "A")):
        raise Unreadable("the declaration was not written by `declare`")
    if d["baseline"] != baseline_digest:
        return ["the declaration was made for another baseline than the one given"], None, []
    return [], d["class"], d["changed"]


def compare(baseline: Path, run_dir: Path, expected: str, declaration: Path, declared_digest: str, crops: Path = None) -> dict:
    baseline = Path(baseline)
    keep_out([("--crops", crops)], [baseline, run_dir])
    result = dict(verdict="INCOMPLETE", fails=[], missing=[], notes=[], views=[], review_required=[], accepted=None,
                  identity="evidence level, runtime, renderer, asset digests and captured state are the harness's statements, checked for agreement, not for truth")
    broken = verify_baseline(baseline, expected)
    if broken:
        result["missing"] = [f"baseline not verified: {t}" for t in broken] + ["nothing was compared"]
        return result
    broken, cls, changed = declared(declaration, declared_digest, expected)
    if broken:
        result["missing"] = [f"declaration not verified: {t}" for t in broken] + ["nothing was compared"]
        return result
    result.update({"class": cls, "changed": sorted(changed), "declared": declared_digest})
    plan = load(baseline / "plan.json", "the frozen plan")
    views = check_plan(plan)
    reference = check_run(plan, baseline)
    if reference["verdict"] != "PASS":                               # cannot happen for a baseline this tool froze
        result["missing"] = ["baseline not verified: its own captures no longer satisfy its plan"] + reference["fails"] + reference["missing"]
        return result
    candidate = check_run(plan, run_dir)
    result["fails"], result["missing"], result["notes"] = list(candidate["fails"]), list(candidate["missing"]), list(candidate["notes"])
    cited = candidate["record"].get("declaration")
    if cited != declared_digest:
        result["fails"].append("the run does not cite this declaration" + (": its captures.json has no 'declaration'" if cited is None else
                               ": it was captured under another one") + ". A run is judged only by the declaration it was captured under")
    was, now = reference["record"], candidate["record"]
    for key, a, b in ((k, identity(was)[k], identity(now)[k]) for k in ("evidence", "runtime", "renderer")):
        if a != b and not (key == "evidence" and candidate["fails"]):
            result["fails"].append(f"mismatched comparison: the candidate's {key} is {json.dumps(b)}, the baseline's {json.dumps(a)}: only the candidate may differ")
    if isinstance(now["assets"], dict):
        unknown = sorted(set(changed) - set(was["assets"]) - set(now["assets"]))
        if unknown:
            raise Unreadable(f"the declaration's changed assets are in neither run: {', '.join(unknown)}")
        for name in sorted(set(was["assets"]) | set(now["assets"])):
            same = was["assets"].get(name) == now["assets"].get(name)
            if not same and name not in changed:
                result["fails"].append(f"mismatched comparison: asset {name!r} differs from the baseline's and is not declared changed")
            if same and name in changed:
                result["fails"].append(f"candidate not applied: asset {name!r} is declared changed and is identical to the baseline's")
        if not changed:
            result["notes"].append("declared a repeat: nothing changed, every asset identical to the baseline's")
    if cls == "B":
        if plan["class_b"] is None:
            raise Unreadable("the frozen plan declares no class_b thresholds: only class A can be judged against this oracle")
        if not any(v.get("regions") for v in views.values()) and not plan.get("regions_not_needed"):
            result["missing"].append("no region in any view and no regions_not_needed reason: a whole-image figure can hide a small defect in the LED, "
                                     "the engraving or a highlight")
    if result["fails"] or result["missing"]:
        result["verdict"] = "FAIL" if result["fails"] else "INCOMPLETE"
        result["missing"] = result["missing"] + (["nothing was compared"] if not result["views"] else [])
        return result
    th = dict(plan["class_b"]) if cls == "B" else dict(IDENTICAL)
    bg = plan.get("background")
    mask = SimpleNamespace(mask_colour=colour(bg["colour"]) if bg else None, mask_tolerance=bg["tolerance"] if bg else 0,
                           mask_reference_only=bool(bg) and bg.get("mask_from") == "reference-only", mask_rois=False)
    if mask.mask_reference_only:
        result["notes"].append(f"masked from the baseline alone ({bg['reason'].strip()}): content that appears over the background is not counted")
    files_was = {c["view"]: c["file"] for c in was["captures"]}
    files_now = {c["view"]: c["file"] for c in now["captures"]}
    for name, view in views.items():
        rois = [(r["name"], tuple(r["box"])) for r in view.get("regions", [])]
        r = compare_pair(baseline / files_was[name], Path(run_dir) / files_now[name], mask, cls, th, rois, None, crops)
        r["view"] = name
        result["views"].append(r)
        if r.get("failed_on") == ["empty"]:
            result["missing"].append(f"{name}: no pixel evaluated: the background mask excludes the whole view, so class B was not judged")
        elif not r["passed"]:
            where = ["whole view"] * (not r.get("identical") if cls == "A" else bool(r.get("failed_on"))) + \
                    [f"region {k}" for k, v in r.get("rois", {}).items() if not v["passed"]]
            result["fails"].append(f"{name}: differs from the baseline beyond class {cls} in {', '.join(where) or r.get('error', 'the view')} "
                                   f"(largest difference {r.get('max', '?')} codes)")
        if r.get("needs_review"):
            result["review_required"].append(name)
    if verify_baseline(baseline, expected):
        raise Unreadable("the baseline changed while it was being compared: nothing can be concluded")
    result["verdict"] = "FAIL" if result["fails"] else "INCOMPLETE" if result["missing"] else "REVIEW" if result["review_required"] else "PASS"
    return result


def describe(tool: str, result: dict) -> str:
    lines = [f"note: {t}" for t in result.get("notes", [])]
    lines += [f"FAIL: {t}" for t in result["fails"]] + [f"INCOMPLETE: {t}" for t in result["missing"]]
    if result.get("sha256"):
        lines.append(f"frozen: {result['baseline']}")
        lines.append(f"SHA256SUMS sha256: {result['sha256']}")
        lines.append("record this digest outside the baseline; `compare` needs it, and the baseline is never updated")
    if result.get("declared") and tool == "declare":
        lines.append(f"declared: {result['declaration']}")
        lines.append(f"declaration sha256: {result['declared']}")
        lines.append("record this digest BEFORE capturing the candidate, where the run cannot rewrite it (milestone manifest evidence, a commit); "
                     "the harness copies it into captures.json, and `compare` needs it")
    if tool == "compare" and result["verdict"] in ("PASS", "REVIEW"):
        lines.append(f"class {result['class']}: {len(result['views'])} views inside the declared thresholds, whole and by region")
        if result["review_required"]:
            lines.append(f"REVIEW by eye, 1:1: {', '.join(result['review_required'])}. A global score never excuses a local defect")
        lines.append("The verdict is numerical. It is not the owner's acceptance of a visible change")
    lines.append(f"ORACLE_{tool.upper()} {result['verdict']}")
    return "\n".join(lines)


# ---- self-test --------------------------------------------------------------------------------------------------

def picture(w: int, h: int, seed: int, patch=None) -> bytes:
    """A small synthetic view: a gradient that depends on the seed; patch = (x, y, size, delta) alters a square."""
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            px = [(x * 3 + seed * 40) % 256, (y * 5 + seed * 17) % 256, (x + y + seed) % 256, 255]
            if patch and patch[0] <= x < patch[0] + patch[2] and patch[1] <= y < patch[1] + patch[2]:
                px[0] = (px[0] + patch[3]) % 256 if px[0] + patch[3] < 256 else px[0] - patch[3]
            row += bytes(px)
        rows.append(bytes(row))
    return png_bytes(w, h, rows)


def write_run(folder: Path, plan: dict, record_change=None, patches=None, seeds=None) -> Path:
    folder.mkdir(parents=True)
    record = example_run(plan)
    for i, v in enumerate(plan["views"]):
        w, h = pixels_of(v)
        (folder / (v["name"] + ".png")).write_bytes(picture(w, h, (seeds or {}).get(v["name"], i + 1), (patches or {}).get(v["name"])))
    if record_change:
        record_change(record, folder)
    (folder / "captures.json").write_text(json.dumps(record))
    return folder


def self_test() -> int:
    import contextlib
    import copy
    import io
    import tempfile
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        counter = iter(range(10000))

        def run(change=None, plan=EXAMPLE_PLAN, **kw):
            return write_run(tmp / f"run{next(counter)}", plan, change, **kw)

        def expect(name, result, verdict, text=None):
            said = " | ".join(result["fails"] + result["missing"] + result.get("notes", []))
            if result["verdict"] != verdict or (text and text not in said):
                failures.append(f"{name}: {result['verdict']} ({said}), expected {verdict}" + (f" with {text!r}" if text else ""))

        def bad_plan(name, change, text):
            plan = copy.deepcopy(EXAMPLE_PLAN)
            change(plan)
            try:
                check_plan(plan)
                failures.append(f"plan, {name}: accepted")
            except Unreadable as e:
                if text not in str(e):
                    failures.append(f"plan, {name}: refused with {e}")

        def captured(name, change, verdict, text, **kw):
            expect(f"captures, {name}", check_run(EXAMPLE_PLAN, run(change, **kw)), verdict, text)

        # the plan
        check_plan(EXAMPLE_PLAN)
        bad_plan("a view that leaves a control out", lambda p: p["views"][1]["controls"].pop("bypass"), "must state every declared control")
        bad_plan("a view with an undeclared control", lambda p: p["views"][1]["controls"].update(mode=2), "undeclared ['mode']")
        bad_plan("no views", lambda p: p.update(views=[]), "at least one")
        bad_plan("two views of one state", lambda p: p["views"][1].update(controls=dict(p["views"][0]["controls"])), "one view, once")
        bad_plan("a name twice", lambda p: p["views"][1].update(name="front_default"), "given twice")
        bad_plan("a name that is a path", lambda p: p["views"][1].update(name="../front"), "not a plain name")
        bad_plan("no camera", lambda p: p["views"][0].update(camera=""), "states its camera")
        bad_plan("no pixel ratio", lambda p: p["views"][0].pop("pixel_ratio"), "has no 'pixel_ratio'")
        bad_plan("a region outside the capture", lambda p: p["views"][0]["regions"][0].update(box=[75, 10, 10, 10]), "inside 80 x 60")
        bad_plan("an unknown evidence level", lambda p: p.update(evidence="chromium, probably"), "plan.evidence must be one of")
        bad_plan("a threshold left to a default", lambda p: p["class_b"].pop("max_patch"), "has no 'max_patch'")
        bad_plan("a threshold that is not declared by the tool", lambda p: p["class_b"].update(mean=3), "holds exactly")
        bad_plan("no class B entry at all", lambda p: p.pop("class_b"), "has no 'class_b'")
        bad_plan("regions waived although present", lambda p: p.update(regions_not_needed="the views are small enough"), "only for a plan in which no view has a region")
        bad_plan("same pixels as nothing", lambda p: p["views"][0].update(same_pixels_as="rear"), "names no other view")

        # one run against the plan
        expect("captures, a complete run", check_run(EXAMPLE_PLAN, run()), "PASS", "3 of 3 expected views")
        cap = lambda r, i=1: r["captures"][i]
        captured("a view not captured", lambda r, d: (d / r["captures"].pop(1)["file"]).unlink(), "INCOMPLETE", "missing capture: front_gain_max")
        captured("an empty run", lambda r, d: (r.update(captures=[]), [p.unlink() for p in d.glob("*.png")]), "INCOMPLETE", "missing capture: front_default")
        captured("a view captured twice", lambda r, d: (r["captures"].append(dict(cap(r), file="again.png")), (d / "again.png").write_bytes(picture(80, 60, 9))),
                 "FAIL", "front_gain_max was captured 2 times")
        captured("two records, one file", lambda r, d: cap(r).update(file="front_default.png"), "FAIL", "front_default.png is the file of 2 records")
        captured("a capture the plan does not have", lambda r, d: (r["captures"].append(dict(cap(r), view="rear", file="rear.png")), (d / "rear.png").write_bytes(picture(80, 60, 9))),
                 "FAIL", "rear is not a view of the plan")
        captured("a PNG nobody names", lambda r, d: (d / "old.png").write_bytes(picture(80, 60, 9)), "FAIL", "old.png is in the run's folder and no record names it")
        captured("a control state that was not the declared one", lambda r, d: cap(r)["controls"].update(gain=0.5), "FAIL", "another controls than the plan declares")
        captured("another camera", lambda r, d: cap(r).update(camera="top"), "FAIL", 'camera: "top" against "front"')
        captured("another pixel ratio", lambda r, d: cap(r).update(pixel_ratio=1), "FAIL", "another pixel_ratio")
        captured("a size that is not editor x ratio", lambda r, d: (d / cap(r)["file"]).write_bytes(picture(40, 30, 2)), "FAIL", "is 40 x 30 pixels; editor x pixel_ratio is 80 x 60")
        captured("a page error during a capture", lambda r, d: cap(r).update(errors=["TypeError: texture is null"]), "FAIL", "1 page error(s): TypeError")
        captured("a file that is not a PNG", lambda r, d: (d / cap(r)["file"]).write_bytes(b"not a png"), "FAIL", "cannot be read")
        captured("a truncated PNG", lambda r, d: (d / cap(r)["file"]).write_bytes(picture(80, 60, 2)[:200]), "FAIL", "cannot be read")
        captured("a blank capture", lambda r, d: (d / cap(r)["file"]).write_bytes(png_bytes(80, 60, [bytes([30, 30, 30, 255]) * 80] * 60)), "FAIL", "is one colour")
        captured("a state that was not applied", None, "FAIL", "declare different states and have identical pixels", seeds={"front_gain_max": 1})
        captured("another evidence level", lambda r, d: r.update(evidence="target-webview"), "FAIL", "the run is target-webview, the plan's oracle is browser-harness")
        captured("a hidden session", lambda r, d: r["session"].update(visible=False), "FAIL", "session.visible is not true")
        captured("no runtime version", lambda r, d: r["runtime"].update(version=""), "FAIL", "runtime.version is not recorded")
        captured("no renderer", lambda r, d: r["renderer"].pop("library"), "FAIL", "renderer.library is not recorded")
        captured("assets without digests", lambda r, d: r["assets"].update({"model.glb": "latest"}), "FAIL", "each with its sha256")
        captured("no assets", lambda r, d: r.update(assets={}), "FAIL", "each with its sha256")
        for name, change, text in (("a record without errors", lambda r, d: cap(r).pop("errors"), "has no 'errors'"),
                                   ("a file outside the run", lambda r, d: cap(r).update(file="../x.png"), "plain PNG file name"),
                                   ("no record", lambda r, d: None, "cannot read the run's record")):
            folder = run(change)
            if name == "no record":
                (folder / "captures.json").unlink()
            try:
                check_run(EXAMPLE_PLAN, folder)
                failures.append(f"captures, {name}: accepted")
            except Unreadable as e:
                if text not in str(e):
                    failures.append(f"captures, {name}: refused with {e}")
        alike = copy.deepcopy(EXAMPLE_PLAN)
        alike["views"][1]["same_pixels_as"] = "front_default"
        expect("captures, two states declared alike", check_run(alike, run(plan=alike, seeds={"front_gain_max": 1})), "PASS")
        expect("captures, declared alike and different", check_run(alike, run(plan=alike)), "FAIL", "declared same_pixels_as front_default, and differs")
        alike["views"][2]["same_pixels_as"] = "front_default"
        expect("captures, three states declared alike", check_run(alike, run(plan=alike, seeds={"front_gain_max": 1, "front_bypassed": 1})), "PASS")
        chain = copy.deepcopy(alike)
        chain["views"][2]["same_pixels_as"] = "front_gain_max"
        expect("captures, alike through another view", check_run(chain, run(plan=chain, seeds={"front_gain_max": 1, "front_bypassed": 1})), "PASS")

        # freeze
        plan_path = tmp / "plan.json"
        plan_path.write_text(json.dumps(EXAMPLE_PLAN, indent=1))
        first, second = run(), run()
        base = tmp / "baseline"
        frozen = freeze(plan_path, first, [second], base)
        expect("freeze", frozen, "PASS", "2 runs pixel-identical; 5 files frozen")
        anchor = frozen.get("sha256", "")
        if not HEX.match(anchor) or anchor != digest(base / "SHA256SUMS") or (base / "plan.json").read_bytes() != plan_path.read_bytes():
            failures.append("freeze: the digest printed is that of SHA256SUMS, and the plan is frozen byte for byte")
        kept = {p.name: p.read_bytes() for p in base.iterdir()}
        expect("freeze over an existing baseline", freeze(plan_path, first, [second], base), "FAIL", "never overwritten or regenerated")
        if {p.name: p.read_bytes() for p in base.iterdir()} != kept:
            failures.append("freeze over an existing baseline changed it")
        (tmp / "empty").mkdir()
        expect("freeze into an existing empty folder", freeze(plan_path, first, [second], tmp / "empty"), "FAIL", "never overwritten")
        expect("freeze without a repeat", freeze(plan_path, first, [], tmp / "b2"), "FAIL", "not shown to repeat")
        expect("freeze with the run as its own repeat", freeze(plan_path, first, [first], tmp / "b7"), "FAIL", "repeats nothing by being read twice")
        expect("freeze with one repeat given twice", freeze(plan_path, first, [second, second / "."], tmp / "b8"), "FAIL", "repeats nothing by being read twice")
        expect("freeze of a run that does not repeat", freeze(plan_path, first, [run(patches={"front_bypassed": (5, 5, 2, 9)})], tmp / "b3"), "FAIL",
               "not repeatable: front_bypassed differs between run 1 and run 2")
        expect("freeze with a repeat from another runtime", freeze(plan_path, first, [run(lambda r, d: r["runtime"].update(version="another"))], tmp / "b4"), "FAIL",
               "another runtime, renderer or assets")
        expect("freeze of an incomplete run", freeze(plan_path, run(lambda r, d: (d / r["captures"].pop(1)["file"]).unlink()), [second], tmp / "b5"), "INCOMPLETE", "missing capture")
        expect("freeze of an invalid run", freeze(plan_path, run(lambda r, d: r["captures"][0].update(errors=["x"])), [second], tmp / "b6"), "FAIL", "page error")
        if any((tmp / n).exists() for n in ("b2", "b3", "b4", "b5", "b6", "b7", "b8")):
            failures.append("a refused freeze left a baseline behind")

        # the frozen baseline is one milestone.py accepts as an oracle
        import milestone
        if tuple(milestone.RUNTIMES) != EVIDENCE:
            failures.append(f"milestone.py's oracle runtimes {milestone.RUNTIMES} are not this tool's evidence levels")
        invalid, incomplete, notes = [], [], []
        milestone.check_oracle({"runtime": "browser-harness", "runtime_version": "its version", "checksums": "baseline/SHA256SUMS", "sha256": anchor},
                               "oracle 1", tmp, True, invalid, incomplete, notes)
        if invalid or incomplete or "5 verified by digest" not in " ".join(notes):
            failures.append(f"milestone.py does not accept the frozen baseline: {invalid} {incomplete} {notes}")

        # declare: once, before the capture; compare judges by the declaration whose digest it is given
        decls = {}

        def cand(cls="A", changed=("page bundle",), then=None, applied=True, of=None):
            def change(r, d):
                made = declare(*(of or (base, anchor)), cls, list(changed), not changed, tmp / f"declaration{next(counter)}.json")
                decls[d] = (Path(made["declaration"]), made["declared"])
                r["declaration"] = made["declared"]
                if applied:
                    r["assets"].update({n: "2" * 64 for n in changed})
                if then:
                    then(r, d)
            return change

        def cmp(baseline, folder, digest_, crops=None):
            return compare(baseline, folder, digest_, *decls.get(folder, (None, None)), crops)

        def judged(name, result, verdict, text=None):
            expect(f"compare, {name}", result, verdict, text)
            return result

        def unreadable(name, call, text):
            try:
                call()
                failures.append(f"{name}: accepted")
            except Unreadable as e:
                if text not in str(e):
                    failures.append(f"{name}: refused with {e}")
        judged("a declared repeat", cmp(base, run(cand(changed=())), anchor), "PASS", "declared a repeat")
        judged("class A candidate that changes no pixel", cmp(base, run(cand()), anchor), "PASS")
        one_code = {"front_default": (30, 30, 1, 1)}
        failed_a = run(cand(), patches=one_code)
        judged("class A with one pixel one code off", cmp(base, failed_a, anchor), "FAIL", "front_default: differs from the baseline beyond class A")
        judged("class B with the same pixel", cmp(base, run(cand("B"), patches=one_code), anchor), "PASS")

        # a failed class A cannot be turned into a class B pass without a digest that was not the one recorded
        a_file, a_digest = decls[failed_a]
        record = json.loads((failed_a / "captures.json").read_text())
        (failed_a / "captures.json").write_text(json.dumps(dict(record, candidate={"class": "B", "changed": ["page bundle"]})))
        judged("the class edited in the run's record", cmp(base, failed_a, anchor), "FAIL", "beyond class A")
        b_made = declare(base, anchor, "B", ["page bundle"], False, tmp / "declared_afterwards.json")
        judged("a second declaration, the run citing the first", compare(base, failed_a, anchor, Path(b_made["declaration"]), b_made["declared"]), "FAIL",
               "it was captured under another one")
        judged("a second declaration, the first one's digest", compare(base, failed_a, anchor, Path(b_made["declaration"]), a_digest), "INCOMPLETE",
               "declaration not verified: the declaration is not the file whose digest was recorded")
        a_file.chmod(0o644)
        a_file.write_text(a_file.read_text().replace('"class": "A"', '"class": "B"'))
        r = judged("the class edited in the declaration file", cmp(base, failed_a, anchor), "INCOMPLETE", "its class or its changed assets were edited")
        if r["views"] or "nothing was compared" not in r["missing"]:
            failures.append("something was compared under an unverified declaration")
        judged("no declaration", cmp(base, run(), anchor), "INCOMPLETE", "a candidate is declared before it is captured")
        judged("a declaration never cited by the run", compare(base, run(), anchor, Path(b_made["declaration"]), b_made["declared"]), "FAIL",
               "its captures.json has no 'declaration'")
        judged("a digest that is not one", compare(base, run(), anchor, Path(b_made["declaration"]), "recorded somewhere"), "INCOMPLETE", "--declared is not a sha256 digest")
        expect("declare twice into one file", declare(base, anchor, "A", ["page bundle"], False, tmp / "declared_afterwards.json"), "FAIL", "written once")
        expect("declare against an unverified baseline", declare(base, "0" * 64, "A", ["page bundle"], False, tmp / "d0.json"), "INCOMPLETE", "baseline not verified")
        unreadable("declare a class from nothing", lambda: declare(base, anchor, "C", ["page bundle"], False, tmp / "d1.json"), "--class is A")
        unreadable("declare neither a change nor a repeat", lambda: declare(base, anchor, "A", [], False, tmp / "d2.json"), "not both, not neither")
        unreadable("declare a change and a repeat", lambda: declare(base, anchor, "A", ["page bundle"], True, tmp / "d3.json"), "not both")
        unreadable("declare a class-B repeat", lambda: declare(base, anchor, "B", [], True, tmp / "d4.json"), "its class is A")
        unreadable("declare into the baseline", lambda: declare(base, anchor, "A", ["page bundle"], False, base / "declaration.json"), "nothing is ever written there")
        if any((tmp / f"d{n}.json").exists() for n in range(5)):
            failures.append("a refused declaration was written")

        small = {"front_default": (63, 13, 3, 40)}                    # 9 px of 4800: 0.19 % of the view, 9 % of the LED region
        tiny = {"front_default": (63, 13, 2, 40)}                     # 4 px: 0.083 % of the view, 4 % of the region
        r = judged("a small defect inside a region", cmp(base, run(cand("B"), patches=tiny), anchor, crops=tmp / "crops"), "FAIL", "region led")
        whole = r["views"][0] if r["views"] else {}
        if whole.get("failed_on") != [] or whole.get("rois", {}).get("led", {}).get("passed") is not False or "whole view" in " ".join(r["fails"]):
            failures.append(f"the small defect must pass the whole image and fail its region: {whole.get('failed_on')}, {r['fails']}")
        if "front_default" not in r["review_required"] or not list((tmp / "crops").glob("*.png")):
            failures.append("a view over the review threshold is listed, with its crop sheet")
        judged("a larger defect", cmp(base, run(cand("B"), patches=small), anchor), "FAIL", "whole view, region led")
        outside = {"front_default": (20, 40, 2, 40)}                  # 4 px, 40 codes, in no region: inside every class-B figure
        r = judged("inside the figures, over the review threshold", cmp(base, run(cand("B"), patches=outside), anchor), "REVIEW")
        if r["review_required"] != ["front_default"] or r["accepted"] is not None:
            failures.append("a numerical pass with a view to review is REVIEW, lists the view and accepts nothing")

        def frozen_as(name, plan):
            path = tmp / f"{name}.json"
            path.write_text(json.dumps(plan))
            made = freeze(path, run(plan=plan), [run(plan=plan)], tmp / name)
            return (tmp / name, made["sha256"])
        unregioned = copy.deepcopy(EXAMPLE_PLAN)
        for v in unregioned["views"]:
            v.pop("regions")
        b2 = frozen_as("baseline2", unregioned)
        judged("class B with no regions and no reason", cmp(b2[0], run(cand("B", of=b2), plan=unregioned, patches=tiny), b2[1]), "INCOMPLETE", "no region in any view")
        judged("class A needs no regions", cmp(b2[0], run(cand(of=b2), plan=unregioned), b2[1]), "PASS")
        judged("a declaration made for another baseline", cmp(base, run(cand(of=b2)), anchor), "INCOMPLETE", "made for another baseline")

        # the background mask: content that appears over the background is counted; nothing counted is not a pass
        px = lambda x, y, seed=1: "#" + bytes(((x * 3 + seed * 40) % 256, (y * 5 + seed * 17) % 256, (x + y + seed) % 256)).hex()
        masked = dict(EXAMPLE_PLAN, background={"colour": px(20, 40), "tolerance": 12})        # a patch of front_default is "background"
        appears = {"front_default": (19, 39, 3, 40)}                  # 9 px inside it: 0.19 % of the view when counted
        b4 = frozen_as("baseline4", masked)
        r = judged("content appearing over the background", cmp(b4[0], run(cand("B", of=b4), plan=masked, patches=appears), b4[1]), "FAIL", "front_default")
        if "whole view" not in " ".join(r["fails"]):
            failures.append(f"content over the background must fail the whole view: {r['fails']}")
        only_ref = dict(EXAMPLE_PLAN, background={"colour": px(20, 40), "tolerance": 12, "mask_from": "reference-only",
                                                  "reason": "fixed silhouette: only the lit LED may differ"})
        b5 = frozen_as("baseline5", only_ref)
        judged("the same, masked from the baseline alone with a reason", cmp(b5[0], run(cand("B", of=b5), plan=only_ref, patches=appears), b5[1]), "REVIEW",
               "content that appears over the background is not counted")
        nothing = dict(EXAMPLE_PLAN, background={"colour": "#808080", "tolerance": 255})     # every pixel is "background"
        b6 = frozen_as("baseline6", nothing)
        r = judged("class B with no pixel evaluated", cmp(b6[0], run(cand("B", of=b6), plan=nothing), b6[1]), "INCOMPLETE", "no pixel evaluated")
        if any(v["counted_pixels"] for v in r["views"]) or any(not roi["counted_pixels"] for v in r["views"] for roi in v["rois"].values()):
            failures.append("the mask left pixels in the whole view, or was applied inside a named region")
        bad_plan("masking from the baseline alone without a reason", lambda p: p.update(background={"colour": "#000000", "tolerance": 3, "mask_from": "reference-only"}),
                 "needs a")
        bad_plan("a background tolerance over 255", lambda p: p.update(background={"colour": "#000000", "tolerance": 256}), "0 to 255")

        # numbers that could fail nothing
        for name, change in (("a pixel ratio that is not a number", lambda p: p["views"][0].update(pixel_ratio=float("nan"))),
                             ("an infinite pixel ratio", lambda p: p["views"][0].update(pixel_ratio=float("inf"))),
                             ("a pixel ratio of 64", lambda p: p["views"][0].update(pixel_ratio=64)),
                             ("a zero pixel ratio", lambda p: p["views"][0].update(pixel_ratio=0))):
            bad_plan(name, change, "must be a positive number")
        for key, value in (("max_share", float("nan")), ("max_share", 100.5), ("max_p999", float("inf")), ("code", 256), ("review", 256), ("max_patch", -1),
                           ("max_patch", float("inf")), ("code", True)):
            bad_plan(f"class_b.{key} = {value}", lambda p, key=key, value=value: p["class_b"].update({key: value}), f"plan.class_b.{key} must be a number from 0")
        for text in ('{"views": 1e999}', '{"views": [NaN]}', '{"a": {"b": [-Infinity]}}'):
            (tmp / "nonfinite.json").write_text(text)
            unreadable(f"a file holding {text}", lambda: load(tmp / "nonfinite.json", "the plan"), "not finite")

        # an incomplete PNG is not a capture
        captured("a PNG without its IEND chunk", lambda r, d: (d / cap(r)["file"]).write_bytes(picture(80, 60, 2)[:-12]), "FAIL", "incomplete PNG")

        judged("a candidate that was not applied", cmp(base, run(cand(applied=False)), anchor), "FAIL", "candidate not applied: asset 'page bundle'")
        judged("a change that was not declared", cmp(base, run(cand(changed=(), then=lambda r, d: r["assets"].update({"page bundle": "2" * 64}))), anchor), "FAIL",
               "is not declared changed")
        judged("another runtime version", cmp(base, run(cand(then=lambda r, d: r["runtime"].update(version="newer"))), anchor), "FAIL",
               "mismatched comparison: the candidate's runtime")
        judged("another renderer", cmp(base, run(cand(then=lambda r, d: r["renderer"].update(library="another"))), anchor), "FAIL", "the candidate's renderer")
        judged("WebView captures against a browser oracle", cmp(base, run(cand(then=lambda r, d: r.update(evidence="target-webview"))), anchor),
               "FAIL", "the run is target-webview, the plan's oracle is browser-harness")
        judged("a candidate run with a view missing", cmp(base, run(cand(then=lambda r, d: (d / r["captures"].pop(2)["file"]).unlink())), anchor),
               "INCOMPLETE", "missing capture: front_bypassed")
        judged("a candidate with a page error", cmp(base, run(cand(then=lambda r, d: r["captures"][0].update(errors=["x"]))), anchor), "FAIL", "page error")
        judged("the wrong digest", cmp(base, run(cand()), "0" * 64), "INCOMPLETE", "baseline not verified: SHA256SUMS is not the file")
        judged("no digest", cmp(base, run(cand()), ""), "INCOMPLETE", "--sha256 is not a sha256 digest")
        for name, tamper, text in (
                ("a baseline image replaced, sums left", lambda b: (b / "front_default.png").write_bytes(picture(80, 60, 7)), "front_default.png changed since the freeze"),
                ("a baseline regenerated with its sums", lambda b: ((b / "front_default.png").write_bytes(picture(80, 60, 7)),
                                                                    (b / "SHA256SUMS").write_text("".join(f"{digest(b / n)}  {n}\n" for n in sorted(kept) if n != "SHA256SUMS"))),
                 "the baseline was changed or regenerated"),
                ("a loosened frozen plan", lambda b: (b / "plan.json").write_text(json.dumps(dict(EXAMPLE_PLAN, class_b=dict(EXAMPLE_PLAN["class_b"], max_patch=9999)))),
                 "plan.json changed since the freeze"),
                ("a file added to the baseline", lambda b: (b / "extra.png").write_bytes(picture(80, 60, 7)), "extra.png is in the baseline and was not frozen"),
                ("a baseline image removed", lambda b: (b / "front_default.png").unlink(), "front_default.png is listed and missing"),
                ("no checksum file", lambda b: (b / "SHA256SUMS").unlink(), "SHA256SUMS is missing")):
            copy_dir = tmp / f"tampered{next(counter)}"
            shutil.copytree(base, copy_dir)
            for path in (copy_dir, *copy_dir.iterdir()):
                path.chmod(0o755)
            tamper(copy_dir)
            folder = run(cand("B"), patches=small)
            r = judged(name, compare(copy_dir, folder, anchor, *decls[folder]), "INCOMPLETE", text)
            if r["views"] or "nothing was compared" not in r["missing"]:
                failures.append(f"compare, {name}: something was compared against an unverified baseline")
        unreadable("a changed asset nobody has", lambda: cmp(base, run(cand(changed=("no such asset",), applied=False)), anchor), "are in neither run")
        b3 = frozen_as("baseline3", dict(EXAMPLE_PLAN, class_b=None))
        unreadable("declare class B against an oracle without thresholds", lambda: declare(*b3, "B", ["page bundle"], False, tmp / "d5.json"), "only class A can be judged")

        # no output lands in a baseline or in a folder being read, whatever path leads there
        import os
        good_run = run(cand())
        (tmp / "link").symlink_to(base, target_is_directory=True)
        inside = (("--json in the baseline", base / "report.json"), ("--json through a link to the baseline", tmp / "link" / "report.json"),
                  ("--json below the baseline", base / "reports" / "r.json"), ("--json in the run", good_run / "report.json"))
        for name, target in inside:
            unreadable(name, lambda target=target: keep_out([("--json", target)], [base, good_run]), "nothing is ever written there")
        unreadable("--crops in the baseline", lambda: cmp(base, good_run, anchor, crops=base / "crops"), "nothing is ever written there")
        unreadable("--crops in the run", lambda: cmp(base, good_run, anchor, crops=good_run / "crops"), "nothing is ever written there")
        unreadable("a baseline frozen inside the run it reads", lambda: freeze(plan_path, first, [second], first / "baseline"), "nothing is ever written there")
        if os.geteuid() != 0:
            try:
                (base / "written.json").write_text("{}")
                failures.append("a file could be created in the frozen baseline")
            except OSError:
                pass
        if {path.name: path.read_bytes() for path in base.iterdir()} != kept:
            failures.append("comparisons changed the baseline")

        # nothing but a refusal comes out of a malformed plan or record
        def paths(node, at=()):
            yield at
            for key, value in (node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()):
                yield from paths(value, at + (key,))

        def replaced(node, at, value):
            node = copy.deepcopy(node)
            target = node
            for key in at[:-1]:
                target = target[key]
            target[at[-1]] = value
            return node
        good_record = json.loads((good_run / "captures.json").read_text())
        for what, document in (("plan", EXAMPLE_PLAN), ("record", good_record)):
            for at in paths(document):
                for value in (None, [], {}, 0, "x", True, [None], {"x": None}, float("nan"), float("inf")):
                    if not at:
                        continue
                    broken = replaced(document, at, value)
                    try:
                        if what == "plan":
                            check_run(broken, good_run)
                        else:
                            (good_run / "captures.json").write_text(json.dumps(broken))
                            cmp(base, good_run, anchor)
                    except Unreadable:
                        pass
                    except Exception as e:                           # noqa: BLE001 - the test is that nothing else escapes
                        failures.append(f"malformed {what} at {'.'.join(map(str, at))} = {value!r}: {type(e).__name__}: {e}")
        (good_run / "captures.json").write_text(json.dumps(good_record))

        # command line
        def cli(folder, digest_=None):
            return ["compare", str(base), str(folder), "--sha256", digest_ or anchor, "--declaration", str(decls[folder][0]), "--declared", decls[folder][1]]
        out, err = io.StringIO(), io.StringIO()
        undeclared = run()
        decls[undeclared] = (tmp / "no_such_declaration.json", "0" * 64)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            codes = [main(["captures", str(plan_path), str(good_run), "--json", str(tmp / "c.json")]),
                     main(["captures", str(plan_path), str(run(lambda r, d: (d / r["captures"].pop(1)["file"]).unlink()))]),
                     main(["captures", str(plan_path), str(tmp / "nowhere")]),
                     main(["freeze", str(plan_path), str(first), "--repeat", str(second), "--out", str(tmp / "cli_baseline")]),
                     main(["freeze", str(plan_path), str(first), "--repeat", str(second), "--out", str(tmp / "cli_baseline")]),
                     main(cli(good_run) + ["--json", str(tmp / "r.json")]),
                     main(cli(run(cand("B"), patches=tiny))),
                     main(cli(good_run, "f" * 64)),
                     main(cli(undeclared)),
                     main(cli(run(cand("B"), patches=outside))),
                     main(["declare", str(base), "--sha256", anchor, "--class", "A", "--changed", "page bundle", "--out", str(tmp / "cli_declaration.json")]),
                     main(["declare", str(base), "--sha256", anchor, "--class", "A", "--changed", "page bundle", "--out", str(tmp / "cli_declaration.json")]),
                     main(["--example-plan"]), main(["--example-run"])]
            # the review finding: a report written into the baseline, exit 0, baseline invalid afterwards
            refused = [main(cli(good_run) + ["--json", str(target)]) for _, target in inside] + \
                      [main(["captures", str(plan_path), str(base), "--json", str(base / "report.json")]),
                       main(["declare", str(base), "--sha256", anchor, "--class", "A", "--repeat", "--out", str(tmp / "link" / "d.json")])]
        if codes != [0, 1, 2, 0, 1, 0, 1, 1, 1, 3, 0, 1, 0, 0]:
            failures.append(f"exit codes {codes}")
        if set(refused) != {2} or {path.name: path.read_bytes() for path in base.iterdir()} != kept or (good_run / "report.json").exists():
            failures.append(f"an output inside a baseline or a run was not refused: exit codes {refused}")
        for text in ("ORACLE_CAPTURES PASS", "ORACLE_CAPTURES INCOMPLETE", "ORACLE_FREEZE PASS", "SHA256SUMS sha256: ", "ORACLE_FREEZE FAIL", "ORACLE_COMPARE PASS",
                     "The verdict is numerical", "ORACLE_COMPARE FAIL", "ORACLE_COMPARE INCOMPLETE", "ORACLE_COMPARE REVIEW", "REVIEW by eye, 1:1: front_default",
                     "ORACLE_DECLARE PASS", "declaration sha256: ", "record this digest BEFORE capturing", "ORACLE_DECLARE FAIL"):
            if text not in out.getvalue():
                failures.append(f"the text report lacks {text!r}")
        written = json.loads((tmp / "r.json").read_text())
        if (written["verdict"] != "PASS" or written["accepted"] is not None or written["class"] != "A" or "harness's statements" not in written["identity"]
                or written["declared"] != decls[good_run][1] or "images" in json.loads((tmp / "c.json").read_text())):
            failures.append("the JSON results")
    for line in failures:
        print("FAIL", line)
    print("oracle_check.py self-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        return self_test()
    if argv == ["--example-plan"]:
        print(json.dumps(EXAMPLE_PLAN, indent=1))
        return 0
    if argv == ["--example-run"]:
        print(json.dumps(example_run(EXAMPLE_PLAN), indent=1))
        return 0
    ap = argparse.ArgumentParser(prog="oracle_check.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="tool", required=True)
    c = sub.add_parser("captures", allow_abbrev=False, help="judge one capture run against the plan")
    c.add_argument("plan", type=Path)
    c.add_argument("run", type=Path)
    c.add_argument("--json", type=Path, help="also write the result here")
    f = sub.add_parser("freeze", allow_abbrev=False, help="make the baseline, once")
    f.add_argument("plan", type=Path)
    f.add_argument("run", type=Path)
    f.add_argument("--repeat", type=Path, action="append", default=[], help="another run of the same plan, from a fresh process")
    f.add_argument("--out", type=Path, required=True, help="the baseline folder; it must not exist")
    d = sub.add_parser("declare", allow_abbrev=False, help="write a candidate's class and changed assets, once, before it is captured")
    d.add_argument("baseline", type=Path)
    d.add_argument("--sha256", required=True, help="the digest of the baseline's SHA256SUMS, as recorded at the freeze")
    d.add_argument("--class", dest="cls", choices=("A", "B"), required=True)
    d.add_argument("--changed", action="append", default=[], help="an asset the candidate changes (repeatable)")
    d.add_argument("--repeat", action="store_true", help="the run changes nothing")
    d.add_argument("--out", type=Path, required=True, help="the declaration file; it must not exist")
    m = sub.add_parser("compare", allow_abbrev=False, help="judge a candidate run against the verified baseline")
    m.add_argument("baseline", type=Path)
    m.add_argument("run", type=Path)
    m.add_argument("--sha256", required=True, help="the digest of the baseline's SHA256SUMS, as recorded at the freeze")
    m.add_argument("--declaration", type=Path, required=True, help="the file written by `declare` before the capture")
    m.add_argument("--declared", required=True, help="its digest, from where it was recorded before the capture")
    m.add_argument("--crops", type=Path, help="folder for 1:1 crop sheets of views that need review")
    m.add_argument("--json", type=Path, help="also write the result here")
    args = ap.parse_args(argv)
    try:
        reads = [getattr(args, "run", None), getattr(args, "baseline", None), *getattr(args, "repeat", [])] if args.tool != "declare" else [args.baseline]
        keep_out([("--json", getattr(args, "json", None)), ("--crops", getattr(args, "crops", None)), ("--out", getattr(args, "out", None))],
                 [f for f in reads if f is not None])
        if args.tool == "captures":
            result = check_run(load(args.plan, "the plan"), args.run)
        elif args.tool == "freeze":
            result = freeze(args.plan, args.run, args.repeat, args.out)
        elif args.tool == "declare":
            result = declare(args.baseline, args.sha256, args.cls, args.changed, args.repeat, args.out)
        else:
            result = compare(args.baseline, args.run, args.sha256, args.declaration, args.declared, args.crops)
        result.pop("images", None)
        print(describe(args.tool, result))
        if getattr(args, "json", None):
            args.json.write_text(json.dumps(dict(result, tool=f"oracle_check.py {args.tool}"), indent=1) + "\n", encoding="utf-8")
    except Unreadable as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: {type(e).__name__}: {e.filename or ''}", file=sys.stderr)
        return 2
    return {"PASS": 0, "REVIEW": 3}.get(result["verdict"], 1)


if __name__ == "__main__":
    sys.exit(main())
