#!/usr/bin/env python3
"""Hold a visual oracle to its declaration: which captures must exist and in what state, a baseline that is frozen
once and verified before every use, and comparisons whose class, thresholds and regions were declared beforehand.

  oracle_check.py captures PLAN.json RUN_DIR [--json OUT.json]
  oracle_check.py freeze   PLAN.json RUN_DIR --repeat RUN_DIR [--repeat RUN_DIR ...] --out BASELINE_DIR
  oracle_check.py compare  BASELINE_DIR RUN_DIR --sha256 DIGEST --class A|B [--changed ASSET ...]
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
   "background": {"colour": "#45484a", "tolerance": 3}}        optional: pixels of this colour are not counted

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
                 "errors": []}]}

camera, controls, editor and pixel_ratio are what the harness READ BACK from the page when it captured, not a
copy of the plan; errors are the page's console errors and failed requests during that capture.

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
          cannot be a reference. BASELINE_DIR must not exist; there is no option to overwrite, and the files are
          written read-only. It holds the plan, captures.json, the PNGs and SHA256SUMS (the format milestone.py
          reads). The digest of SHA256SUMS is printed: record it where the baseline cannot rewrite it (the
          milestone manifest's oracle entry, the owner's acceptance record). A changed oracle is a new directory
          and a new digest, never an update.

compare   judges a candidate run against the baseline.
  1. The baseline is verified first: SHA256SUMS against --sha256, every file against SHA256SUMS, nothing extra.
     A failure is INCOMPLETE "baseline not verified", and nothing is compared.
  2. The candidate run must pass `captures` against the FROZEN plan: thresholds and regions cannot change after
     the freeze.
  3. The comparison must be matched: same evidence level, runtime and renderer. Assets must be identical except
     those named with --changed, and each of those must really differ: a candidate that was not applied is not
     a pass.
  4. --class is required and declared before the run. A: every view and region pixel-identical. B: the plan's
     class_b thresholds, for the whole view and for each region on its own, so a small defect is not averaged
     away; INCOMPLETE when the plan has neither regions nor regions_not_needed.
  PASS is numerical: views over the review threshold are listed with their crop sheets (--crops) and still need
  a look, and a materially visible change needs the owner whatever the figures. The baseline is never written.

Exit status: 0 PASS; 1 FAIL or INCOMPLETE; 2 usage, or a plan or record that cannot be read. PNGs as
image_compare.py reads them (8-bit, non-interlaced); standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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
    return data


def need(entry, where: str, *fields) -> None:
    if not isinstance(entry, dict):
        raise Unreadable(f"{where} is not an object")
    for f in fields:
        if f not in entry:
            raise Unreadable(f"{where} has no {f!r}")


def positive(value, what: str, whole=False) -> None:
    if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or value <= 0:
        raise Unreadable(f"{what} must be a positive {'integer' if whole else 'number'}, not {value!r}")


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
            missing, extra = sorted(set(controls) - set(v["controls"] or {})), sorted(set(v["controls"] or {}) - set(controls))
            raise Unreadable(f"{where} ({v['name']}) must state every declared control and no other: missing {missing}, undeclared {extra}. "
                             "A view that leaves a control out inherits whatever the previous capture left")
        if not isinstance(v["editor"], list) or len(v["editor"]) != 2:
            raise Unreadable(f"{where}.editor is [width, height] in CSS pixels")
        for n in v["editor"]:
            positive(n, f"{where}.editor", whole=True)
        positive(v["pixel_ratio"], f"{where}.pixel_ratio")
        w, h = pixels_of(v)
        seen = set()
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
        if twin is not None and (twin not in views or twin == v["name"]):
            raise Unreadable(f"plan view {v['name']}: same_pixels_as names no other view")
    b = plan["class_b"]
    if b is not None:
        need(b, "plan.class_b", *THRESHOLDS)
        if set(b) != set(THRESHOLDS):
            raise Unreadable(f"plan.class_b holds exactly {', '.join(THRESHOLDS)}")
        for key in THRESHOLDS:
            if isinstance(b[key], bool) or not isinstance(b[key], (int, float)) or b[key] < 0:
                raise Unreadable(f"plan.class_b.{key} must be a number of at least 0: thresholds are declared, never defaulted")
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
        if isinstance(bg["tolerance"], bool) or not isinstance(bg["tolerance"], int) or bg["tolerance"] < 0:
            raise Unreadable("plan.background.tolerance must be a whole number of codes")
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
        by_view.setdefault(c["view"], []).append(c)
        files.setdefault(c["file"], []).append(c["view"])
    for name in sorted(set(map(str, by_view)) - set(views)):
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
    for names in by_pixels.values():
        allowed = {frozenset((n, views[n]["same_pixels_as"])) for n in names if views[n].get("same_pixels_as")}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if frozenset((a, b)) not in allowed:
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
    if out.exists() or out.is_symlink():
        return dict(verdict="FAIL", fails=[f"{out} exists: a baseline is frozen once and never overwritten or regenerated. A changed oracle is a new "
                                           "folder with a new digest, accepted again"], missing=[], notes=[])
    first = check_run(plan, run_dir)
    fails, missing = list(first["fails"]), list(first["missing"])
    if not repeats:
        fails.append("no --repeat run: a capture that was not shown to repeat cannot be a reference")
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


def compare(baseline: Path, run_dir: Path, expected: str, cls: str, changed: list, crops: Path = None) -> dict:
    baseline = Path(baseline)
    result = dict(verdict="INCOMPLETE", fails=[], missing=[], notes=[], views=[], review_required=[], accepted=None,
                  **{"class": cls, "changed": sorted(changed)})
    broken = verify_baseline(baseline, expected)
    if broken:
        result["missing"] = [f"baseline not verified: {t}" for t in broken] + ["nothing was compared"]
        return result
    if crops is not None and baseline.resolve() in [Path(crops).resolve(), *Path(crops).resolve().parents]:
        raise Unreadable("--crops is inside the baseline: nothing is ever written there")
    plan = load(baseline / "plan.json", "the frozen plan")
    views = check_plan(plan)
    reference = check_run(plan, baseline)
    if reference["verdict"] != "PASS":                               # cannot happen for a baseline this tool froze
        result["missing"] = ["baseline not verified: its own captures no longer satisfy its plan"] + reference["fails"] + reference["missing"]
        return result
    candidate = check_run(plan, run_dir)
    result["fails"], result["missing"], result["notes"] = list(candidate["fails"]), list(candidate["missing"]), list(candidate["notes"])
    was, now = reference["record"], candidate["record"]
    for key, a, b in ((k, identity(was)[k], identity(now)[k]) for k in ("evidence", "runtime", "renderer")):
        if a != b and not (key == "evidence" and candidate["fails"]):
            result["fails"].append(f"mismatched comparison: the candidate's {key} is {json.dumps(b)}, the baseline's {json.dumps(a)}: only the candidate may differ")
    if isinstance(now["assets"], dict):
        unknown = sorted(set(changed) - set(was["assets"]) - set(now["assets"]))
        if unknown:
            raise Unreadable(f"--changed names no asset of either run: {', '.join(unknown)}")
        for name in sorted(set(was["assets"]) | set(now["assets"])):
            same = was["assets"].get(name) == now["assets"].get(name)
            if not same and name not in changed:
                result["fails"].append(f"mismatched comparison: asset {name!r} differs from the baseline's and is not declared with --changed")
            if same and name in changed:
                result["fails"].append(f"candidate not applied: asset {name!r} is declared changed and is identical to the baseline's")
        if not changed:
            result["notes"].append("no asset declared changed: this compares a repeat of the baseline's configuration")
    if cls == "B":
        if plan["class_b"] is None:
            raise Unreadable("the frozen plan declares no class_b thresholds: only --class A can be judged against this oracle")
        if not any(v.get("regions") for v in views.values()) and not plan.get("regions_not_needed"):
            result["missing"].append("no region in any view and no regions_not_needed reason: a whole-image figure can hide a small defect in the LED, "
                                     "the engraving or a highlight")
    if result["fails"] or result["missing"]:
        result["verdict"] = "FAIL" if result["fails"] else "INCOMPLETE"
        result["missing"] = result["missing"] + (["nothing was compared"] if not result["views"] else [])
        return result
    th = dict(plan["class_b"]) if cls == "B" else dict(IDENTICAL)
    bg = plan.get("background")
    mask = SimpleNamespace(mask_colour=colour(bg["colour"]) if bg else None, mask_tolerance=bg["tolerance"] if bg else 0)
    files_was = {c["view"]: c["file"] for c in was["captures"]}
    files_now = {c["view"]: c["file"] for c in now["captures"]}
    for name, view in views.items():
        rois = [(r["name"], tuple(r["box"])) for r in view.get("regions", [])]
        r = compare_pair(baseline / files_was[name], Path(run_dir) / files_now[name], mask, cls, th, rois, None, crops)
        r["view"] = name
        result["views"].append(r)
        if not r["passed"]:
            where = ["whole view"] * (not r.get("identical") if cls == "A" else bool(r.get("failed_on"))) + \
                    [f"region {k}" for k, v in r.get("rois", {}).items() if not v["passed"]]
            result["fails"].append(f"{name}: differs from the baseline beyond class {cls} in {', '.join(where) or r.get('error', 'the view')} "
                                   f"(largest difference {r.get('max', '?')} codes)")
        if r.get("needs_review"):
            result["review_required"].append(name)
    result["verdict"] = "FAIL" if result["fails"] else "PASS"
    return result


def describe(tool: str, result: dict) -> str:
    lines = [f"note: {t}" for t in result.get("notes", [])]
    lines += [f"FAIL: {t}" for t in result["fails"]] + [f"INCOMPLETE: {t}" for t in result["missing"]]
    if result.get("sha256"):
        lines.append(f"frozen: {result['baseline']}")
        lines.append(f"SHA256SUMS sha256: {result['sha256']}")
        lines.append("record this digest outside the baseline; `compare` needs it, and the baseline is never updated")
    if tool == "compare" and result["verdict"] == "PASS":
        lines.append(f"class {result['class']}: {len(result['views'])} views inside the declared thresholds, whole and by region")
        if result["review_required"]:
            lines.append(f"REVIEW by eye, 1:1: {', '.join(result['review_required'])}. A global score never excuses a local defect")
        lines.append("PASS is numerical. It is not the owner's acceptance of a visible change")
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
        expect("freeze of a run that does not repeat", freeze(plan_path, first, [run(patches={"front_bypassed": (5, 5, 2, 9)})], tmp / "b3"), "FAIL",
               "not repeatable: front_bypassed differs between run 1 and run 2")
        expect("freeze with a repeat from another runtime", freeze(plan_path, first, [run(lambda r, d: r["runtime"].update(version="another"))], tmp / "b4"), "FAIL",
               "another runtime, renderer or assets")
        expect("freeze of an incomplete run", freeze(plan_path, run(lambda r, d: (d / r["captures"].pop(1)["file"]).unlink()), [second], tmp / "b5"), "INCOMPLETE", "missing capture")
        expect("freeze of an invalid run", freeze(plan_path, run(lambda r, d: r["captures"][0].update(errors=["x"])), [second], tmp / "b6"), "FAIL", "page error")
        if any((tmp / n).exists() for n in ("b2", "b3", "b4", "b5", "b6")):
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

        # compare
        swap = lambda r, d: r["assets"].update({"page bundle": "2" * 64})
        both = ["page bundle"]
        expect("compare, a repeat", compare(base, run(), anchor, "A", []), "PASS", "compares a repeat")
        expect("compare, class A candidate that changes no pixel", compare(base, run(swap), anchor, "A", both), "PASS")
        one_code = {"front_default": (30, 30, 1, 1)}
        expect("compare, class A with one pixel one code off", compare(base, run(swap, patches=one_code), anchor, "A", both), "FAIL", "front_default: differs from the baseline beyond class A")
        expect("compare, class B with the same pixel", compare(base, run(swap, patches=one_code), anchor, "B", both), "PASS")
        small = {"front_default": (63, 13, 3, 40)}                    # 9 px of 4800: 0.19 % of the view, 9 % of the LED region
        tiny = {"front_default": (63, 13, 2, 40)}                     # 4 px: 0.083 % of the view, 4 % of the region
        r = compare(base, run(swap, patches=tiny), anchor, "B", both, crops=tmp / "crops")
        expect("compare, a small defect inside a region", r, "FAIL", "region led")
        whole = r["views"][0] if r["views"] else {}
        if whole.get("failed_on") != [] or whole.get("rois", {}).get("led", {}).get("passed") is not False or "whole view" in " ".join(r["fails"]):
            failures.append(f"the small defect must pass the whole image and fail its region: {whole.get('failed_on')}, {r['fails']}")
        if "front_default" not in r["review_required"] or not list((tmp / "crops").glob("*.png")):
            failures.append("a view over the review threshold is listed, with its crop sheet")
        expect("compare, a larger defect", compare(base, run(swap, patches=small), anchor, "B", both), "FAIL", "whole view, region led")
        unregioned = copy.deepcopy(EXAMPLE_PLAN)
        for v in unregioned["views"]:
            v.pop("regions")
        p2 = tmp / "plan2.json"
        p2.write_text(json.dumps(unregioned))
        f2 = freeze(p2, run(plan=unregioned), [run(plan=unregioned)], tmp / "baseline2")
        expect("compare, class B with no regions and no reason", compare(tmp / "baseline2", run(swap, plan=unregioned, patches=tiny), f2["sha256"], "B", both),
               "INCOMPLETE", "no region in any view")
        expect("compare, class A needs no regions", compare(tmp / "baseline2", run(swap, plan=unregioned), f2["sha256"], "A", both), "PASS")
        expect("compare, a candidate that was not applied", compare(base, run(), anchor, "A", both), "FAIL", "candidate not applied: asset 'page bundle'")
        expect("compare, an undeclared change", compare(base, run(swap), anchor, "A", []), "FAIL", "is not declared with --changed")
        expect("compare, another runtime version", compare(base, run(lambda r, d: (swap(r, d), r["runtime"].update(version="newer"))), anchor, "A", both), "FAIL",
               "mismatched comparison: the candidate's runtime")
        expect("compare, another renderer", compare(base, run(lambda r, d: (swap(r, d), r["renderer"].update(library="another"))), anchor, "A", both), "FAIL",
               "the candidate's renderer")
        expect("compare, WebView captures against a browser oracle", compare(base, run(lambda r, d: (swap(r, d), r.update(evidence="target-webview"))), anchor, "A", both),
               "FAIL", "the run is target-webview, the plan's oracle is browser-harness")
        expect("compare, a candidate run with a view missing", compare(base, run(lambda r, d: (swap(r, d), (d / r["captures"].pop(2)["file"]).unlink())), anchor, "A", both),
               "INCOMPLETE", "missing capture: front_bypassed")
        expect("compare, a candidate with a page error", compare(base, run(lambda r, d: (swap(r, d), r["captures"][0].update(errors=["x"]))), anchor, "A", both), "FAIL", "page error")
        expect("compare, the wrong digest", compare(base, run(swap), "0" * 64, "A", both), "INCOMPLETE", "baseline not verified: SHA256SUMS is not the file")
        expect("compare, no digest", compare(base, run(swap), "", "A", both), "INCOMPLETE", "--sha256 is not a sha256 digest")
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
            for p in copy_dir.iterdir():
                p.chmod(0o644)
            tamper(copy_dir)
            r = compare(copy_dir, run(swap, patches=small), anchor, "B", both)
            expect(f"compare, {name}", r, "INCOMPLETE", text)
            if r["views"] or "nothing was compared" not in r["missing"]:
                failures.append(f"compare, {name}: something was compared against an unverified baseline")
        try:
            compare(base, run(swap), anchor, "A", both, crops=base / "crops")
            failures.append("compare wrote crops into the baseline")
        except Unreadable:
            pass
        try:
            only_a = tmp / "plan3.json"
            only_a.write_text(json.dumps(dict(EXAMPLE_PLAN, class_b=None)))
            f3 = freeze(only_a, run(), [run()], tmp / "baseline3")
            compare(tmp / "baseline3", run(swap), f3["sha256"], "B", both)
            failures.append("class B was judged against an oracle that declares no thresholds")
        except Unreadable:
            pass
        if {p.name: p.read_bytes() for p in base.iterdir()} != kept:
            failures.append("comparisons changed the baseline")

        # command line
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            good = run(swap)
            codes = [main(["captures", str(plan_path), str(good), "--json", str(tmp / "c.json")]),
                     main(["captures", str(plan_path), str(run(lambda r, d: (d / r["captures"].pop(1)["file"]).unlink()))]),
                     main(["captures", str(plan_path), str(tmp / "nowhere")]),
                     main(["freeze", str(plan_path), str(first), "--repeat", str(second), "--out", str(tmp / "cli_baseline")]),
                     main(["freeze", str(plan_path), str(first), "--repeat", str(second), "--out", str(tmp / "cli_baseline")]),
                     main(["compare", str(base), str(good), "--sha256", anchor, "--class", "A", "--changed", "page bundle", "--json", str(tmp / "r.json")]),
                     main(["compare", str(base), str(run(swap, patches=tiny)), "--sha256", anchor, "--class", "B", "--changed", "page bundle"]),
                     main(["compare", str(base), str(good), "--sha256", "f" * 64, "--class", "A", "--changed", "page bundle"]),
                     main(["compare", str(base), str(good), "--sha256", anchor, "--class", "A", "--changed", "no such asset"]),
                     main(["--example-plan"]), main(["--example-run"])]
        if codes != [0, 1, 2, 0, 1, 0, 1, 1, 2, 0, 0]:
            failures.append(f"exit codes {codes}")
        for text in ("ORACLE_CAPTURES PASS", "ORACLE_CAPTURES INCOMPLETE", "ORACLE_FREEZE PASS", "SHA256SUMS sha256: ", "ORACLE_FREEZE FAIL", "ORACLE_COMPARE PASS",
                     "PASS is numerical", "ORACLE_COMPARE FAIL", "ORACLE_COMPARE INCOMPLETE"):
            if text not in out.getvalue():
                failures.append(f"the text report lacks {text!r}")
        written = json.loads((tmp / "r.json").read_text())
        if written["verdict"] != "PASS" or written["accepted"] is not None or written["class"] != "A" or "images" in json.loads((tmp / "c.json").read_text()):
            failures.append("the JSON results")
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                main(["compare", str(base), str(good), "--sha256", anchor])
            failures.append("compare ran without --class")
        except SystemExit:
            pass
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
    m = sub.add_parser("compare", allow_abbrev=False, help="judge a candidate run against the verified baseline")
    m.add_argument("baseline", type=Path)
    m.add_argument("run", type=Path)
    m.add_argument("--sha256", required=True, help="the digest of the baseline's SHA256SUMS, as recorded at the freeze")
    m.add_argument("--class", dest="cls", choices=("A", "B"), required=True, help="declared before the candidate was run")
    m.add_argument("--changed", action="append", default=[], help="an asset the candidate changes (repeatable)")
    m.add_argument("--crops", type=Path, help="folder for 1:1 crop sheets of views that need review")
    m.add_argument("--json", type=Path, help="also write the result here")
    args = ap.parse_args(argv)
    try:
        if args.tool == "captures":
            result = check_run(load(args.plan, "the plan"), args.run)
        elif args.tool == "freeze":
            result = freeze(args.plan, args.run, args.repeat, args.out)
        else:
            result = compare(args.baseline, args.run, args.sha256, args.cls, args.changed, args.crops)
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
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
