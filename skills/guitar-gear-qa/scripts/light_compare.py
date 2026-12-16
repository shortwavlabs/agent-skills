#!/usr/bin/env python3
"""Read linear renders as radiance, and compare a real-time rig with its Blender master one light term at a time.

  light_compare.py measure IMAGE --exposure EV --region NAME:X,Y,W,H [--region ...] [--json OUT.json]
  light_compare.py split --ref TERM=IMAGE ... --cand TERM=IMAGE ... --ref-exposure EV --cand-exposure EV
                   --region NAME:X,Y,W,H [--region ...] [--full full] [--tolerance 0.10] [--json OUT.json]
  light_compare.py --self-test

Images are linear renders: Blender's Standard view (studio_probe.py writes them), or a real-time page with tone
mapping off and sRGB output. A code c in 0..1 is radiance srgb_to_linear(c) / 2**EV. A region is given in fractions of
the image, X,Y from the top left (0.5,0.5,0.1,0.1 is a tenth-size box whose corner is the centre), so one region
serves two images of different sizes; its value is the mean linear grey (R + G + B) / 3 over the box.

measure  Radiance per region of one image: a lamp seen in the mirror ball, the white card, a patch of the ground.
         A region where more than 1 % of the pixels sit at the top code is reported CLIPPED: lower the EV and render
         again, because a clipped value measures nothing.
split    The reference and the candidate each give one image per light term (for example key, rest, full; the
         same view, the same terms). Per region and term it prints both radiances and their ratio, and flags:
           MASKED        the totals agree within --tolerance but a term does not: two errors that cancel. Tuning
                         the total further will make one view right and the next wrong; fix the term
           DIFFERS       the total and at least one term disagree
           NOT ADDITIVE  on one side the terms do not add up to the total (5 %): something else emits light (an LED,
                         an emissive card left on), a term is missing, or the images are not linear
           DARK          both totals are below one code of the images: the region measures nothing
         A split needs the total and at least one other term. Two values closer than one code of the coarser image
         count as equal, so a term that is zero on both sides (a lamp that does not reach the region) agrees, while
         zero on the reference and light on the candidate is off.
         --tolerance is a reading aid for deciding where to look, not an acceptance threshold: the owner accepts
         the look, and a rig can sit inside the tolerance everywhere and still look wrong.

         MASKED and DIFFERS are readings at a tolerance you chose, so they do not change the exit status.

Both commands also mark a region LOW when an 8-bit image holds it in its bottom 8 codes: one code is then a large step
in radiance. Capture that image at a higher EV (each side has its own), or in 16 bits.

Exit status: 0 measured; 1 a measurement that cannot be trusted (a CLIPPED or DARK region, NOT ADDITIVE terms); 2 a usage or
file error. This is a diagnostic, not a gate.

PNG support: 8-bit and 16-bit, grey, grey+alpha, RGB and RGBA, non-interlaced (image_compare.py's codec, beside this
file). Alpha is ignored. Pure Python: a 16-bit 1440 px image takes several seconds to decode.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_compare import CHANNELS, PNGError, png_bytes, png_scanlines  # noqa: E402  the PNG codec is image_compare.py's

ADDITIVITY = 0.05
CLIP_SHARE = 0.01
LOW_CODES = 8


class InputError(ValueError):
    """A file or argument this tool cannot use; the message says why."""


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def read_png(path) -> tuple:
    """(width, height, channels, bit depth, rows): rows are the unfiltered scanlines, top row first."""
    try:
        w, h, depth, ctype, rows, _ = png_scanlines(path, depths=(8, 16))
    except OSError as e:
        raise InputError(f"cannot read {path}: {type(e).__name__}") from None
    except zlib.error:
        raise InputError(f"{path}: damaged image data") from None
    except PNGError as e:
        raise InputError(str(e)) from None
    return w, h, CHANNELS[ctype], depth, rows


def parse_region(text: str) -> tuple:
    name, sep, box = text.partition(":")
    parts = box.split(",")
    try:
        x, y, w, h = (float(p) for p in parts)
    except ValueError:
        raise InputError(f"--region is NAME:X,Y,W,H in fractions of the image: {text}") from None
    if not sep or not name or not (0 <= x < 1 and 0 <= y < 1 and w > 0 and h > 0 and x + w <= 1.000001 and y + h <= 1.000001):
        raise InputError(f"--region is NAME:X,Y,W,H in fractions of the image, inside 0..1: {text}")
    return name, x, y, w, h


def region_value(image: tuple, region: tuple, exposure: float) -> dict:
    """Mean linear radiance over the region, and the share of its samples at the top code."""
    w, h, channels, depth, rows = image
    _, fx, fy, fw, fh = region
    x0, y0 = int(fx * w), int(fy * h)
    x1, y1 = max(x0 + 1, min(w, round((fx + fw) * w))), max(y0 + 1, min(h, round((fy + fh) * h)))
    colour = (0,) if channels < 3 else (0, 1, 2)
    step, top = depth // 8, (1 << depth) - 1
    total = clipped = count = codes = 0
    for y in range(y0, y1):
        row = rows[y]
        for x in range(x0, x1):
            base = x * channels * step
            for c in colour:
                i = base + c * step
                code = row[i] if step == 1 else (row[i] << 8) | row[i + 1]
                total += srgb_to_linear(code / top)
                clipped += code == top
                codes += code
                count += 1
    return {"radiance": total / count / 2.0 ** exposure, "clipped_share": clipped / count, "pixels": (x1 - x0) * (y1 - y0),
            "low": depth == 8 and codes / count < LOW_CODES, "one_code": srgb_to_linear(1 / top) / 2.0 ** exposure}


def measure(image_path, exposure: float, regions: list) -> dict:
    image = read_png(image_path)
    out = {"image": str(image_path), "size": [image[0], image[1]], "bit_depth": image[3], "exposure": exposure, "regions": {}}
    for region in regions:
        v = region_value(image, region, exposure)
        v["clipped"] = v["clipped_share"] > CLIP_SHARE
        out["regions"][region[0]] = v
    return out


def parse_terms(items: list, side: str) -> dict:
    terms = {}
    for item in items:
        name, sep, path = item.partition("=")
        if not sep or not name or not path or name in terms:
            raise InputError(f"--{side} is TERM=IMAGE, each term once: {item}")
        terms[name] = path
    return terms


def judge(ref: dict, cand: dict, full: str, tolerance: float, floor: float = 0.0) -> dict:
    """Flags for one region from {term: radiance} on each side. Pure arithmetic, tested without images.

    floor is the radiance of one code of the coarser image: two values closer than that are the same measurement."""
    if len(ref) < 2:
        raise InputError(f"a split needs the total ({full}) and at least one other term: with the total alone nothing is split")
    flags = []
    ratios = {t: cand[t] / ref[t] if ref[t] > 0 else None for t in ref}

    def differs(t):
        return abs(cand[t] - ref[t]) > max(tolerance * ref[t], floor)

    off = [t for t in ref if t != full and differs(t)]
    if ref[full] <= floor and cand[full] <= floor:
        flags.append("DARK")
    elif off and not differs(full):
        flags.append("MASKED")
    elif off or differs(full):
        flags.append("DIFFERS")
    residual = {}
    for side, values in (("ref", ref), ("cand", cand)):
        parts = sum(v for t, v in values.items() if t != full)
        residual[side] = (parts - values[full]) / values[full] if values[full] > 0 else None
        if abs(parts - values[full]) > max(ADDITIVITY * values[full], floor * (len(values) - 1)):
            flags.append(f"NOT ADDITIVE ({side})")
    return {"ratios": ratios, "terms_off": off, "additivity_residual": residual, "flags": flags}


def split(ref_terms: dict, cand_terms: dict, ref_ev: float, cand_ev: float, regions: list, full: str, tolerance: float) -> dict:
    if set(ref_terms) != set(cand_terms):
        raise InputError(f"the two sides name different terms: {sorted(ref_terms)} and {sorted(cand_terms)}")
    if full not in ref_terms:
        raise InputError(f"no term named {full!r}: pass the total as {full}=IMAGE on both sides, or name it with --full")
    if len(ref_terms) < 2:
        raise InputError(f"a split needs the total ({full}) and at least one other term: with the total alone nothing is split")
    images = {side: {t: read_png(p) for t, p in terms.items()} for side, terms in (("ref", ref_terms), ("cand", cand_terms))}
    out = {"full": full, "tolerance": tolerance, "regions": {}, "clipped": [], "low": []}
    for region in regions:
        values = {"ref": {}, "cand": {}}
        floor = 0.0
        for side, ev in (("ref", ref_ev), ("cand", cand_ev)):
            for term, image in images[side].items():
                v = region_value(image, region, ev)
                values[side][term] = v["radiance"]
                floor = max(floor, v["one_code"])
                if v["clipped_share"] > CLIP_SHARE:
                    out["clipped"].append(f"{region[0]} / {side} / {term}")
                if v["low"] and term == full:
                    out["low"].append(f"{region[0]} / {side} / {term}")
        out["regions"][region[0]] = {"ref": values["ref"], "cand": values["cand"], "one_code": floor, **judge(values["ref"], values["cand"], full, tolerance, floor)}
    return out


def print_split(result: dict) -> None:
    for name, r in result["regions"].items():
        print(f"region {name}" + ("   " + ", ".join(r["flags"]) if r["flags"] else ""))
        for term in r["ref"]:
            ratio = r["ratios"][term]
            mark = "  <-- off" if term in r["terms_off"] else ""
            print(f"  {term:12s} ref {r['ref'][term]:10.4f}  cand {r['cand'][term]:10.4f}  ratio " + ("   n/a" if ratio is None else f"{ratio:6.3f}") + mark)
        res = r["additivity_residual"]
        print("  terms minus total: " + ", ".join(f"{side} " + ("n/a" if v is None else f"{v:+.1%}") for side, v in res.items()))
    for item in result["clipped"]:
        print(f"CLIPPED {item}: lower the exposure and render again")
    for item in result["low"]:
        print(f"LOW {item}: in the bottom {LOW_CODES} codes of an 8-bit image; capture it at a higher exposure or in 16 bits")


# ---- self-test --------------------------------------------------------------------------------------------------

def write_png(path, width: int, height: int, pixel, depth: int = 16, filter_type: int = 0) -> None:
    """A small RGB PNG from pixel(x, y) -> (r, g, b) codes; used by the self-test only."""
    rows = [b"".join(v.to_bytes(depth // 8, "big") for x in range(width) for v in pixel(x, y)) for y in range(height)]
    Path(path).write_bytes(png_bytes(width, height, rows, ctype=2, filters=(filter_type,), depth=depth))


def linear_to_code(x: float, top: int) -> int:
    c = x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return max(0, min(top, round(c * top)))


def self_test() -> int:
    failures = []

    def expect(name, got, want, tol=None):
        ok = (got is not None and abs(got - want) <= tol) if tol is not None else got == want
        if not ok:
            failures.append(f"{name}: got {got!r}, expected {want!r}")

    def refused(name, fn, *args):
        try:
            fn(*args)
        except InputError:
            return
        failures.append(f"{name}: accepted")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def flat(name: str, left: float, right: float, depth: int = 16, filter_type: int = 0, size=(40, 20)) -> str:
            """Left half and right half at two linear values (after exposure 0)."""
            top = (1 << depth) - 1
            path = tmp / name
            write_png(path, size[0], size[1], lambda x, y: (linear_to_code(left if x < size[0] // 2 else right, top),) * 3, depth, filter_type)
            return str(path)

        left, right = parse_region("left:0.05,0.1,0.4,0.8"), parse_region("right:0.55,0.1,0.4,0.8")
        for depth in (8, 16):
            for filter_type in range(5):
                m = measure(flat(f"f{depth}_{filter_type}.png", 0.2, 0.6, depth, filter_type), 0.0, [left, right])
                tol = 0.004 if depth == 8 else 0.0001
                expect(f"{depth}-bit, filter {filter_type}, left", m["regions"]["left"]["radiance"], 0.2, tol)
                expect(f"{depth}-bit, filter {filter_type}, right", m["regions"]["right"]["radiance"], 0.6, tol)
        expect("exposure -4 scales by 16", measure(flat("ev.png", 0.5, 0.5), -4.0, [left])["regions"]["left"]["radiance"], 8.0, 0.002)
        expect("clipped region is flagged", measure(flat("clip.png", 1.0, 0.5), 0.0, [left, right])["regions"]["left"]["clipped"], True)
        expect("unclipped region is not", measure(flat("clip.png", 1.0, 0.5), 0.0, [left, right])["regions"]["right"]["clipped"], False)
        expect("another image size, same fractions", measure(flat("big.png", 0.2, 0.6, size=(90, 30)), 0.0, [right])["regions"]["right"]["radiance"], 0.6, 0.0001)

        # A candidate whose total matches while its key is too weak and its fill too strong (left), and a true match (right).
        ref = {"key": flat("r_key.png", 0.30, 0.30), "rest": flat("r_rest.png", 0.10, 0.10), "full": flat("r_full.png", 0.40, 0.40)}
        cand = {"key": flat("c_key.png", 0.20, 0.30), "rest": flat("c_rest.png", 0.20, 0.10), "full": flat("c_full.png", 0.40, 0.40)}
        r = split(ref, cand, 0.0, 0.0, [left, right], "full", 0.10)
        expect("opposite errors behind a matching total", r["regions"]["left"]["flags"], ["MASKED"])
        expect("the terms that are off", sorted(r["regions"]["left"]["terms_off"]), ["key", "rest"])
        expect("a true match has no flag", r["regions"]["right"]["flags"], [])
        expect("ratio of the key", r["regions"]["left"]["ratios"]["key"], 2 / 3, 0.002)
        cand_ev = {k: flat(f"e_{k}.png", v / 4, v / 4) for k, v in (("key", 0.30), ("rest", 0.10), ("full", 0.40))}
        expect("sides at different exposures", split(ref, cand_ev, 0.0, -2.0, [left], "full", 0.10)["regions"]["left"]["flags"], [])
        dim = {"key": flat("d_key.png", 0.15, 0.3), "rest": flat("d_rest.png", 0.05, 0.1), "full": flat("d_full.png", 0.20, 0.4)}
        expect("a total that differs", split(ref, dim, 0.0, 0.0, [left], "full", 0.10)["regions"]["left"]["flags"], ["DIFFERS"])
        led = dict(cand, full=flat("l_full.png", 0.40, 0.55))
        expect("an emitter outside the terms", split(ref, led, 0.0, 0.0, [right], "full", 0.10)["regions"]["right"]["flags"], ["DIFFERS", "NOT ADDITIVE (cand)"])
        expect("clipping is listed", split(ref, dict(cand, key=flat("k_clip.png", 1.0, 0.3)), 0.0, 0.0, [left], "full", 0.1)["clipped"], ["left / cand / key"])
        refused("different terms on the two sides", split, ref, {"key": cand["key"], "full": cand["full"]}, 0.0, 0.0, [left], "full", 0.1)
        refused("no total", split, {"key": ref["key"]}, {"key": cand["key"]}, 0.0, 0.0, [left], "full", 0.1)
        refused("the total alone", split, {"full": ref["full"]}, {"full": cand["full"]}, 0.0, 0.0, [left], "full", 0.1)
        zero = {"key": flat("z_key.png", 0.40, 0.40), "rest": flat("z_rest.png", 0.0, 0.0), "full": flat("z_full.png", 0.40, 0.40)}
        expect("identical images with a zero term", split(zero, dict(zero), 0.0, 0.0, [left], "full", 0.10)["regions"]["left"]["flags"], [])
        black = {"key": flat("b_key.png", 0.0, 0.0), "full": flat("b_full.png", 0.0, 0.0)}
        expect("a region with no light", split(black, dict(black), 0.0, 0.0, [left], "full", 0.10)["regions"]["left"]["flags"], ["DARK"])
        expect("a dark 8-bit region is LOW", measure(flat("low8.png", 0.0005, 0.2, 8), 0.0, [left, right])["regions"]["left"]["low"], True)
        expect("the same in 16 bits is not", measure(flat("low16.png", 0.0005, 0.2, 16), 0.0, [left])["regions"]["left"]["low"], False)
        expect("a lit 8-bit region is not", measure(flat("low8.png", 0.0005, 0.2, 8), 0.0, [right])["regions"]["right"]["low"], False)
        expect("LOW total is listed", split(ref, dict(cand, full=flat("lo_full.png", 0.0005, 0.4, 8)), 0.0, 0.0, [left], "full", 0.1)["low"], ["left / cand / full"])
        (tmp / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"junk")
        refused("damaged PNG", read_png, tmp / "broken.png")
        (tmp / "text.png").write_text("not an image")
        refused("not a PNG", read_png, tmp / "text.png")
        refused("missing file", read_png, tmp / "absent.png")
    expect("judge: zero reference term", judge({"key": 0.0, "full": 0.4}, {"key": 0.1, "full": 0.4}, "full", 0.1)["flags"][0], "MASKED")
    same = {"key": 0.4, "rest": 0.0, "full": 0.4}
    expect("judge: a term that is zero on both sides agrees", judge(same, dict(same), "full", 0.1)["flags"], [])
    expect("judge: zero against light is still off", judge(same, {"key": 0.3, "rest": 0.1, "full": 0.4}, "full", 0.1)["terms_off"], ["key", "rest"])
    expect("judge: within one code of zero agrees", judge(same, dict(same, rest=0.0002), "full", 0.1, floor=0.0003)["flags"], [])
    expect("judge: beyond one code of zero does not", judge(same, dict(same, rest=0.0004), "full", 0.1, floor=0.0003)["flags"], ["MASKED"])
    expect("judge: the floor does not hide a real difference", judge({"key": 0.3, "full": 0.3}, {"key": 0.2, "full": 0.2}, "full", 0.1, floor=0.0003)["flags"], ["DIFFERS"])
    dark = {"key": 0.0, "full": 0.0}
    expect("judge: no light on either side is DARK, not a match", judge(dark, dict(dark), "full", 0.1)["flags"], ["DARK"])
    refused("judge: the total alone", judge, {"full": 0.4}, {"full": 0.4}, "full", 0.1)
    for bad in ("a", "a:1,2,3", "a:0.5,0.5,0.6,0.1", ":0,0,1,1", "a:0,0,0,1", "a:x,0,1,1"):
        refused(f"region {bad}", parse_region, bad)
    refused("term without a file", parse_terms, ["key="], "ref")
    refused("term given twice", parse_terms, ["key=a.png", "key=b.png"], "ref")
    for line in failures:
        print("FAIL", line)
    print("light_compare.py self-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="light_compare.py", allow_abbrev=False, description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true", help="run the built-in fixtures and exit")
    sub = ap.add_subparsers(dest="command")
    me = sub.add_parser("measure", help="radiance per region of one linear image")
    me.add_argument("image")
    me.add_argument("--exposure", type=float, required=True, help="EV the image was rendered at")
    sp = sub.add_parser("split", help="reference against candidate, one light term at a time")
    sp.add_argument("--ref", action="append", default=[], metavar="TERM=IMAGE", required=True)
    sp.add_argument("--cand", action="append", default=[], metavar="TERM=IMAGE", required=True)
    sp.add_argument("--ref-exposure", type=float, required=True)
    sp.add_argument("--cand-exposure", type=float, required=True)
    sp.add_argument("--full", default="full", help="the term that is the total (default: full)")
    sp.add_argument("--tolerance", type=float, default=0.10, help="relative difference worth a look (default 0.10); not an acceptance threshold")
    for p in (me, sp):
        p.add_argument("--region", action="append", default=[], metavar="NAME:X,Y,W,H", required=True, help="fractions of the image, from the top left")
        p.add_argument("--json", help="also write the result here")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.command is None:
        ap.print_help()
        return 2
    try:
        regions = [parse_region(r) for r in args.region]
        if args.command == "measure":
            result = measure(args.image, args.exposure, regions)
            for name, v in result["regions"].items():
                print(f"{name:16s} radiance {v['radiance']:10.4f}  ({v['pixels']} px)" + ("  CLIPPED: lower the exposure and render again" if v["clipped"] else "")
                      + (f"  LOW: bottom {LOW_CODES} codes of an 8-bit image; raise the exposure or capture 16 bits" if v["low"] else ""))
            flagged = any(v["clipped"] for v in result["regions"].values())
        else:
            if not 0 < args.tolerance < 1:
                raise InputError("--tolerance is a fraction between 0 and 1")
            result = split(parse_terms(args.ref, "ref"), parse_terms(args.cand, "cand"), args.ref_exposure, args.cand_exposure, regions, args.full, args.tolerance)
            print_split(result)
            flagged = bool(result["clipped"]) or any(f == "DARK" or f.startswith("NOT ADDITIVE") for r in result["regions"].values() for f in r["flags"])
        if args.json:
            Path(args.json).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: cannot write the result: {type(e).__name__}", file=sys.stderr)
        return 2
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
