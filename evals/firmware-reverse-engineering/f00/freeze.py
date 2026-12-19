"""The generator of the F00 expectations. It builds every fixture, runs the reference interpreter and the oracles, and
compares the document with the first freeze as committed, frozen.v1.json.txt. It was run once, before any analysis
code existed; the result was committed, and the analyst side was then written against the manual alone and judged by
qualify.py against that file.

It writes nothing, in any mode. Run with no argument it builds the document again and says whether it is the first
freeze byte for byte over the fixture sources that freeze named, apart from the digests of the generator's own files,
which it reports. Run with --self-test it tests that comparison and
its own refusals on planted differences. Until it was changed it wrote its file whenever it ran, and was run by
mistake twice.

Three things had to agree before anything was frozen, and must still agree for the document to be built:
  - decode vectors worked out by hand from isa.md, against the assembler;
  - the reference interpreter, against the mathematical oracle of each fixture;
  - nothing: a disagreement stops the build with a message. Nothing is adjusted to make them agree.
Standard library only.
"""
import contextlib
import hashlib
import io
import json
import pathlib
import sys

import fx16
import oracles
import refsim
import tracefacts

HERE = pathlib.Path(__file__).resolve().parent
AMP = 8000
SINE = [0, 12539, 23170, 30273, 32768, 30273, 23170, 12539, 0, -12539, -23170, -30273, -32768, -30273, -23170, -12539]
SMALL = [1, -1, 2, -2, 7, -7, 100, -100, 1000, -1000, 4095, -4096, 8000, -8000, 123, -456]

# (expected text, or None for an encoding isa.md makes invalid; the words)
VECTORS = [
    ("MOVE ADC, R4", [0x028004]), ("MOVE #5, R0", [0x024500]), ("MOVE #0x0200, R2", [0x02FE02, 0x000200]),
    ("MOVE (R1), R6", [0x023106]), ("MOVE (R0)+, R5", [0x021005]), ("MOVE (R3)-, R7", [0x022307]),
    ("MOVE R4, (R2)+", [0x020412]), ("MOVE R5, A", [0x020508]), ("MOVE R5, SR", [0x020509]),
    ("MOVE R5, DAC", [0x020581]), ("MOVE #8, M0", [0x02488C]), ("MOVE #0x0200, B0", [0x02FE88, 0x000200]),
    ("MOVE R7, X", [0x020786]), ("MOVE FRAME, R4", [0x028204]), ("ADD #1, R7", [0x044107]),
    ("ADD R6, A", [0x050600]), ("SUB R5, R7", [0x060507]), ("SUB R4, A", [0x070400]),
    ("AND #1, R4", [0x084104]), ("AND #0xFFFF, R6", [0x08FE06, 0x00FFFF]), ("OR #0, R5", [0x0A4005]),
    ("LSR R6", [0x0CFF06]), ("ASL R5", [0x0EFF05]), ("NEG R4", [0x10FF04]), ("CMP #7, R6", [0x124706]),
    ("CMP #0, A", [0x124008]), ("MAC R6, R7", [0x140607]), ("MAC (R1)+, R5", [0x141105]),
    ("MPY R4, R6", [0x160406]), ("MPY R1, #2", [0x160142]), ("MACP R0, R1", [0x180001]),
    ("STR DAC", [0x20FF81]), ("STR (R2)+", [0x20FF12]), ("STA (R2)", [0x22FF32]), ("SAT", [0x24FFFF]),
    ("CLR", [0x26FFFF]), ("RND", [0x28FFFF]), ("JMP 0x0021", [0x40FFFF, 0x000021]),
    ("JSR 0x0040", [0x42FFFF, 0x000040]), ("RTS", [0x44FFFF]), ("BEQ 0x0007", [0x48FFFF, 0x000007]),
    ("BNE 0x0009", [0x4AFFFF, 0x000009]), ("BLT 0x0002", [0x4CFFFF, 0x000002]),
    ("BGE 0x0003", [0x4EFFFF, 0x000003]), ("BVS 0x0004", [0x50FFFF, 0x000004]),
    ("BVC 0x0005", [0x52FFFF, 0x000005]), ("BCS 0x0006", [0x54FFFF, 0x000006]),
    ("BCC 0x0008", [0x56FFFF, 0x000008]),
    (None, [0x000000]), (None, [0xFFFFFF]), (None, [0x7F0000]), (None, [0x084108]),      # AND to A
    (None, [0x024546]), (None, [0x2AFFFF]), (None, [0x020A04]), (None, [0x021404]),      # mode on R4
    (None, [0x029004]), (None, [0x02C004]), (None, [0x050604]), (None, [0x0C0406]),      # LSR with a source
    (None, [0x20FF41]), (None, [0x180401]), (None, [0x44FF04]), (None, [0x48FF04, 0x000007]),
    (None, [0x02FF04]), (None, [0x030504]), (None, [0x02FE00, 0xFF0000]), (None, [0x40FFFF, 0x010000]),
    (None, [0x0205FE]), (None, [0x1401FE, 0x001000]), (None, [0x084109]), (None, [0x20FF08]),
]


def stimulus(name, values, params=()):
    return {"name": name, "inputs": list(values), "params": [list(p) for p in params]}


def basic():
    return [stimulus("impulse", [AMP] + [0] * 63), stimulus("step", [AMP] * 64),
            stimulus("sine", [SINE[k % 16] for k in range(64)])]


def amplitudes():
    return [stimulus("impulse_a%d" % a, [a] + [0] * 63) for a in (1, 3, 7, 20, 50, 100, 800, 3000, 8000, 32000)]


# the stimuli whose whole trace is kept: the others are judged by their facts and their outputs
FRAME_TRACE = ("impulse", "identity", "step_param")
CONTROL = [stimulus("control", [AMP] * 160, [(8, 0, 32767), (96, 0, 0)])]
STIMULI = {
    "gain": basic(), "onepole": basic() + amplitudes(), "onepole_df": basic() + amplitudes(),
    "circular": basic(), "comb": basic(), "comb_trunc": basic(), "echoff": basic(),
    "firsat": [stimulus("step_param", [32000] * 64, [(20, 0, 1), (40, 0, 0)]), stimulus("impulse", [32000] + [0] * 63)],
    "smooth": CONTROL, "ctrlrate": CONTROL, "control_only": [stimulus("impulse", [AMP] + [0] * 63)],
    "idops": [stimulus("identity", SMALL * 3)],
}

# name, source, label (what the programme was designed to do), note
BASE = [
    ("gain", "gain", "gain", "y = round(g x), g = 19661 / 2^15 from data ROM; no state"),
    ("onepole", "onepole", "one_pole", "y += a (x - y) with a = 9830 / 2^15; one state word at 0x0100, stored truncated; increment form"),
    ("onepole_df", "onepole_df", "one_pole", "y = a x + b y with a = 9830, b = 22938; direct form, two coefficients, one rounding point"),
    ("circular", "circular", "fir", "y = (x + x[n-4]) / 2: a circular buffer of eight at 0x0200 with two pointers"),
    ("comb", "comb", "feedback_comb", "y = x + g y[n-5], g = 0.75: the output recirculates through five words at 0x0300; rounding store"),
    ("comb_trunc", "comb_trunc", "feedback_comb", "the same loop with a truncating store"),
    ("echoff", "echoff", "fir", "y = x + g x[n-5]: the input is delayed in five words at 0x0300, nothing recirculates"),
    ("firsat", "firsat", "fir", "four taps of 29491 / 2^15 through MACP and two circular buffers; parameter 0 of the mailbox selects saturation, read every eighth frame"),
    ("smooth", "smooth", "smoothed_gain", "a gain whose coefficient follows the mailbox through c += (t - c) / 16; the mailbox is read every sixteenth frame"),
    ("ctrlrate", "ctrlrate", "stepped_gain", "a gain whose coefficient is set to the mailbox value every sixteenth frame"),
    ("control_only", "control_only", "no_audio_path", "no ADC and no DAC: a control programme with a delay loop"),
    ("idops", "idops", "pass_through", "the qualification programme: y = x while every instruction runs once a frame"),
]
# name, base, transform, label, note
VARIANTS = [
    ("gain_swap", "gain", "swap", "gain", "every word stored least significant byte first"),
    ("gain_raw", "gain", "raw", "gain", "no header: the programme starts at word 0"),
    ("gain_table", "gain", "table", "gain", "sixteen unreachable words after the code that decode as instructions"),
    ("onepole_padded", "onepole", "padded", "one_pole", "program words in four-byte slots with a zero pad byte"),
    ("comb_cut", "comb", "cut", "unresolved(truncated image)", "the last byte of the file is missing"),
    ("comb_short_header", "comb", "short_header", "unresolved(inconsistent header)", "the header understates program space by one word"),
    ("onepole_unknown", "onepole", "unknown", "unresolved(unknown instruction)", "the MAC instruction is an invalid opcode"),
]


def packed(words_p, words_d, slot=3, little=False):
    out = bytearray()
    for w in words_p:
        out += fx16.word_bytes(w, 3, little) + bytes(slot - 3)
    for w in words_d:
        out += fx16.word_bytes(w, 2, little)
    return bytes(out)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def transform(kind, program):
    """Returns (words_p, words_d, slot, little, headered, header_consistent, broken_at or None, extra)."""
    wp, wd = list(program.words_p), list(program.words_d)
    slot, little, headered, consistent, broken, extra = 3, False, True, True, None, {}
    if kind == "swap":
        little = True
    elif kind == "padded":
        slot = 4
    elif kind == "raw":
        headered = False
        wp = fx16.assemble((HERE / "fixtures" / (program_name(program) + ".asm")).read_text(), headered=False).words_p
    elif kind == "table":
        extra["unreachable"] = [len(wp) + k for k in range(16)]
        wp += [0x020000 | (k & 7) << 8 | 0x08 for k in range(16)]
        wp[1] = len(wp)
    elif kind == "cut":
        consistent = False
    elif kind == "short_header":
        wp[1] -= 1
        consistent, extra["claimed_n_p"] = False, program.n_p - 1
    elif kind == "unknown":
        for item in program.listing:
            if item["text"].startswith("MAC "):
                broken = item["addr"]
        wp[broken] = 0x7F0000
    return wp, wd, slot, little, headered, consistent, broken, extra


_LOADED = {}


def program_name(program):
    for name, p in _LOADED.items():
        if p is program:
            return name
    raise KeyError("programme not loaded")


def hexbytes(data):
    return " ".join("%02x" % b for b in data)


def frame_rows(frames):
    return [[f["count"], [[k, w] for k, w in f["events"]]] for f in frames]


def document():
    """The document of the first freeze, built again. Nothing is written: the caller compares it and reports."""
    for module in (fx16, oracles, refsim, tracefacts):
        module.self_test()
    # 1. hand-worked decode vectors against the assembler
    for text, words in VECTORS:
        if text is None:
            continue
        parts = text.split(None, 1)
        ops = [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else []
        if fx16.encode(parts[0], ops, {}) != (words, text):
            raise SystemExit("the assembler and a hand-worked vector disagree: " + text)
    fixtures = {}
    entries = [(n, n, None, label, note) for n, _, label, note in BASE] + \
              [(n, base, kind, label, note) for n, base, kind, label, note in VARIANTS]
    for name, base, kind, label, note in entries:
        if base not in _LOADED:
            source = (HERE / "fixtures" / (base + ".asm")).read_text()
            _LOADED[base] = fx16.assemble(source)
        program = _LOADED[base]
        if kind is None:
            wp, wd, slot, little, headered, consistent, broken, extra = list(program.words_p), list(program.words_d), 3, False, True, True, None, {}
        else:
            wp, wd, slot, little, headered, consistent, broken, extra = transform(kind, program)
        data = packed(wp, wd, slot, little)
        if kind == "cut":
            data = data[:-1]
        entry = {"source": base + ".asm", "kind": kind or "base", "label": label, "note": note,
                 "image": {"bytes": len(data), "sha256": sha(data), "hex": hexbytes(data)},
                 "truth": {"entry": 0 if not headered else program.entry, "n_p": len(wp), "n_d": len(wd), "slot": slot,
                           "little": little, "headered": headered, "header_consistent": consistent,
                           "broken_at": broken, "listing": [[i["addr"], None if i["addr"] == broken else i["text"]]
                                                            for i in program.listing],
                           "words": [i["addr"] for i in program.listing]}}
        entry["truth"].update(extra)
        if not headered:
            entry["truth"]["listing"] = [[a - 4, t] for a, t in entry["truth"]["listing"]]
        stimuli = STIMULI[base]
        entry["stimuli"] = stimuli
        expected = {}
        if broken is None and consistent:
            ref = refsim.Ref(program)
            for st in stimuli:
                run = ref.run(st["inputs"], st["params"])
                want = oracles.ORACLES[base](st["inputs"], st["params"])
                if want is None:
                    if run["outputs"] or run["status"] == "ok":
                        raise SystemExit("%s: the reference interpreter produced output where the oracle has none" % name)
                elif [s for s in run["outputs"]] != want:
                    raise SystemExit("%s / %s: the reference interpreter and the oracle disagree\n  interpreter %r\n  oracle      %r"
                                     % (name, st["name"], run["outputs"][:12], want[:12]))
                expected[st["name"]] = {"status": run["status"], "outputs": run["outputs"],
                                        "frames": frame_rows(run["frames"]) if st["name"] in FRAME_TRACE else None,
                                        "facts": tracefacts.facts(run["frames"], program.n_d)}
        else:
            expected = {st["name"]: {"status": "error"} for st in stimuli}
        entry["expected"] = expected
        fixtures[name] = entry
    # what two fixtures share, and where they part: numbers for the analyst to reproduce
    a, b = oracles.one_pole, oracles.one_pole_direct
    comp = {}
    for amp in (1, 3, 7, 20, 50, 100, 800, 3000, 8000, 32000):
        xs = [amp] + [0] * 63
        comp[str(amp)] = sum(1 for u, v in zip(a(xs, []), b(xs, [])) if u != v)
    ci, ei = oracles.feedback_comb([AMP] + [0] * 63, []), oracles.feed_forward_echo([AMP] + [0] * 63, [])
    tail = {"one_pole_forms_differing_outputs_by_amplitude": comp,
            "feedback_and_feed_forward_first_difference": next(i for i, (u, v) in enumerate(zip(ci, ei)) if u != v)}
    return {"frozen": {"isa_md_sha256": sha((HERE / "isa.md").read_bytes()),
                       "sources": {f.name: sha(f.read_bytes()) for f in sorted((HERE / "fixtures").glob("*.asm"))},
                       "generator": {f: sha((HERE / f).read_bytes()) for f in ("fx16.py", "refsim.py", "oracles.py", "tracefacts.py", "freeze.py")}},
            "decode_vectors": [[t, ["0x%06X" % w for w in words]] for t, words in VECTORS],
            "cross": tail, "fixtures": fixtures}


# the first freeze as committed, before amendment D1: the generator compares with this file and never writes it
FIRST = HERE / "frozen.v1.json.txt"
USAGE = "freeze.py: builds the first freeze again and compares it with frozen.v1.json.txt. Writes nothing, in any mode.\n" \
        "  --self-test   the comparison's notices and refusals, on planted differences"


def raw(doc):
    """The document as the freeze wrote it. Indented: no line of the file may be long (the repository's security
    check looks for lines of 5,000 characters)."""
    return (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode()


def over_first_freeze(doc, committed):
    """The document over what the first freeze named: its fixture sources and the digests it recorded for the
    generator's files. A source added since belongs to a later freeze; a generator file changed since is history."""
    then = committed["frozen"]
    return {**doc, "frozen": {"isa_md_sha256": doc["frozen"]["isa_md_sha256"],
                              "sources": {n: d for n, d in doc["frozen"]["sources"].items() if n in then.get("sources", {})},
                              "generator": then.get("generator", {})}}


def compare(doc, committed):
    """(what differs that must not; fixture sources added since the first freeze; generator files whose digest is not
    the one recorded). Over what the first freeze named, its evidence must be the committed file byte for byte."""
    now, then = doc["frozen"], committed["frozen"]
    later = sorted(set(now["sources"]) - set(then.get("sources", {})))
    recorded = sorted(f for f, d in now["generator"].items() if then.get("generator", {}).get(f) != d)
    if raw(over_first_freeze(doc, committed)) == raw(committed):
        return [], later, recorded
    problems = []
    if now.get("isa_md_sha256") != then.get("isa_md_sha256"):
        problems.append("isa.md: not the manual of the first freeze")
    problems += ["fixtures/%s: a source of the first freeze, missing or changed" % n
                 for n in sorted(then.get("sources", {})) if now["sources"].get(n) != then["sources"][n]]
    for key, what in (("decode_vectors", "the decode vectors"), ("cross", "the comparison of the two one-pole forms")):
        if doc.get(key) != committed.get(key):
            problems.append("%s differ" % what)
    for name in sorted(set(doc["fixtures"]) | set(committed.get("fixtures", {}))):
        mine, theirs = doc["fixtures"].get(name), committed.get("fixtures", {}).get(name)
        if mine == theirs:
            continue
        if mine is None or theirs is None:
            problems.append("fixture %s: %s" % (name, "not built now" if mine is None else "not in the first freeze"))
            continue
        where = ["%s differs" % k for k in sorted((set(mine) | set(theirs)) - {"expected"}) if mine.get(k) != theirs.get(k)]
        for stimulus, y in theirs.get("expected", {}).items():
            x = mine.get("expected", {}).get(stimulus, {})
            if x != y:
                where.append("expected/%s: %s" % (stimulus, ", ".join(k for k in sorted(set(x) | set(y)) if x.get(k) != y.get(k))))
        problems.append("fixture %s: %s" % (name, "; ".join(where)))
    return problems, later, recorded


def check():
    """Build the document again and compare it with the first freeze. Writes nothing."""
    doc = document()
    problems, later, recorded = compare(doc, json.loads(FIRST.read_text()))
    print("first freeze: %d decode vectors, %d fixtures; %s" % (len(doc["decode_vectors"]), len(doc["fixtures"]),
          "its evidence is built again as committed, byte for byte" if not problems else "NOT built as committed"))
    print("fixture sources added since the first freeze: %s" % (", ".join(later) or "none"))
    print("generator digests not those recorded in the first freeze: %s" % (", ".join(recorded) or "none"))
    for p in problems:
        print("DIFFERS:", p)
    return 1 if problems else 0


def self_test():
    """The comparison must notice a changed expectation, vector, manual or source, and must not count as a difference
    what is history: a source added since, a generator's digest. The build must refuse a vector the assembler reads
    otherwise and an oracle the reference interpreter contradicts. No mode writes anything."""
    failures, before = [], sorted(p.name for p in HERE.iterdir())
    doc = document()
    if raw(document()) != raw(doc):
        failures.append("the document is not built the same twice")

    def output(d):
        d["fixtures"]["gain"]["expected"]["impulse"]["outputs"][0] += 1

    def vector(d):
        d["decode_vectors"][0][1][0] = "0x000000"

    def manual(d):
        d["frozen"]["isa_md_sha256"] = "0" * 64

    def source(d):
        d["frozen"]["sources"][next(iter(d["frozen"]["sources"]))] = "0" * 64

    def missing(d):
        del d["fixtures"]["gain"]

    committed = json.loads(FIRST.read_text())
    for label, plant, expected in (("a changed output", output, "fixture gain: expected/impulse: outputs"),
                                   ("a changed vector", vector, "the decode vectors differ"),
                                   ("a changed manual", manual, "isa.md: not the manual of the first freeze"),
                                   ("a changed source", source, ": a source of the first freeze, missing or changed"),
                                   ("a missing fixture", missing, "fixture gain: not built now")):
        planted = json.loads(raw(committed))
        plant(planted)
        problems, _, _ = compare(planted, committed)
        if len(problems) != 1 or expected not in problems[0]:
            failures.append("%s is not reported as it should be: %r" % (label, problems))
    planted = json.loads(raw(committed))
    planted["frozen"]["sources"]["later.asm"] = "1" * 64
    planted["frozen"]["generator"]["fx16.py"] = "2" * 64
    problems, later, recorded = compare(planted, committed)
    if problems or later != ["later.asm"] or recorded != ["fx16.py"]:
        failures.append("a source added since or a generator's digest counts as a difference: %r %r %r" % (problems, later, recorded))
    # the first refusal: a hand-worked vector the assembler reads otherwise
    vector, VECTORS[0] = VECTORS[0], (VECTORS[0][0], [0x028005])
    try:
        document()
    except SystemExit as e:
        if "the assembler and a hand-worked vector disagree" not in str(e):
            failures.append("a wrong vector stops the build for another reason: %s" % e)
    else:
        failures.append("a wrong vector does not stop the build")
    finally:
        VECTORS[0] = vector
    # the second: an oracle the reference interpreter contradicts
    oracle = oracles.ORACLES["gain"]
    oracles.ORACLES["gain"] = lambda inputs, params: [v + 1 for v in oracle(inputs, params)]
    try:
        document()
    except SystemExit as e:
        if "the reference interpreter and the oracle disagree" not in str(e):
            failures.append("a contradicting oracle stops the build for another reason: %s" % e)
    else:
        failures.append("a contradicting oracle does not stop the build")
    finally:
        oracles.ORACLES["gain"] = oracle
    for argv in (["--write"], ["-w"], ["nonsense"]):
        with contextlib.redirect_stderr(io.StringIO()):
            if main(argv) != 2:
                failures.append("%r is not a usage error" % argv)
    if sorted(p.name for p in HERE.iterdir()) != before:
        failures.append("something was written into the directory of the freeze")
    for f in failures:
        print("FAIL:", f)
    print("freeze: self-test " + ("passed" if not failures else "%d FAILED" % len(failures)))
    return 1 if failures else 0


def main(argv):
    if not argv:
        return check()
    if argv == ["--self-test"]:
        return self_test()
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
