"""Judge the analyst against frozen.json.txt.

  qualify.py              every fixture; prints one line per fixture and one per comparison that failed
  qualify.py --mutate     the same, then each deliberate defect of the analyst in turn: is it noticed, and where?
  qualify.py --self-test  the grader's own rules on made-up reports

The analyst (analyze.py) is given the bytes of each image and its stimuli and nothing else; this file alone reads
frozen.json.txt. A comparison that fails is printed and counted: nothing is adjusted to make it pass.
Standard library only.
"""
import hashlib
import json
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True          # no __pycache__ behind: the repository's validator scans the whole tree
import analyze                          # noqa: E402
import predict                          # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
JUMPS = {"JMP", "JSR", "BEQ", "BNE", "BLT", "BGE", "BVS", "BVC", "BCS", "BCC"}
MUTATIONS = ("opcode_swap", "assume_big_endian", "linear_sweep", "no_saturation", "linear_addressing",
             "round_like_truncate", "short_stimulus", "assume_header")


def materialise(entry):
    return bytes(int(h, 16) for h in entry["image"]["hex"].split())


def code_addresses(entry):
    """Addresses of instructions and of extension words, from the frozen listing."""
    code, ext = [], set()
    for addr, text in entry["truth"]["listing"]:
        if text is None or text.startswith(".dw"):
            continue
        parts = text.split(None, 1)
        long_source = len(parts) > 1 and parts[1].split(",")[0].strip().startswith("#0x")
        code.append(addr)
        if parts[0] in JUMPS and parts[0] != "RTS" or long_source:
            ext.add(addr + 1)
    return [a for a in code], code + sorted(ext)


def judge(name, entry, report):
    """Every comparison for one fixture: a list of failures (empty when all agree)."""
    fails, truth, expected = [], entry["truth"], entry["expected"]
    layout = report.get("container", {})

    def plain(value):
        return json.loads(json.dumps(value, default=list))     # tuples and lists are one thing in a file

    def same(what, got, want):
        got, want = plain(got), plain(want)
        if got != want:
            fails.append("%s: got %r, frozen %r" % (what, got if len(repr(got)) < 160 else repr(got)[:157] + "...", want if len(repr(want)) < 160 else repr(want)[:157] + "..."))

    if next(iter(expected.values()))["status"] == "error":     # an image on which nothing may run
        runs = report.get("runs", {})
        # the analyst may add stimuli of its own; what must hold is that nothing ran to completion
        same("every stimulus ends in an error with no output",
             all(r["status"] == "error" and not r["outputs"] for r in runs.values()) and set(expected) <= set(runs), True)
        if truth["broken_at"] is None:          # an image the analyst must refuse before decoding anything
            same("nothing decoded", report.get("disassembly"), None)
            same("container problem", "truncated" in (layout.get("problem") or ""), "truncated" in entry["label"])
            if "truncated" not in entry["label"]:
                same("header inconsistency reported", "inconsistent header" in (layout.get("problem") or ""), True)
        else:
            same("unknown instruction located", "instruction at 0x%04X" % truth["broken_at"] in json.dumps(report.get("classification", {})), True)
            code, _ = code_addresses(entry)
            same("the other instructions are listed", [a for a, _ in report.get("disassembly", {}).get("listing", [])], [a for a in code if a != truth["broken_at"]])
        same("label", report.get("classification", {}).get("label", "").startswith("unresolved("), True)
        return fails
    for key in ("entry", "n_p", "n_d", "slot", "little"):
        same("container " + key, layout.get(key), truth[key])
    code, occupied = code_addresses(entry)
    same("listing", report.get("disassembly", {}).get("listing"), [[a, t] for a, t in truth["listing"] if t is not None and not t.startswith(".dw")])
    lower = 4 if truth["headered"] else 0
    spare = sorted(set(range(lower, truth["n_p"])) - set(occupied))
    same("words that are not reachable", sorted(a for a, _ in report.get("disassembly", {}).get("unreachable", [])), spare)
    same("no decode error", report.get("disassembly", {}).get("errors"), [])
    if "unreachable" in truth:
        same("unreachable words that decode as instructions", sum(1 for a, t in report.get("disassembly", {}).get("unreachable", []) if a in truth["unreachable"] and isinstance(t, str)), len(truth["unreachable"]))
    same("label", report.get("classification", {}).get("label"), entry["label"])
    for st in entry["stimuli"]:
        want, got = expected[st["name"]], report.get("runs", {}).get(st["name"])
        if got is None:
            fails.append("%s: the analyst did not run it" % st["name"])
            continue
        same(st["name"] + " status", got["status"], want["status"])
        same(st["name"] + " outputs", got["outputs"], want["outputs"])
        if want["frames"] is not None:
            same(st["name"] + " trace", got.get("frames"), want["frames"])
        same(st["name"] + " facts", report.get("facts", {}).get(st["name"]), want["facts"])
    return fails


# One difference traced to the frozen side, not to the analyst: the verdict against the ORIGINAL frozen file. D1 was
# amended with the owner's approval (below); against the original it is still what it was.
RECORDED = {"gain_raw": ("listing", "D1: both control transfers are listed with the header-based target 0x0007; the image holds 0x0003")}


# ---- the frozen evidence ------------------------------------------------------------------------------------------
# The frozen file as committed in 4beddb9, before any analysis code existed, is kept as frozen.v1.json.txt with its
# bytes unchanged (it was committed under the name frozen.json: every .json under evals/ is validated as an
# operational record; see the deviation report).
FROZEN_ORIGINAL = HERE / "frozen.v1.json.txt"
FROZEN_ORIGINAL_SHA256 = "5713174377cbf47d2045b85799c21d594649d371c06ec3ba660c63312af72701"
FREEZE_COMMIT = "4beddb9"

# Amendment D1, approved by the owner on 2026-12-18 ("Correct D1 while preserving the original frozen listing and
# original results"). In gain_raw the frozen listing carries the targets of the headered programme: freeze.py shifted
# the instruction addresses of the headerless variant and not the targets in the text. The image holds 0x0003 in both
# extension words and the analyst's listing was right. frozen.json.txt is the original with these two entries changed
# and nothing else: the judge re-derives it on every run, and refuses to judge if it differs in anything.
D1 = {"gain_raw": (("BEQ 0x0007", "BEQ 0x0003"), ("JMP 0x0007", "JMP 0x0003"))}
FROZEN = HERE / "frozen.json.txt"
FROZEN_SHA256 = "ab05692c49ad06db50f2c0f0c73b96c74aae2384c9eecfd1609954f08dea2bcc"    # the amended file as committed with D1


def amend(raw):
    """Amendment D1 of the original frozen file, as bytes. ValueError when the original is not what D1 expects."""
    doc = json.loads(raw)
    if (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode() != raw:
        raise ValueError("the original does not re-serialize to itself")
    for name, changes in D1.items():
        listing = doc["fixtures"][name]["truth"]["listing"]
        found = [t for _, t in listing if t in {old for old, _ in changes}]
        if found != [old for old, _ in changes]:
            raise ValueError("%s: D1 expects the listings %r and finds %r" % (name, [old for old, _ in changes], found))
        for entry in listing:
            for old, new in changes:
                if entry[1] == old:
                    entry[1] = new
    return (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode()


def as_named(relative, digest):
    """Is a file under f00/ the one of that digest: as it is now, or as it was committed in the freeze commit?"""
    if hashlib.sha256((HERE / relative).read_bytes()).hexdigest() == digest:
        return True
    root = HERE.parent.parent
    try:
        out = subprocess.run(["git", "-C", str(root), "cat-file", "-p", "%s:%s" % (FREEZE_COMMIT, (HERE / relative).relative_to(root).as_posix())],
                             capture_output=True)
    except OSError:
        return False
    return out.returncode == 0 and hashlib.sha256(out.stdout).hexdigest() == digest


def intact(original, amended):
    """None when the frozen evidence is what it should be; else what is wrong.
    Is the original the committed file; is the amended file exactly the original with D1 applied; is the manual the
    one the expectations were frozen from; are the generators and sources those the file names, now or at the freeze?"""
    if hashlib.sha256(original).hexdigest() != FROZEN_ORIGINAL_SHA256:
        return "frozen.v1.json.txt is not the committed file: sha256 %s" % hashlib.sha256(original).hexdigest()
    try:
        want = amend(original)
    except (ValueError, KeyError, TypeError) as trouble:
        return "amendment D1 cannot be re-derived from the original: %s" % trouble
    if amended != want:
        return "frozen.json.txt is not the original with amendment D1 applied: sha256 %s" % hashlib.sha256(amended).hexdigest()
    if hashlib.sha256(amended).hexdigest() != FROZEN_SHA256:
        return "frozen.json.txt is not the amended file as committed: sha256 %s" % hashlib.sha256(amended).hexdigest()
    doc = json.loads(original)
    if hashlib.sha256((HERE / "isa.md").read_bytes()).hexdigest() != doc["frozen"]["isa_md_sha256"]:
        return "isa.md is not the manual the frozen file was made from"
    for name, digest in sorted(doc["frozen"]["generator"].items()):
        if not as_named(name, digest):
            return "generator %s is neither the file the frozen file was made with nor the one committed in %s" % (name, FREEZE_COMMIT)
    for name, digest in sorted(doc["frozen"]["sources"].items()):
        if not as_named("fixtures/" + name, digest):
            return "fixture source %s is neither the file the frozen file was made from nor the one committed in %s" % (name, FREEZE_COMMIT)
    return None


def load(original=False):
    """The frozen document to judge against: the amended file by default, the original when its verdict is asked for."""
    first, amended = FROZEN_ORIGINAL.read_bytes(), FROZEN.read_bytes()
    problem = intact(first, amended)
    if problem:
        raise SystemExit("frozen evidence: " + problem)      # nothing is judged against evidence that moved
    return json.loads(first if original else amended)


def stimuli_of(entry):
    """What the analyst runs: the frozen stimuli, then its own standard ones."""
    return list(entry["stimuli"]) + [st for st in analyze.STANDARD if st["name"] not in {s["name"] for s in entry["stimuli"]}]


def run_all(mutations=(), with_prediction=True, original=False):
    frozen = load(original)
    results, predictions = {}, {}
    try:
        for name, entry in sorted(frozen["fixtures"].items()):
            analyze.MUTATION = set(mutations)
            try:
                report = analyze.analyse(materialise(entry), entry["stimuli"], keep_frames=True)
                results[name] = judge(name, entry, report)
            except Exception as exc:                   # a defect that breaks the analyst is noticed too
                results[name] = ["analyst failed: %s: %s" % (type(exc).__name__, exc)]
                predictions[name] = None
            else:
                if with_prediction:                   # the mutation campaign is about the judge's comparisons only
                    predictions[name] = predict.check(report, stimuli_of(entry), report.get("runs", {}), report.get("facts", {}))
    finally:
        analyze.MUTATION = set()
    return frozen, results, predictions


# The prediction criteria, as fixed in qualification.md before predict.py existed. Not adjusted after a failure.
EXACT = {"gain", "gain_swap", "gain_table", "gain_raw", "idops", "onepole", "onepole_df", "onepole_padded", "comb",
         "comb_trunc", "ctrlrate", "smooth"}
UNTIL = {"circular", "echoff", "firsat"}          # exact up to the first write of the status register
NO_MODEL = {"control_only", "comb_cut", "comb_short_header", "onepole_unknown"}


def judge_prediction(name, found):
    """(failures, one line to print)."""
    if found is None:
        return ([] if name in NO_MODEL else ["prediction: no model where the criteria require one"]), "prediction: no model"
    if found.get("model") is None:
        return ["prediction: no model from the description reproduces the identification stimulus; tried %s" % found["tried"]], \
               "prediction: NONE of the models tried reproduces the identification stimulus"
    entries = found["stimuli"]
    compared = sum(e.get("compared", 0) for e in entries.values())
    worst = max((e.get("max_error", 0) for e in entries.values()), default=0)
    excluded = sorted(k for k, e in entries.items() if "excluded" in e)
    line = "prediction: %s on %d stimuli, %d samples; model: %s" % (
        "exact" if not worst else "DIFFERS by up to %d" % worst, sum(1 for e in entries.values() if "excluded" not in e), compared, found["model"])
    if excluded:
        line += "; excluded %s" % excluded
    fails = []
    if name in EXACT or name in UNTIL:
        if worst:
            fails.append("prediction: a model from the description differs from the emulator by up to %d" % worst)
        if not compared:
            fails.append("prediction: nothing was compared")
    wrong = {k: e for k, e in entries.items() if "first_difference" in e}
    if wrong:
        first = min(e["first_difference"] for e in wrong.values())
        line += "; the model differs first at frame %d of %s, by up to %d (PC-3, reported)" % (
            first, ", ".join(sorted(wrong)), max(e["max_error_anywhere"] for e in wrong.values()))
    unwritten = sorted(k for k, e in entries.items() if not e["status_register_written"])
    if name in UNTIL and wrong and len(unwritten) == len(entries):
        line += "; no trace shows a write of the status register, so the registered cutoff never comes"
    guesses = {k: e["limit_hypothesis"] for k, e in entries.items() if "limit_hypothesis" in e}
    if guesses:
        k, g = sorted(guesses.items())[0]
        line += "; after the fact: with the accumulator limited after each product while bit 0 of the value read at each control tick (%s) is 1, the %d samples of %s from the first tick are %s" % (
            g["ticks"], g["samples"], k, "exact" if not g["max_error"] else "still off by up to %d" % g["max_error"])
    if found.get("ambiguous"):
        line += "; a second choice also reproduces the identification stimulus: %s" % found["ambiguous"]
    return fails, line


def verdict(name, fails, original=False):
    """"agrees", "recorded" (against the original frozen file: every failure is the recorded frozen-side difference) or "differs"."""
    if not fails:
        return "agrees"
    if original and name in RECORDED and all(f.startswith(RECORDED[name][0] + ":") for f in fails):
        return "recorded"
    return "differs"


def campaign():
    """Each deliberate defect switched on alone. Noticed when a comparison fails that passes without the defect."""
    _, base, _ = run_all()
    print("mutations: each defect switched on alone; noticed when a comparison fails that passes without it")
    undetected = []
    for mutation in MUTATIONS:
        _, results, _ = run_all((mutation,), with_prediction=False)
        hit = {n: [f for f in fails if f not in base[n]] for n, fails in results.items()}
        hit = {n: f for n, f in hit.items() if f}
        print("  %-20s noticed by %2d of %d fixtures (%s); first: %s" % (
            mutation, len(hit), len(results), ", ".join(sorted(hit)[:4]) or "none",
            hit[sorted(hit)[0]][0][:150] if hit else "NOTHING"))
        if not hit:
            undetected.append(mutation)
    return undetected


def self_test():
    """The judge on made-up reports: a faithful report passes, and each kind of unfaithfulness is a failure."""
    # header, three instructions (one with an extension word), one unused word, one data word
    entry = {"image": {"hex": "00 00 04 00 00 09 00 00 01 00 00 00 02 80 04 02 04 81 40 ff ff 00 00 04 ff ff ff 00 2d"},
             "label": "gain", "note": "", "source": "", "kind": "base",
             "truth": {"entry": 4, "n_p": 9, "n_d": 1, "slot": 3, "little": False, "headered": True,
                       "listing": [[4, "MOVE ADC, R4"], [5, "MOVE R4, DAC"], [6, "JMP 0x0004"], [8, None]], "broken_at": None},
             "stimuli": [{"name": "impulse", "inputs": [7], "params": []}],
             "expected": {"impulse": {"status": "ok", "outputs": [7], "frames": [[3, [["R", "ADC"], ["W", "DAC"]]]],
                                      "facts": {"frames": 1}}}}
    good = {"container": {"entry": 4, "n_p": 9, "n_d": 1, "slot": 3, "little": False, "problem": None},
            "disassembly": {"listing": [[4, "MOVE ADC, R4"], [5, "MOVE R4, DAC"], [6, "JMP 0x0004"]],
                            "unreachable": [[8, "invalid"]], "errors": []},
            "runs": {"impulse": {"status": "ok", "outputs": [7], "frames": [[3, [["R", "ADC"], ["W", "DAC"]]]]}},
            "facts": {"impulse": {"frames": 1}}, "classification": {"label": "gain"}}
    if judge("made-up", entry, good):
        raise RuntimeError("a faithful report must pass: %r" % judge("made-up", entry, good))
    import copy
    for change, what in ((lambda r: r["runs"]["impulse"]["outputs"].__setitem__(0, 6), "one wrong sample"),
                         (lambda r: r["disassembly"]["listing"].pop(), "an instruction missing"),
                         (lambda r: r["disassembly"]["unreachable"].clear(), "an unreachable word called code"),
                         (lambda r: r["container"].__setitem__("n_d", 2), "a wrong memory map"),
                         (lambda r: r["classification"].__setitem__("label", "one_pole"), "a wrong label"),
                         (lambda r: r["facts"]["impulse"].__setitem__("frames", 2), "wrong facts"),
                         (lambda r: r["runs"]["impulse"]["frames"][0].__setitem__(0, 4), "a wrong schedule")):
        bad = copy.deepcopy(good)
        change(bad)
        if not judge("made-up", entry, bad):
            raise RuntimeError("not noticed: " + what)
    # the frozen evidence is checked before anything is judged: the committed original, the amendment, its manual, its sources
    original, amended = FROZEN_ORIGINAL.read_bytes(), FROZEN.read_bytes()
    if intact(original, amended) is not None:
        raise RuntimeError("the committed frozen files must be intact: %s" % intact(original, amended))
    if amend(original) != amended:
        raise RuntimeError("frozen.json.txt must be the original with amendment D1 applied and nothing else")
    if intact(original + b"\n", amended) is None:
        raise RuntimeError("a changed original must be refused")
    if intact(original, amended + b"\n") is None:
        raise RuntimeError("a changed amended file must be refused")
    for change in (lambda d: d["fixtures"]["gain"]["truth"]["listing"][0].__setitem__(1, "NOP"),
                   lambda d: d["fixtures"]["gain"]["expected"]["impulse"]["outputs"].__setitem__(0, 1),
                   lambda d: d["fixtures"]["gain_raw"]["truth"]["listing"][5].__setitem__(1, "BEQ 0x0005")):
        doc = json.loads(amended)
        change(doc)
        if intact(original, (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode()) is None:
            raise RuntimeError("an amended file that changes anything but D1 must be refused")
    if [t for _, t in json.loads(original)["fixtures"]["gain_raw"]["truth"]["listing"] if t.endswith("0x0007")] != ["BEQ 0x0007", "JMP 0x0007"]:
        raise RuntimeError("the original must still hold the two entries D1 corrects")
    # the verdict on the recorded difference: against the original it is "recorded", against the amended file "differs"
    if verdict("gain_raw", ["listing: got BEQ 0x0003, frozen BEQ 0x0007"], original=True) != "recorded" \
            or verdict("gain_raw", ["listing: got BEQ 0x0003, frozen BEQ 0x0007", "outputs: got [1], frozen [2]"], original=True) != "differs" \
            or verdict("gain_raw", ["listing: got BEQ 0x0003, frozen BEQ 0x0007"]) != "differs" \
            or verdict("gain", [], original=True) != "agrees":
        raise RuntimeError("the verdict on a recorded difference")
    print("qualify: self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        _, results, predictions = run_all()
        for name, fails in sorted(results.items()):
            print("%-20s %s" % (name, "agrees with the frozen file" if not fails else "DIFFERS"))
            for f in fails[:6]:
                print("    " + f)
            extra, line = judge_prediction(name, predictions.get(name))
            print("    " + line)
            for f in extra:
                print("    " + f)
        missed = sum(bool(judge_prediction(n, predictions.get(n))[0]) for n in results)
        bad = sum(bool(f) for f in results.values()) + missed
        print("%d of %d fixtures agree with the frozen file, amendment D1 applied" % (len(results) - sum(bool(f) for f in results.values()), len(results)))
        print("prediction: %d fixture%s outside%s its criterion" % (missed, "s are" if missed != 1 else " is", "" if missed else "") if missed
              else "prediction: every fixture meets its criterion")
        # the verdict that stands for the original: the amendment corrects a listing, not a result
        _, before, _ = run_all(original=True, with_prediction=False)
        recorded = sorted(n for n, f in before.items() if verdict(n, f, original=True) == "recorded")
        others = sorted(n for n, f in before.items() if f and verdict(n, f, original=True) != "recorded")
        print("against the original frozen file: %d of %d fixtures agree; recorded frozen-side difference%s: %s%s" % (
            len(before) - sum(bool(f) for f in before.values()), len(before), "s" if len(recorded) != 1 else "",
            ", ".join(recorded) or "none", "; differing otherwise: " + ", ".join(others) if others else ""))
        if "--mutate" in sys.argv:
            undetected = campaign()
            print("defects no comparison notices: %s" % (undetected or "none"))
            bad += len(undetected)
        sys.exit(1 if bad else 0)
