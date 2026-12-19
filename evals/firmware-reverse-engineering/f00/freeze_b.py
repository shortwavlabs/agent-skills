"""Freeze the F00-B expectations: arithmetic vectors, five fixtures, and the status trace of everything.

  freeze_b.py              re-derive frozen-b.json.txt in memory and compare it with the committed file; write nothing
  freeze_b.py --write      the same, and write the file if it does not exist (never over one that does)
  freeze_b.py --self-test  the freeze's own refusals and its comparison, on made-up data

This is the second freeze of F00. The first (freeze.py) froze outputs and traces before any analysis code existed.
What it did not freeze is the subject of the second: what the status register and the accumulator's range do. The
analyst already runs, so the order that keeps this honest is the same as the first time: everything here is fixed
and committed before the analyst is changed to record any of it, and the analyst is then judged against this file and
against nothing else.

The comparison does not count as a difference what is history. The document records the digest of each generator as
it was at the freeze; a generator changed since then is named in the output, and the evidence is compared without
those digests. The judge reads such a generator as it was at the freeze commit (qualify.py, intact_b). What must be
equal is everything else: every expectation, every hand value, the manual and the fixture sources.

Before anything is written, three things must agree, and a disagreement stops the freeze:
  - the hand-worked arithmetic vectors (arithvectors.py) and the reference interpreter;
  - the five new fixtures: the reference interpreter and their mathematical oracles (oracles_b.py);
  - the hand-worked status facts (HAND, below) and the reference interpreter's status trace.
And the traced interpreter must give, on every fixture and stimulus of the first freeze, what was frozen there.
Standard library only.
"""
import hashlib
import json
import pathlib
import sys

import arithvectors
import fx16
import freeze
import oracles
import oracles_b
import refsim
import statusfacts
import statusref
import tracefacts

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "frozen-b.json.txt"
FIRST = HERE / "frozen.json.txt"
FIRST_SHA256 = "ab05692c49ad06db50f2c0f0c73b96c74aae2384c9eecfd1609954f08dea2bcc"     # the amended file of the first freeze

SMALL = [1, -1, 2, -2, 7, -7, 100, -100, 1000, -1000, 4095, -4096, 8000, -8000, 123, -456]
EDGES = [0, 1, -1, 2, -2, 3, -3, 99, 100, 101, -100, -101, 8191, 8192, 8193, 16383, 16384, 16385, -16383, -16384,
         -16385, -16386, 24575, 24576, 24577, 30000, 32766, 32767, -32768, -32767, -30000, -24577]
VARIED = [freeze.stimulus("small", SMALL * 4), freeze.stimulus("edges", EDGES * 2)]

# name, label (what the programme was designed to do), note, stimuli, the stimuli whose traces are kept whole
NEW = [
    ("accwrap", "constant_output",
     "300 products of -1 by -1 in every frame through one data-ROM word: the accumulator passes 2^39 and wraps while "
     "SA is 0; the input is never read and the output is the same word every frame", freeze.basic(), ()),
    ("accsat", "constant_output",
     "the same 300 products with saturation selected at the start: the accumulator is limited at every product from "
     "the first; the output is the same word every frame", freeze.basic(), ()),
    ("flags16", "flags_of_input",
     "five status bits of 16-bit operations on the input, each moved to its own bit of the output through SR, which "
     "is written with 0 at the start of every frame: no state", freeze.basic() + VARIED, ("small",)),
    ("vclip", "overflow_latched",
     "a branch on V: x + x while that fits in 16 bits, and x from the first frame in which it does not on, because V "
     "stays set and nothing writes SR", freeze.basic() + VARIED, ("edges",)),
    ("sawrite", "stepped_polarity",
     "a control task writes the status register every sixteenth frame with bit 4 of parameter 0, and no other bit: "
     "while that flag is set the output is -x, otherwise x",
     [freeze.stimulus("control", [freeze.AMP] * 160, [(8, 0, 16), (96, 0, 0)]), freeze.stimulus("impulse", [freeze.AMP] + [0] * 63)],
     ("impulse", "control")),
]

# The status facts worked out by hand from the listings and isa.md section 5: one stimulus of each new fixture and
# the saturation stimulus of firsat. derive() stops if the interpreter's differ. In each [pc, n], n counts events.
NOTHING = {"sr_writes": [], "sr_reads": [], "flag_sources": [], "limits": [], "wraps": [], "sat": [], "v_set": [],
           "sr_write_frames": [], "sr_write_count": 0, "sr_write_gaps": [], "status_at_output": []}
HAND = {
    # 300 products: the 256th takes A past 2^39 and it wraps, once a frame; the last SUB leaves Z, the wrap left V
    ("accwrap", "impulse"): dict(NOTHING, wraps=[[13, 64]], status_at_output=[[20, 64]]),
    # SR is written with 1 once, before the first frame; each of 300 x 64 products is limited; SA, Z and V: 21
    ("accsat", "impulse"): dict(NOTHING, sr_writes=[[6, 1, 1]], limits=[[14, 19200]], sr_write_frames=[0], sr_write_count=1,
                                status_at_output=[[21, 64]]),
    # SR is written with 0 in every frame, and each flag is read right after the operation that set it. A setter is
    # the last instruction after which a flag changed value, and every MOVE of a 0 or a sample, every ASL (which
    # sets C from the bit it shifts out) moves one: so there are three kinds of frame. Frame 0 (x = 8000); frame 1
    # (x = 0), whose setters still begin where frame 0 left them; and the frames after it.
    ("flags16", "impulse"): {
        "sr_writes": [[8, 0, 64]], "sr_reads": [[13, 64], [26, 64], [36, 64]],
        "flag_sources": [[13, [[-1, -1, 11, -1, -1], [-1, 29, 9, 26, -1], [-1, 38, 9, 36, -1]]],
                         [26, [[-1, 25, 25, 25, -1], [-1, 29, 22, 26, -1], [-1, 38, 22, 36, -1]]],
                         [36, [[-1, 29, 25, 26, -1], [-1, 34, 34, 34, -1]]]],
        "limits": [], "wraps": [], "sat": [], "v_set": [],
        "sr_write_frames": list(range(12)), "sr_write_count": 64, "sr_write_gaps": [1],
        "status_at_output": [[0, 1], [4, 63]]},
    # four cycles of the sine: x + x up to 23170, whose double (46334) does not fit, so V is set at 0x000A in frame 2
    # and in no frame after it; from then on the output is x. Before each output: V from frame 2, and the Z, N, C
    # of that frame's sum.
    ("vclip", "sine"): dict(NOTHING, v_set=[[10, 1]],
                            status_at_output=[[0, 1], [4, 1], [16, 7], [18, 16], [20, 7], [22, 8], [24, 16], [26, 8]]),
    # the mailbox is read at frame 16 (16: bit 4 set) and at 96 (0); the writes are 16, then 0. While V is set the
    # NEG leaves N set too, so 24 before each of those outputs.
    ("sawrite", "control"): dict(NOTHING, sr_writes=[[20, 0, 1], [20, 16, 1]], sr_write_frames=[16, 96], sr_write_count=2,
                                 sr_write_gaps=[80], status_at_output=[[0, 80], [24, 80]]),
    # saturation selected at frame 24 and cleared at 40: the second, third and fourth products are limited in the
    # sixteen frames between. Each write keeps the flags as read and sets or clears SA: 1, then 20. At the first
    # read (0x2C, frame 24) nothing has changed SA, C or V yet, Z last changed at MOVE PFLAG, R5 and N at 0x0006,
    # where a positive base follows a negative coefficient pointer. At the second (0x31, frame 40): SA from the
    # write at 0x2E, Z from MOVE PARAM, R5, V from the first limit at 0x39.
    ("firsat", "step_param"): dict(NOTHING, sr_writes=[[46, 1, 1], [51, 20, 1]], sr_reads=[[44, 1], [49, 1]],
                                   flag_sources=[[44, [[-1, -1, 36, 6, -1]]], [49, [[46, -1, 40, 6, 57]]]],
                                   limits=[[57, 16], [58, 16], [59, 16]], sr_write_frames=[24, 40], sr_write_count=2,
                                   sr_write_gaps=[16], status_at_output=[[0, 24], [16, 24], [17, 16]]),
}

# Hand values that were wrong before anything was frozen. Each was refused by a self-test or by the interpreter and
# is re-derived in the file that holds it. Named so that neither file suggests the hand work was right the first time.
CORRECTIONS = [
    "arithvectors: the output of wrap_at_2^39 was -316, from a quotient taken as -6947131.75; it is 0",
    "arithvectors: x = 4095 was multiplied as 4096, in both eight-x vectors",
    "arithvectors: sat_then_str and sat_then_sta had no CLR, and two frames of each were worked as if A began at 0; "
    "the programmes now clear A in every frame",
    "arithvectors: add_flags, sub_flags, asl_flags and branch_on_v: eight flag words wrong (a carry dropped, SA "
    "counted where no instruction sets it, V taken as cleared)",
    "oracles_b: flags_of_input at x = 100 was 20; the N of 0 - 100 makes it 28",
    "oracles_b: the guard was written stateless and latched one frame late; V stays set, so it is latched, in the "
    "frame whose sum does not fit",
    "fixtures/flags16.asm: the carries were not shifted down, the packing order was the reverse of the design, and V "
    "was never cleared: rewritten to its design",
    "fixtures/vclip.asm: the comment said no state; the one state is V, which nothing clears",
    "statusref.py: a write of SR that raised V was also recorded as a V event; it is the write's event alone",
    "freeze_b HAND: sawrite's status before the output was 16; NEG leaves N set, so 24. flags16's flag sources "
    "left out ASL setting C and the frame's first instructions moving Z. vclip was taken as latching at 32768; "
    "23170 is the first sample whose double does not fit. firsat's flag sources were not worked out at all; they "
    "are now, and they agree",
]

GENERATORS = ("fx16.py", "refsim.py", "statusref.py", "statusfacts.py", "tracefacts.py", "oracles.py", "oracles_b.py",
              "arithvectors.py", "freeze.py", "freeze_b.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plain(value):
    return json.loads(json.dumps(value, default=list))      # tuples and lists are one thing in a file


def refuse(what, made, want):
    """SystemExit when two things that must agree do not. Nothing calls this to make a disagreement go away."""
    made, want = plain(made), plain(want)
    if made != want:
        raise SystemExit("%s\n  made %s\n  want %s" % (what, json.dumps(made, sort_keys=True)[:600], json.dumps(want, sort_keys=True)[:600]))


def status_run(program, stimulus, keep):
    """One stimulus on the traced interpreter. Traces are kept whole only for the stimulus names in `keep`."""
    run = statusref.Traced(program).run(stimulus["inputs"], stimulus["params"])
    whole = stimulus["name"] in keep
    return {"status": run["status"], "outputs": run["outputs"],
            "frames": freeze.frame_rows(run["frames"]) if whole else None,
            "facts": tracefacts.facts(run["frames"], program.n_d),
            "trace": [f.get("status", []) for f in run["frames"]] if whole else None,
            "facts_status": statusfacts.facts(run["frames"], run["at_output"]), "at_output": run["at_output"]}


def image_of(program):
    data = freeze.packed(list(program.words_p), list(program.words_d), 3, False)
    return {"bytes": len(data), "sha256": sha(data), "hex": freeze.hexbytes(data)}


def truth_of(program, headered=True):
    listing = [[i["addr"], i["text"]] for i in program.listing]
    if not headered:
        listing = [[a - 4, t] for a, t in listing]
    return {"entry": 0 if not headered else program.entry, "n_p": program.n_p, "n_d": program.n_d, "slot": 3, "little": False,
            "headered": headered, "header_consistent": True, "broken_at": None, "listing": listing,
            "words": [i["addr"] for i in program.listing]}


def derive():
    """The whole document, in memory. SystemExit at the first disagreement."""
    for module in (fx16, refsim, oracles, tracefacts, statusfacts, statusref, oracles_b, arithvectors):
        module.self_test()
    first_bytes = FIRST.read_bytes()
    if sha(first_bytes) != FIRST_SHA256:
        raise SystemExit("frozen.json.txt is not the amended file of the first freeze: sha256 %s" % sha(first_bytes))
    first = json.loads(first_bytes)
    if sha((HERE / "isa.md").read_bytes()) != first["frozen"]["isa_md_sha256"]:
        raise SystemExit("isa.md is not the manual the first freeze was made from")
    doc = {"frozen_b": {"isa_md_sha256": first["frozen"]["isa_md_sha256"], "first_freeze_sha256": FIRST_SHA256,
                        "sources": {}, "generators": {f: sha((HERE / f).read_bytes()) for f in GENERATORS},
                        "corrections": CORRECTIONS},
           "vectors": {}, "fixtures": {}, "status": {}, "hand": {}}
    # 1. the arithmetic vectors: the hand-worked values against the interpreter
    for name, text, inputs, expected, why in arithvectors.VECTORS:
        program = fx16.assemble(text)
        stimulus = freeze.stimulus("vector", inputs)
        got = status_run(program, stimulus, ())
        made = [[y, a, s] for y, (a, s) in zip(got["outputs"], got["at_output"])]
        refuse("%s: the interpreter and the hand-worked vector disagree" % name, [got["status"]] + made, ["ok"] + expected)
        doc["vectors"][name] = {"covers": [k for k, names in arithvectors.COVERS.items() if name in names], "why": why,
                                "image": image_of(program), "truth": truth_of(program), "stimuli": [stimulus],
                                "expected": {"vector": {k: got[k] for k in ("status", "outputs", "facts", "facts_status", "at_output")},
                                             "hand": expected}}
    status = {}
    # 2. the fixtures of the first freeze: the traced interpreter against what was frozen there
    for name, entry in sorted(first["fixtures"].items()):
        if next(iter(entry["expected"].values()))["status"] == "error":
            continue                                     # an image on which nothing may run
        base, headered = entry["source"][:-4], entry["truth"]["headered"]
        source = (HERE / "fixtures" / (base + ".asm")).read_text()
        program = freeze._LOADED.setdefault(base, fx16.assemble(source)) if headered else fx16.assemble(source, headered=False)
        status[name] = {}
        for st in entry["stimuli"]:
            got = status_run(program, st, freeze.FRAME_TRACE)
            want = entry["expected"][st["name"]]
            refuse("%s / %s: the traced interpreter does not give what the first freeze froze" % (name, st["name"]),
                   [got["status"], got["outputs"], got["facts"], got["frames"]], [want["status"], want["outputs"], want["facts"], want["frames"]])
            status[name][st["name"]] = {"facts": got["facts_status"], "at_output": got["at_output"], "trace": got["trace"]}
    # 3. the five new fixtures: the interpreter against the oracles, traced and untraced
    for name, label, note, stimuli, keep in NEW:
        source = (HERE / "fixtures" / (name + ".asm")).read_text()
        program = freeze._LOADED[name] = fx16.assemble(source)
        entry = {"source": name + ".asm", "kind": "base", "label": label, "note": note, "image": image_of(program),
                 "truth": truth_of(program), "stimuli": stimuli, "expected": {}}
        for st in stimuli:
            got = status_run(program, st, keep)
            plain_run = refsim.Ref(program).run(st["inputs"], st["params"])
            want = oracles_b.ORACLES[name](st["inputs"], st["params"])
            refuse("%s / %s: the reference interpreter and the oracle disagree" % (name, st["name"]),
                   [got["status"], got["outputs"], plain_run["outputs"]], ["ok", want, want])
            entry["expected"][st["name"]] = got
        doc["fixtures"][name] = entry
        doc["frozen_b"]["sources"][name + ".asm"] = sha(source.encode())
        status[name] = {st["name"]: {"facts": entry["expected"][st["name"]]["facts_status"],
                                     "at_output": entry["expected"][st["name"]]["at_output"],
                                     "trace": entry["expected"][st["name"]]["trace"]} for st in stimuli}
    # 4. the status facts worked out by hand, against the interpreter's
    for (name, stimulus), hand in sorted(HAND.items()):
        refuse("%s / %s: the interpreter's status facts and the hand-worked ones disagree" % (name, stimulus),
               status[name][stimulus]["facts"], hand)
        doc["hand"]["%s / %s" % (name, stimulus)] = hand
    doc["status"] = status
    return doc


def serialise(doc):
    return (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode()      # indented: no long lines in the repository


def differences(made, want, path=()):
    """Where two documents differ, as paths: a missing key, another value, another length."""
    if isinstance(made, dict) and isinstance(want, dict):
        out = []
        for key in sorted(set(made) | set(want)):
            if key not in made or key not in want:
                out.append(path + (key,))
            else:
                out.extend(differences(made[key], want[key], path + (key,)))
        return out
    if isinstance(made, list) and isinstance(want, list) and len(made) == len(want):
        return [where for i, (a, b) in enumerate(zip(made, want)) for where in differences(a, b, path + (i,))]
    return [] if made == want else [path]


def compare(made, want):
    """(paths, recorded): where the derived document differs from the committed one, and the generators whose digests
    are not those the freeze recorded. A generator changed since the freeze is history, not a difference in the
    evidence; the digests are taken out before anything else is compared."""
    made, want = plain(made), plain(want)
    now, was = made["frozen_b"].pop("generators"), want["frozen_b"].pop("generators")
    recorded = sorted(name for name in set(now) | set(was) if now.get(name) != was.get(name))
    return differences(made, want), recorded


def self_test():
    """The freeze's refusals: anything that must agree and does not stops it, and nothing else does."""
    refuse("agrees", [[1, 2], (3, 4)], [[1, 2], [3, 4]])
    for made, want in (([1], [2]), ([[1, 2]], [[2, 1]]), ([{"a": 1}], [{"a": 2}]), ([], [1])):
        try:
            refuse("differs", made, want)
        except SystemExit:
            continue
        raise RuntimeError("a disagreement must stop the freeze: %r against %r" % (made, want))
    # a frame with a status trace: the whole trace is kept for a named stimulus only; the facts never depend on that
    program = fx16.assemble("start:  MOVE ADC, R4\n        ASL R4\n        MOVE SR, R7\n        MOVE R7, DAC\n        JMP start\n")
    stimulus = freeze.stimulus("kept", [16384, 1])
    kept, brief = status_run(program, stimulus, ("kept",)), status_run(program, stimulus, ())
    if kept["trace"] != [[["V", 5], ["R SR", 6, [-1, -1, -1, 5, 5]]], [["R SR", 6, [-1, -1, -1, 6, 5]]]] or kept["frames"] is None:
        raise RuntimeError("a kept stimulus has its whole traces: %r" % kept["trace"])
    if brief["trace"] is not None or brief["frames"] is not None or brief["facts_status"] != kept["facts_status"]:
        raise RuntimeError("an unkept stimulus has facts only")
    # the read finds V (24 for 16384), and the MOVE SR, R7 that reads it then stores 24, whose bit 15 is 0: N is 0
    # again before the output. The status before each output is taken after that write, so 16 both times.
    if kept["facts_status"]["v_set"] != [[5, 1]] or kept["facts_status"]["sr_reads"] != [[6, 2]] or kept["at_output"] != [[0, 16], [0, 16]]:
        raise RuntimeError("the status facts of the made-up programme: %r" % kept["facts_status"])
    if truth_of(fx16.assemble("start:  MOVE #0x0200, R2\n        JMP start\n"))["listing"] != [[4, "MOVE #0x0200, R2"], [6, "JMP 0x0004"]]:
        raise RuntimeError("a listing with the addresses of its instructions")
    # the comparison: a changed expectation, hand value, manual or source is a difference; a generator's digest is not
    made = {"frozen_b": {"isa_md_sha256": "a", "generators": {"x.py": "1", "y.py": "2"}, "sources": {"a.asm": "s"}},
            "vectors": {"v": {"expected": {"outputs": [1, 2]}}}, "hand": {"h / s": {"limits": [[3, 4]]}}, "status": []}
    if compare(made, made) != ([], []):
        raise RuntimeError("a document equals itself")

    def changed(where):
        other = plain(made)
        where(other)
        return compare(made, other)

    if changed(lambda d: d["vectors"]["v"]["expected"]["outputs"].__setitem__(1, 3)) != ([("vectors", "v", "expected", "outputs", 1)], []) \
            or changed(lambda d: d["hand"]["h / s"]["limits"][0].__setitem__(0, 5)) != ([("hand", "h / s", "limits", 0, 0)], []) \
            or changed(lambda d: d["frozen_b"].__setitem__("isa_md_sha256", "b")) != ([("frozen_b", "isa_md_sha256")], []) \
            or changed(lambda d: d["frozen_b"]["sources"].__setitem__("a.asm", "t")) != ([("frozen_b", "sources", "a.asm")], []) \
            or changed(lambda d: d["status"].append(1)) != ([("status",)], []) \
            or changed(lambda d: d["frozen_b"]["generators"].__setitem__("x.py", "9")) != ([], ["x.py"]) \
            or changed(lambda d: d["frozen_b"]["generators"].pop("y.py")) != ([], ["y.py"]):
        raise RuntimeError("the comparison must find a changed expectation, hand value, manual or source, and name a "
                           "generator's digest without counting it")
    print("freeze_b: self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    elif not OUT.exists():
        if "--write" not in sys.argv:
            raise SystemExit("frozen-b.json.txt does not exist: --write creates it")
        raw = serialise(derive())
        OUT.write_bytes(raw)
        print("freeze_b: written, %d bytes" % len(raw))
    else:
        made = derive()
        paths, recorded = compare(made, json.loads(OUT.read_bytes()))
        for path in paths[:12]:
            print("DIFFERS: %s" % "/".join(str(part) for part in path))
        print("second freeze: %d vectors, %d fixtures; its evidence is built again as committed%s" % (
            len(made["vectors"]), len(made["fixtures"]), ", apart from the recorded digests of generators" if not paths else " NOT"))
        print("generator digests not those recorded in the second freeze: %s" % (", ".join(recorded) or "none"))
        if paths:
            raise SystemExit("frozen-b.json.txt is not what the generators produce now: %d paths differ; sha256 of the file %s"
                             % (len(paths), sha(OUT.read_bytes())))
