"""Judge the analyst against frozen.json.txt and frozen-b.json.txt.

  qualify.py              every fixture and vector; prints one line per fixture and one per comparison that failed
  qualify.py --mutate     the same, then each deliberate defect of the analyst in turn: is it noticed, and where?
  qualify.py --self-test  the grader's own rules on made-up reports

The analyst (analyze.py) is given the bytes of each image and its stimuli and nothing else; this file alone reads
the frozen files. A comparison that fails is printed and counted: nothing is adjusted to make it pass.

Three sets of comparisons, in the order they were frozen:
  A  frozen.json.txt: container, listing, outputs, traces and trace facts of the first freeze (criteria PC-1 to PC-3)
  B  frozen-b.json.txt: the status trace and the accumulator before every output, the arithmetic vectors, and the
     separation of measured semantics from inferred intent (criteria B-1 to B-4, qualification.md)
Standard library only.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from collections import Counter

sys.dont_write_bytecode = True          # no __pycache__ behind: the repository's validator scans the whole tree
import analyze                          # noqa: E402
import predict                          # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent            # the repository: f00/ lies three levels below it
JUMPS = {"JMP", "JSR", "BEQ", "BNE", "BLT", "BGE", "BVS", "BVC", "BCS", "BCC"}
BRANCHES = JUMPS - {"JMP", "JSR"}
MUTATIONS = ("opcode_swap", "assume_big_endian", "linear_sweep", "no_saturation", "linear_addressing",
             "round_like_truncate", "short_stimulus", "assume_header",
             "no_status_events", "label_as_semantics", "unchecked_semantics")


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
    """Every comparison of the first freeze for one fixture: a list of failures (empty when all agree).
    A vector (an entry without a label) is not classified: its label is not judged."""
    fails, truth, expected = [], entry["truth"], entry["expected"]
    layout = report.get("container", {})

    def plain(value):
        return json.loads(json.dumps(value, default=list))     # tuples and lists are one thing in a file

    def same(what, got, want):
        got, want = plain(got), plain(want)
        if got != want:
            fails.append("%s: got %r, frozen %r" % (what, got if len(repr(got)) < 160 else repr(got)[:157] + "...", want if len(repr(want)) < 160 else repr(want)[:157] + "..."))

    if next(v for v in expected.values() if isinstance(v, dict))["status"] == "error":     # an image on which nothing may run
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
    if entry.get("label") is not None:
        same("label", report.get("classification", {}).get("label"), entry["label"])
    for st in entry["stimuli"]:
        want, got = expected[st["name"]], report.get("runs", {}).get(st["name"])
        if got is None:
            fails.append("%s: the analyst did not run it" % st["name"])
            continue
        same(st["name"] + " status", got["status"], want["status"])
        same(st["name"] + " outputs", got["outputs"], want["outputs"])
        if want.get("frames") is not None:
            same(st["name"] + " trace", got.get("frames"), want["frames"])
        same(st["name"] + " facts", report.get("facts", {}).get(st["name"]), want["facts"])
    return fails


def judge_status(name, report, status):
    """Criterion B-1 for one image: the status facts, the per-frame status events where they are frozen, and the
    accumulator and status before every output, on every stimulus."""
    fails = []

    def same(what, got, want):
        got, want = json.loads(json.dumps(got, default=list)), json.loads(json.dumps(want, default=list))
        if got != want:
            fails.append("%s: got %r, frozen %r" % (what, got if len(repr(got)) < 160 else repr(got)[:157] + "...", want if len(repr(want)) < 160 else repr(want)[:157] + "..."))

    for st_name, want in sorted(status.items()):
        same(st_name + " status facts", report.get("status", {}).get(st_name), want["facts"])
        run = report.get("runs", {}).get(st_name, {})
        same(st_name + " accumulator and status before each output", run.get("at_output"), want["at_output"])
        if want["trace"] is not None:
            same(st_name + " status events", run.get("status_events"), want["trace"])
    return fails


# What a semantics item may claim, and the instruction it must name (criterion B-3).
EVENT_KINDS = {"sr_write": lambda t: t.startswith("MOVE ") and t.endswith(", SR"),
               "sr_read": lambda t: len(t.split(" ", 1)) > 1 and t.split(" ", 1)[1].split(", ")[0] == "SR",
               "limit": lambda t: t.split(" ")[0] in ("MAC", "MPY", "MACP", "CLR", "RND") or
                                   t.split(" ")[0] in ("ADD", "SUB", "MOVE") and t.endswith(", A"),
               "wrap": lambda t: t.split(" ")[0] in ("MAC", "MPY", "MACP", "CLR", "RND") or
                                  t.split(" ")[0] in ("ADD", "SUB", "MOVE") and t.endswith(", A"),
               "sat": lambda t: t == "SAT",
               "v_set": lambda t: t.split(" ")[0] in ("ASL", "NEG") or t.split(" ")[0] in ("ADD", "SUB") and not t.endswith(", A")}
KINDS = dict(EVENT_KINDS, branch=lambda t: t.split(" ")[0] in BRANCHES,
             output=lambda t: t.split(" ")[0] in ("MOVE", "STR", "STA") and t.endswith(" DAC"))
DESCRIBED = ("writes", "value", "operands", "condition", "flags")       # where an item says what a value is


def event_sites(status):
    """{('sr_write', pc): count} and so on, over every stimulus the analyst ran: its own trace, nothing frozen."""
    sites = Counter()
    for facts in status.values():
        for what, key in (("sr_write", "sr_writes"), ("sr_read", "sr_reads"), ("limit", "limits"),
                          ("wrap", "wraps"), ("sat", "sat"), ("v_set", "v_set")):
            for row in facts.get(key, []):
                sites[(what, row[0])] += row[-1]
    return sites


def judge_structure(name, report):
    """Criterion B-3 for one image that ran: measured semantics apart from inferred intent."""
    fails, semantics, seen = [], report.get("semantics"), report.get("classification", {})
    listing = dict(report.get("disassembly", {}).get("listing", []))
    runs = report.get("runs", {})
    if not any(r["status"] == "ok" for r in runs.values()):
        return fails                                     # nothing ran to completion: there is nothing to describe
    sites = event_sites(report.get("status", {}))
    if not isinstance(semantics, dict) or semantics.get("class") != "measured" or not isinstance(semantics.get("items"), list):
        return ["semantics: no section marked measured"]
    ids, claimed = set(), Counter()
    for item in semantics["items"]:
        what, pc, text = item.get("what"), item.get("pc"), item.get("instruction")
        if what not in KINDS or not isinstance(pc, int) or pc not in listing:
            fails.append("semantics: an item that names no instruction of the kind it says: %r" % (item.get("id"),))
            continue
        if listing[pc] != text or not KINDS[what](listing[pc]):
            fails.append("semantics: %s is not at 0x%04X, where the instruction is %s" % (what, pc, listing[pc]))
        if item.get("id") in ids:
            fails.append("semantics: two items named %r" % item.get("id"))
        ids.add(item.get("id"))
        if any(key in item for key in DESCRIBED):
            checked = item.get("checked")
            if not isinstance(checked, list) or len(checked) != 2 or not isinstance(checked[0], int) or checked[0] != checked[1] or checked[0] < 1:
                fails.append("semantics: %s says what a value is without having held on every frame it was checked: %r" % (item.get("id"), checked))
        if what in EVENT_KINDS:
            claimed[(what, pc)] += item.get("count") if isinstance(item.get("count"), int) else -1
    for site, count in sorted(sites.items()):
        if claimed[site] != count:
            fails.append("semantics: %s at 0x%04X happens %d time%s in the analyst's trace and is described %r" % (
                site[0], site[1], count, "" if count == 1 else "s", claimed[site] if claimed[site] >= 0 else "not at all"))
    for site, count in sorted(claimed.items()):
        if site not in sites:
            fails.append("semantics: a %s item at 0x%04X where the analyst's trace shows none" % site)
    label = seen.get("label", "")
    if label and re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(label), json.dumps(semantics)):
        fails.append("semantics: the inferred label %r is written as semantics" % label)
    expected_class = "unresolved" if label.startswith("unresolved(") else "measured" if label == "no_audio_path" else "inferred"
    if seen.get("class") != expected_class:
        fails.append("classification: marked %r, where the label %r makes it %s" % (seen.get("class"), label, expected_class))
    if any(sites.values()):
        basis = seen.get("basis")
        if not isinstance(basis, list) or not set(basis) & ids:
            fails.append("classification: the trace shows status events and the inference names no semantics item as its basis")
    return fails


# One difference traced to the frozen side, not to the analyst: the verdict against the ORIGINAL frozen file. D1 was
# amended with the owner's approval (below); against the original it is still what it was.
RECORDED = {"gain_raw": ("listing", "D1: both control transfers are listed with the header-based target 0x0007; the image holds 0x0003")}


# ---- the frozen evidence: the first freeze ------------------------------------------------------------------------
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


def committed_digest(relative, commit):
    """sha256 of a file under f00/ as it was committed, or None when git, the commit or the file is not there."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-p", "%s:%s" % (commit, (HERE / relative).relative_to(ROOT).as_posix())],
                             capture_output=True)
    except OSError:
        return None
    return hashlib.sha256(out.stdout).hexdigest() if out.returncode == 0 else None


def as_named(relative, digest, commit):
    """Is a file under f00/ the one of that digest: as it is now, or as it was committed in the freeze commit?
    A generator changed on disk since its freeze is still the file the frozen file names, at that commit."""
    if hashlib.sha256((HERE / relative).read_bytes()).hexdigest() == digest:
        return True
    return committed_digest(relative, commit) == digest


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
        if not as_named(name, digest, FREEZE_COMMIT):
            return "generator %s is neither the file the frozen file was made with nor the one committed in %s" % (name, FREEZE_COMMIT)
    for name, digest in sorted(doc["frozen"]["sources"].items()):
        if not as_named("fixtures/" + name, digest, FREEZE_COMMIT):
            return "fixture source %s is neither the file the frozen file was made from nor the one committed in %s" % (name, FREEZE_COMMIT)
    return None


# ---- the frozen evidence: the second freeze -----------------------------------------------------------------------
# frozen-b.json.txt was committed in 42b7478 with the criteria that judge it (qualification.md, "Second freeze"),
# before the analyst was changed to record anything it holds. Its own digest is pinned here: there is no earlier
# file it could be re-derived from. That it is what its generators produce is a separate check, freeze_b.py's.
FROZEN_B = HERE / "frozen-b.json.txt"
FROZEN_B_SHA256 = "907bc76113fb7a0527f70bb05497d7f196498d5f3a8a114e7a87948fc47a6121"
FREEZE_B_COMMIT = "42b7478"


def intact_b(raw):
    """None when frozen-b.json.txt is the committed file, made by the generators and sources it names."""
    if hashlib.sha256(raw).hexdigest() != FROZEN_B_SHA256:
        return "frozen-b.json.txt is not the committed file: sha256 %s" % hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw)
    if hashlib.sha256((HERE / "isa.md").read_bytes()).hexdigest() != doc["frozen_b"]["isa_md_sha256"]:
        return "isa.md is not the manual the second freeze was made from"
    for name, digest in sorted(doc["frozen_b"]["generators"].items()):
        if not as_named(name, digest, FREEZE_B_COMMIT):
            return "generator %s is neither the file frozen-b.json.txt was made with nor the one committed in %s" % (name, FREEZE_B_COMMIT)
    for name, digest in sorted(doc["frozen_b"]["sources"].items()):
        if not as_named("fixtures/" + name, digest, FREEZE_B_COMMIT):
            return "fixture source %s is neither the file frozen-b.json.txt was made from nor the one committed in %s" % (name, FREEZE_B_COMMIT)
    return None


def load(original=False):
    """The frozen documents to judge against: (first freeze, second freeze or None). The original first-freeze file
    only when its verdict is asked for; the second freeze is not judged against that."""
    first, amended = FROZEN_ORIGINAL.read_bytes(), FROZEN.read_bytes()
    problem = intact(first, amended)
    if problem:
        raise SystemExit("frozen evidence: " + problem)      # nothing is judged against evidence that moved
    second = FROZEN_B.read_bytes()
    if not original:
        problem = intact_b(second)
        if problem:
            raise SystemExit("frozen evidence: " + problem)
    return json.loads(first if original else amended), (None if original else json.loads(second))


def status_of(entry):
    """The frozen status of an image: by stimulus, as frozen-b.json.txt keeps it for the vectors."""
    return {st: {"facts": e["facts_status"], "at_output": e["at_output"], "trace": e.get("trace")}
            for st, e in entry["expected"].items() if isinstance(e, dict)}      # a vector also keeps its hand-worked table


def stimuli_of(entry):
    """What the analyst runs: the frozen stimuli, then its own standard ones."""
    return list(entry["stimuli"]) + [st for st in analyze.STANDARD if st["name"] not in {s["name"] for s in entry["stimuli"]}]


def prediction_of(name, entry, report):
    """The prediction result, or a model that is none because the prediction code itself failed: that is reported
    as a failure of the prediction side, never hidden by stopping the run."""
    try:
        return predict.check(report, stimuli_of(entry), report.get("runs", {}), report.get("facts", {}), until_write=name in UNTIL)
    except Exception as exc:
        return {"model": None, "tried": ["the prediction code failed: %s: %s" % (type(exc).__name__, exc)], "stimuli": {}, "failed": True}


def one(name, entry, report, status):
    """Every comparison for one image that ran: the first freeze's, then the status trace, then the structure.
    All three are always run, so that a difference in one does not hide a difference in another."""
    fails = judge(name, entry, report)
    if status is not None:
        fails += judge_status(name, report, status)
    fails += judge_structure(name, report)
    return fails


def run_all(mutations=(), with_prediction=True, original=False):
    frozen, second = load(original)
    results, predictions = {}, {}
    try:
        # Only the analyst is guarded: a defect that breaks it is noticed. The judge's own fault is not caught
        # here, so that it can never be counted against the analyst.
        def analyse_safely(entry):
            analyze.MUTATION = set(mutations)
            try:
                return analyze.analyse(materialise(entry), entry["stimuli"], keep_frames=True)
            except Exception as exc:
                return exc

        for name, entry in sorted(frozen["fixtures"].items()):
            report = analyse_safely(entry)
            if isinstance(report, Exception):
                results[name], predictions[name] = ["analyst failed: %s: %s" % (type(report).__name__, report)], None
                continue
            results[name] = judge(name, entry, report) if original else one(name, entry, report, second["status"].get(name))
            if with_prediction:                       # the mutation campaign is about the judge's comparisons only
                predictions[name] = prediction_of(name, entry, report)
        if not original:
            for name, entry in sorted(list(second["fixtures"].items()) + list(second["vectors"].items())):
                report = analyse_safely(entry)
                if isinstance(report, Exception):
                    results[name] = ["analyst failed: %s: %s" % (type(report).__name__, report)]
                    continue
                results[name] = one(name, entry, report, second["status"][name] if name in second["fixtures"] else status_of(entry))
                if with_prediction and name in second["fixtures"]:
                    predictions[name] = prediction_of(name, entry, report)
    finally:
        analyze.MUTATION = set()
    return frozen, second, results, predictions


# The prediction criteria, as fixed in qualification.md before predict.py existed. Not adjusted after a failure.
EXACT = {"gain", "gain_swap", "gain_table", "gain_raw", "idops", "onepole", "onepole_df", "onepole_padded", "comb",
         "comb_trunc", "ctrlrate", "smooth"}
UNTIL = {"circular", "echoff", "firsat"}          # exact up to the first write of the status register
NO_MODEL = {"control_only", "comb_cut", "comb_short_header", "onepole_unknown"}
# The second freeze's criteria (B-4), fixed before the prediction code for them existed.
EXACT_B = {"accwrap", "accsat", "flags16", "vclip", "sawrite"}
STRICT = {"firsat"}          # in addition to UNTIL: exact everywhere, with saturation taken from the description


def judge_prediction(name, found):
    """(failures, one line to print)."""
    if found is None:
        return ([] if name in NO_MODEL else ["prediction: no model where the criteria require one"]), "prediction: no model"
    if found.get("model") is None:
        if found.get("failed"):
            return ["prediction: the prediction code failed on this description: %s" % found["tried"][0].split(": ", 1)[-1]], \
                   "prediction: FAILED on this description (%s)" % found["tried"][0].split(": ", 1)[-1][:90]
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
    if name in EXACT or name in UNTIL or name in EXACT_B:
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
    if name in STRICT:
        strict = found.get("strict")
        if not strict or not strict.get("samples"):
            fails.append("prediction: B-4: no model with saturation as the description gives it reproduces the identification stimulus")
            line += "; B-4: no model from the description of the status-register writes"
        elif strict["max_error"]:
            fails.append("prediction: B-4: with saturation as described the model still differs by up to %d" % strict["max_error"])
            line += "; B-4: DIFFERS by up to %d over %d samples" % (strict["max_error"], strict["samples"])
        else:
            line += "; B-4: exact on %d samples with saturation as the description gives it" % strict["samples"]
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
    _, _, base, _ = run_all()
    print("mutations: each defect switched on alone; noticed when a comparison fails that passes without it")
    undetected = []
    for mutation in MUTATIONS:
        _, _, results, _ = run_all((mutation,), with_prediction=False)
        hit = {n: [f for f in fails if f not in base[n]] for n, fails in results.items()}
        hit = {n: f for n, f in hit.items() if f}
        print("  %-20s noticed by %2d of %d images (%s); first: %s" % (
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
    # the second freeze: its digest, and every generator and source it names
    second = FROZEN_B.read_bytes()
    if intact_b(second) is not None:
        raise RuntimeError("frozen-b.json.txt must be intact: %s" % intact_b(second))
    if intact_b(second + b"\n") is None or intact_b(second[:-1]) is None:
        raise RuntimeError("a changed second frozen file must be refused")
    # a generator changed since its freeze is still the file the frozen file names, at the freeze commit. That
    # fallback reads the commit from the repository; it was written to read it from evals/, and was never exercised
    # until a generator changed.
    recorded = json.loads(original)["frozen"]["generator"]["freeze.py"]
    if committed_digest("freeze.py", FREEZE_COMMIT) != recorded:
        raise RuntimeError("the freeze commit must hold the generator the frozen file names")
    if committed_digest("no-such-file.py", FREEZE_COMMIT) is not None or committed_digest("freeze.py", "0000000") is not None:
        raise RuntimeError("a missing file or commit must give no digest")
    if not as_named("freeze.py", recorded, FREEZE_COMMIT):
        raise RuntimeError("freeze.py must be the file of the freeze, on disk or at the freeze commit")
    # B-1 on a made-up image: one frame with one write of SR, read back; a faithful report passes
    empty = {"sr_writes": [], "sr_reads": [], "flag_sources": [], "limits": [], "wraps": [], "sat": [], "v_set": [],
             "sr_write_frames": [], "sr_write_count": 0, "sr_write_gaps": [], "status_at_output": []}
    status = {"impulse": {"facts": dict(empty, sr_writes=[[4, 1, 1]], sr_write_frames=[0], sr_write_count=1, status_at_output=[[17, 1]]),
                          "at_output": [[0, 17]], "trace": [[["W SR", 4, 1]]]}}
    listing = [[4, "MOVE #1, SR"], [5, "MOVE ADC, R4"], [6, "ASL R4"], [7, "BVS 0x000A"], [8, "MOVE R4, DAC"], [9, "JMP 0x0004"],
               [10, "MOVE R4, DAC"], [11, "JMP 0x0004"]]
    report = {"disassembly": {"listing": listing},
              "runs": {"impulse": {"status": "ok", "at_output": [[0, 17]], "status_events": [[["W SR", 4, 1]]]}},
              "status": {"impulse": copy.deepcopy(status["impulse"]["facts"])},
              "semantics": {"class": "measured", "items": [
                  {"id": "sr_write:4", "what": "sr_write", "pc": 4, "instruction": "MOVE #1, SR", "count": 1, "text": "",
                   "writes": {"SA": {"const": 1}}, "checked": [1, 1]},
                  {"id": "branch:7", "what": "branch", "pc": 7, "instruction": "BVS 0x000A", "text": "", "condition": {"on_entry": "V"}, "checked": [1, 1]},
                  {"id": "output:8", "what": "output", "pc": 8, "instruction": "MOVE R4, DAC", "text": "", "value": {"unknown": True}, "checked": [1, 1]}]},
              "classification": {"label": "made_up_label", "class": "inferred", "basis": ["sr_write:4"]}}
    if judge_status("made-up", report, status) or judge_structure("made-up", report):
        raise RuntimeError("a faithful status report must pass: %r %r" % (judge_status("made-up", report, status), judge_structure("made-up", report)))
    for change, what in ((lambda r: r["status"]["impulse"]["sr_writes"].__setitem__(0, [4, 0, 1]), "a wrong value written to SR"),
                         (lambda r: r["status"]["impulse"]["status_at_output"].__setitem__(0, [16, 1]), "a wrong status before the output"),
                         (lambda r: r["runs"]["impulse"]["at_output"].__setitem__(0, [1, 17]), "a wrong accumulator before the output"),
                         (lambda r: r["runs"]["impulse"]["status_events"].__setitem__(0, []), "a status event not reported"),
                         (lambda r: r["status"].clear(), "no status facts"),
                         (lambda r: r["semantics"]["items"].pop(0), "a write of SR with no semantics item"),
                         (lambda r: r["semantics"]["items"][0].__setitem__("count", 2), "a count that is not the trace's"),
                         (lambda r: r["semantics"]["items"][0].__setitem__("checked", [0, 1]), "a statement that did not hold on every frame"),
                         (lambda r: r["semantics"]["items"][0].pop("checked"), "a statement with no count of the frames it was checked on"),
                         (lambda r: r["semantics"]["items"][0].__setitem__("instruction", "MOVE #2, SR"), "an instruction that is not there"),
                         (lambda r: r["semantics"]["items"][0].__setitem__("pc", 5), "a write of SR placed on a MOVE to a register"),
                         (lambda r: r["semantics"].__setitem__("class", "inferred"), "semantics not marked measured"),
                         (lambda r: r["semantics"]["items"][2].__setitem__("text", "the programme is a made_up_label"), "the label written as semantics"),
                         (lambda r: r["classification"].__setitem__("class", "measured"), "an inference not marked inferred"),
                         (lambda r: r["classification"].__setitem__("basis", ["nothing:0"]), "a basis that names no item"),
                         (lambda r: r["semantics"]["items"].append({"id": "x", "what": "limit", "pc": 5, "instruction": "MOVE ADC, R4", "count": 1}), "an item with no event behind it")):
        bad = copy.deepcopy(report)
        change(bad)
        if not judge_status("made-up", bad, status) and not judge_structure("made-up", bad):
            raise RuntimeError("not noticed: " + what)
    # nothing that runs: no structure is asked for
    if judge_structure("silent", {"runs": {"impulse": {"status": "error", "outputs": []}}}):
        raise RuntimeError("an image on which nothing ran has no semantics to judge")
    print("qualify: self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        _, second, results, predictions = run_all()
        vectors = set(second["vectors"])
        for name, fails in sorted(results.items()):
            print("%-28s %s" % (name, "agrees with the frozen files" if not fails else "DIFFERS"))
            for f in fails[:6]:
                print("    " + f)
            if name not in vectors:
                extra, line = judge_prediction(name, predictions.get(name))
                print("    " + line)
                for f in extra:
                    print("    " + f)
        fixture_names = sorted(n for n in results if n not in vectors)
        clean = {n: not f for n, f in results.items()}
        missed = sum(bool(judge_prediction(n, predictions.get(n))[0]) for n in predictions)
        bad = sum(not clean[n] for n in results) + missed
        print("%d of %d fixtures agree on every comparison (first freeze, status trace, structure)" % (
            sum(clean[n] for n in fixture_names), len(fixture_names)))
        print("vectors: %d of %d agree on every comparison" % (sum(clean[n] for n in vectors), len(vectors)))
        print("prediction: %d fixture%s outside%s its criterion" % (missed, "s are" if missed != 1 else " is", "" if missed else "") if missed
              else "prediction: every fixture meets its criterion")
        # the verdict that stands for the original: the amendment corrects a listing, not a result
        _, _, before, _ = run_all(original=True, with_prediction=False)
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
