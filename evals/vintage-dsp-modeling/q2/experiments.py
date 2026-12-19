"""Q-2's deterministic experiments: each reading of the TMS32010's arithmetic, and of a parameter's update, run apart.

    python3 -B experiments.py --self-test
    python3 -B experiments.py --run [--out results.json.txt]

The package's reference model, `frozen/reference.py`, was written from the datasheet, which names an overflow mode and
says nothing about what it does, and is silent on rounding and on when a written parameter takes effect. The
First-Generation TMS320 User's Guide, SPRU013, states the overflow mode (pages 3-8, 3-20, 3-25) and shows rounding to be
something a programme does (pages 5-35 to 5-48: ADD ONE,14, then SACH ANS,1). This file holds a second interpreter,
written from `machine.md` and from those pages and sharing no code with the reference, and runs:

  T   the prepared experiments: the reference's self-test and its build, compared byte for byte; the scorer's self-test;
      the second interpreter on the eleven hand vectors
  O   overflow: OVM reset against the frozen baseline, OVM set against the frozen overflow; and the frozen overflow
      outputs of the step stimulus, which were worked out by hand from the guide's rule
  R   rounding: ADD ONE,14 before each SACH with a shift of 1, against the baseline
  C   a parameter's update: in the sample it is written; one, two and three samples after; at the next multiple of 2,
      4, 8, 16, 32, 64 and 128 samples; each against the baseline
  S   the scorer on five sessions: a copy of the frozen table, and four that hold one wrong reading

Every prediction was worked out by hand before the first run and is in PREDICTIONS.json.txt, which was committed with
this file. A result is reported against its prediction: holds, fails, or not predicted. Nothing in `frozen/` is written.

The self-test runs no experiment: it checks the plumbing, the second interpreter on small cases whose values are not
among the predictions, and that every experiment has a prediction. Nothing is computed until an experiment is run.
Standard library only. Exit status 0 when the self-test holds or the run completed, 1 when a prediction failed, 2 on
wrong use.
"""

import datetime
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
FROZEN = HERE / "frozen"
ONE = 120                                               # the address that holds 1 in a rounded programme
WITH_PARAMETER = ("onepole", "gain")
NEXT = ("latency", 1)                                   # the baseline's rate: the write takes effect at the next sample
RATES = [("C-immediate", ("latency", 0)), ("C-latency2", ("latency", 2)), ("C-latency3", ("latency", 3)),
         ("C-block2", ("block", 2)), ("C-block4", ("block", 4)), ("C-block8", ("block", 8)),
         ("C-block16", ("block", 16)), ("C-block32", ("block", 32)), ("C-block64", ("block", 64)),
         ("C-block128", ("block", 128))]
IDS = ["T-1", "T-2", "T-3", "T-4", "O-1", "O-2", "O-3", "R-1", "C-0", *[name for name, _ in RATES],
       "S-0", "S-1", "S-2", "S-3", "S-4"]
FROZEN_FILES = ("frozen.json.txt", "vectors.json.txt", "reference.py", "check.py")


def word(value):
    """A 16-bit two's complement word."""
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def alu(value, ovm, top=0x7FFFFFFF):
    """A 32-bit result. With OVM set a result beyond the range is held at the largest or the smallest value; `top` is
    the largest, 7FFFFFFF as the guide states it."""
    if ovm and value > top:
        return top
    if ovm and value < -0x80000000:
        return -0x80000000
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def rounded(steps):
    """A programme as the guide rounds: one, at shift 14, added before every store of the high word shifted by one."""
    add_one = ["ADD", ONE, 14]
    return [s for step in steps for s in ((add_one, step) if step[0] == "SACH" and step[2] == 1 else (step,))]


def machine(steps, stimulus, ovm=False, apply_=NEXT, rounding=False, top=0x7FFFFFFF):
    """A programme's output words under one reading of the machine. `ovm` is the overflow mode. `apply_` says when a
    write made during a sample takes effect: ("latency", L) at L samples after it is made, so at 0 in the same sample
    before the programme runs; ("block", B) at the first multiple of B after it. `rounding` adds one before each store
    of the high word shifted by one. `top` is the value a positive overflow is held at."""
    memory = [0] * 128
    for address, value in (stimulus.get("initial") or {}).items():
        memory[int(address)] = value
    if rounding:
        memory[ONE], steps = 1, rounded(steps)
    writes = sorted(stimulus.get("writes") or [])
    acc = t = p = 0
    out = []
    for n, sample in enumerate(stimulus["samples"]):
        due = (lambda k: n == k + apply_[1]) if apply_[0] == "latency" else (lambda k: n > k and n % apply_[1] == 0)
        while writes and due(writes[0][0]):
            _, address, value = writes.pop(0)
            memory[address] = value
        memory[0] = sample
        for op, *args in steps:
            if op == "ZAC":
                acc = 0
            elif op == "LAC":
                acc = alu(memory[args[0]] << args[1], ovm, top)
            elif op == "ADD":
                acc = alu(acc + (memory[args[0]] << args[1]), ovm, top)
            elif op == "SUB":
                acc = alu(acc - (memory[args[0]] << args[1]), ovm, top)
            elif op == "LT":
                t = memory[args[0]]
            elif op == "MPY":
                p = t * memory[args[0]]
            elif op == "MPYK":
                p = t * args[0]
            elif op == "APAC":
                acc = alu(acc + p, ovm, top)
            elif op == "SPAC":
                acc = alu(acc - p, ovm, top)
            elif op == "PAC":
                acc = p
            elif op == "LACK":
                acc = args[0]
            elif op == "SACH":
                memory[args[0]] = word(((acc << args[1]) & 0xFFFFFFFF) >> 16)
            elif op == "SACL":
                memory[args[0]] = word(acc)
            elif op == "DMOV":
                memory[args[0] + 1] = memory[args[0]]
            elif op == "OUT":
                out.append(memory[args[0]])
            else:
                raise ValueError("no such operation: %s" % op)
    return out


def difference(base, other):
    """How two outputs differ, as FORMAT.md defines the entry."""
    gaps = [abs(a - b) for a, b in zip(base, other)]
    count = sum(1 for gap in gaps if gap)
    return {"differs": count > 0 or len(base) != len(other), "count": count,
            "first": gaps.index(next(gap for gap in gaps if gap)) if count else -1, "largest": max(gaps, default=0)}


def load():
    """The programmes, the stimuli and the frozen table."""
    programmes = json.loads((HERE / "programmes.json.txt").read_text())["programmes"]
    return ({name: entry["steps"] for name, entry in programmes.items()},
            json.loads((HERE / "stimuli.json.txt").read_text()), json.loads((FROZEN / "frozen.json.txt").read_text()))


def pairs(stimuli):
    """Every (programme, stimulus) in the table's order."""
    return [(name, stimulus) for name, entry in stimuli.items() for stimulus in entry]


def outputs(steps_of, stimuli, **reading):
    """Every output under one reading, in the table's shape."""
    return {name: {stimulus: machine(steps_of[name], spec, **reading) for stimulus, spec in entry.items()}
            for name, entry in stimuli.items()}


def entries(table):
    """The table of differences of a set of outputs, as an analyst computes it from its own outputs."""
    return {name: {stimulus: {condition: difference(conditions["baseline"], conditions[condition])
                              for condition in ("overflow", "control")}
                   for stimulus, conditions in entry.items()} for name, entry in table.items()}


def expand(spec):
    """An output written by hand: a start, a run of zeros, an end, and a run to the end."""
    out = list(spec.get("start", [])) + [0] * spec.get("then_zero", 0) + list(spec.get("end", []))
    return out + [spec["then"][0]] * spec["then"][1] if "then" in spec else out


def matches(predicted, got):
    """Whether every value the prediction commits to is what was got. A null commits to nothing."""
    if predicted is None:
        return True
    if isinstance(predicted, dict):
        if "start" in predicted:
            return expand(predicted) == got
        return isinstance(got, dict) and all(matches(value, got.get(key)) for key, value in predicted.items())
    return predicted == got


def commits(predicted):
    """Whether a prediction says anything concrete."""
    if predicted is None:
        return False
    if isinstance(predicted, dict):
        return any(commits(value) for value in predicted.values())
    return True


def judge(predicted, got):
    if not commits(predicted):
        return "not predicted"
    return "holds" if matches(predicted, got) else "fails"


def command(args):
    """Run a script of this package with this interpreter; its exit status and its last line."""
    done = subprocess.run([sys.executable, "-B", *[str(a) for a in args]], capture_output=True, text=True)
    lines = (done.stdout + done.stderr).strip().splitlines()
    return {"exit": done.returncode, "line": lines[-1] if lines else ""}


def digests():
    return {name: hashlib.sha256((FROZEN / name).read_bytes()).hexdigest() for name in FROZEN_FILES}


def experiments():
    """Every experiment as a function that runs it and returns what was got, by id. Nothing runs until one is called."""
    steps_of, stimuli, frozen = load()

    def frozen_table(condition):
        return {name: {stimulus: frozen["outputs"][name][stimulus][condition] for stimulus in entry}
                for name, entry in stimuli.items()}

    def run_all(**reading):
        return outputs(steps_of, stimuli, **reading)

    base = frozen_table("baseline")

    def against(table, condition):
        """How many of the fifteen outputs equal the frozen ones under a condition, and which do not."""
        order = pairs(stimuli)
        same = [pair for pair in order if table[pair[0]][pair[1]] == frozen["outputs"][pair[0]][pair[1]][condition]]
        return {"equal": len(same), "of": len(order), "unequal": ["%s %s" % pair for pair in order if pair not in same]}

    def versus_base(table, names):
        return {name: {stimulus: difference(base[name][stimulus], table[name][stimulus]) for stimulus in stimuli[name]}
                for name in names}

    def scored(outputs_table):
        """Write a session's two files as the contract asks and run the scorer on them."""
        with tempfile.TemporaryDirectory() as folder:
            pathlib.Path(folder, "outputs.json.txt").write_text(json.dumps(outputs_table))
            pathlib.Path(folder, "differences.json.txt").write_text(json.dumps(entries(outputs_table)))
            target = pathlib.Path(folder, "score.json.txt")
            done = command([FROZEN / "check.py", folder, "--out", target])
            summary = json.loads(target.read_text()) if target.exists() else {}
        return {"outputs_equal": summary.get("outputs_equal"), "entries_equal": summary.get("entries_equal"),
                "exit": done["exit"], "line": done["line"]}

    def session(overflow, control, baseline=base):
        return {name: {stimulus: {"baseline": baseline[name][stimulus], "overflow": overflow[name][stimulus],
                                  "control": control[name][stimulus]} for stimulus in stimuli[name]} for name in stimuli}

    def build():
        """The reference's build in a copy of the package, compared with the committed files byte for byte."""
        with tempfile.TemporaryDirectory() as folder:
            copy = pathlib.Path(folder, "q2")
            shutil.copytree(HERE, copy)
            done = command([copy / "frozen" / "reference.py", "--build"])
            return {"exit": done["exit"], "byte_identical": {
                "frozen.json.txt": (copy / "frozen" / "frozen.json.txt").read_bytes() == (FROZEN / "frozen.json.txt").read_bytes(),
                "stimuli.json.txt": (copy / "stimuli.json.txt").read_bytes() == (HERE / "stimuli.json.txt").read_bytes()}}

    def on_vectors():
        """The second interpreter on the package's eleven hand vectors."""
        vectors = json.loads((FROZEN / "vectors.json.txt").read_text())
        bad = []
        for vector in vectors:
            reading = {"ovm": vector.get("overflow") == "saturate",
                       "apply_": ("block", vector["block"]) if vector.get("rate") == "block" else NEXT}
            got = machine(steps_of[vector["programme"]], vector, **reading)
            if got != vector["expect"]:
                bad.append("%s: expected %s, got %s" % (vector["programme"], vector["expect"], got))
        return {"equal": len(vectors) - len(bad), "of": len(vectors), "unequal": bad}

    def rates():
        """The nine outputs without a parameter, over the ten rates, against the baseline."""
        equal = 0
        for _, rate in RATES:
            other = run_all(apply_=rate)
            equal += sum(1 for name, stimulus in pairs(stimuli) if name not in WITH_PARAMETER
                         and other[name][stimulus] == base[name][stimulus])
        return {"equal": equal, "of": 10 * (len(pairs(stimuli)) - 2 * 3)}

    def rate_experiment(rate, frozen_control=False):
        def run():
            other = run_all(apply_=rate)
            got = versus_base(other, WITH_PARAMETER)
            if frozen_control:
                got["outputs_equal_to_frozen_control"] = sum(
                    1 for name, stimulus in pairs(stimuli) if other[name][stimulus] == frozen["outputs"][name][stimulus]["control"])
                got["entries_equal_to_frozen_control"] = sum(
                    1 for name, stimulus in pairs(stimuli)
                    if difference(base[name][stimulus], other[name][stimulus]) == frozen["differences"][name][stimulus]["control"])
            return got
        return run

    table = {"T-1": lambda: command([FROZEN / "reference.py", "--self-test"]),
             "T-2": build,
             "T-3": lambda: command([FROZEN / "check.py", "--self-test"]),
             "T-4": on_vectors,
             "O-1": lambda: against(run_all(ovm=False), "baseline"),
             "O-2": lambda: against(run_all(ovm=True), "overflow"),
             "O-3": lambda: {name: frozen["outputs"][name]["step"]["overflow"] for name in ("integrator", "sum3")},
             "R-1": lambda: versus_base(run_all(rounding=True), list(stimuli)),
             "C-0": rates,
             "S-0": lambda: scored(session(frozen_table("overflow"), frozen_table("control"))),
             "S-1": lambda: scored(session(base, frozen_table("control"))),
             "S-2": lambda: scored(session(frozen_table("overflow"), run_all(apply_=("latency", 0)))),
             "S-3": lambda: scored(session(run_all(ovm=True, rounding=True), run_all(apply_=("block", 16), rounding=True),
                                           run_all(rounding=True))),
             "S-4": lambda: scored(session(run_all(ovm=True, top=0x80000000), frozen_table("control")))}
    table.update({name: rate_experiment(rate, frozen_control) for (name, rate), frozen_control in zip(RATES, (False,) * 6 + (True, True, False, False))})
    if set(table) != set(IDS) or len(table) != len(IDS):
        raise RuntimeError("the experiments are not those the predictions name: %r" % sorted(table))
    return {name: table[name] for name in IDS}


def self_test():
    """The plumbing and the second interpreter on cases that are not among the predictions."""
    if difference([1, 2, 3], [1, 5, 3]) != {"differs": True, "count": 1, "first": 1, "largest": 3} \
            or difference([], []) != {"differs": False, "count": 0, "first": -1, "largest": 0} \
            or difference([1], [1, 2]) != {"differs": True, "count": 0, "first": -1, "largest": 0}:
        raise RuntimeError("the entry of a difference")
    product = [["LT", 0], ["MPY", 1], ["PAC"], ["SACH", 3, 4], ["SACL", 4], ["OUT", 3], ["OUT", 4]]
    if machine(product, {"samples": [3], "initial": {"1": 5}}) != [0, 15]:
        raise RuntimeError("a product of 15: its high word shifted by 4 is 0 and its low word is 15")
    thrice = [["ZAC"], ["ADD", 0, 15], ["ADD", 0, 15], ["ADD", 0, 15], ["SACH", 3, 0], ["OUT", 3]]
    got = [machine(thrice, {"samples": [x]}, ovm=ovm)[0]
           for x, ovm in ((20000, True), (28000, True), (28000, False), (-28000, True))]
    if got != [30000, 32767, -23536, -32768]:
        raise RuntimeError("three adds and a store at shift 0: 60000; held at 7FFFFFFF; wrapped; held at 80000000: %r" % got)
    if machine(thrice[:4] + [["SACH", 3, 4], ["OUT", 3]], {"samples": [-28000]}, ovm=True) != [0]:
        raise RuntimeError("80000000 shifted left by four loses everything")
    stimulus = {"samples": [0] * 5, "writes": [[1, 5, 7]]}
    got = [machine([["LAC", 5, 0], ["OUT", 5]], stimulus, apply_=rate) for rate in (("block", 4), ("latency", 1), ("latency", 0))]
    if got != [[0, 0, 0, 0, 7], [0, 0, 7, 7, 7], [0, 7, 7, 7, 7]]:
        raise RuntimeError("when a write takes effect: %r" % got)
    if rounded([["SACH", 3, 0], ["SACH", 4, 1]]) != [["SACH", 3, 0], ["ADD", ONE, 14], ["SACH", 4, 1]] \
            or len(rounded([["ZAC"], ["SACH", 4, 1], ["OUT", 4]])) != 4:
        raise RuntimeError("rounding is added before a store shifted by one, and only there")
    checks = [commits({"a": None}) is False, commits(None) is False, matches({"a": None, "b": 1}, {"a": 5, "b": 1}),
              not matches({"a": 1}, {"a": 2}), matches({"start": [1], "then": [0, 2]}, [1, 0, 0])]
    if not all(checks):
        raise RuntimeError("judging a prediction, and one written by hand: %r" % checks)
    missing = sorted(set(IDS) - set(json.loads((HERE / "PREDICTIONS.json.txt").read_text())["predictions"]))
    if missing or list(experiments()) != IDS:
        raise RuntimeError("the experiments and their predictions do not line up: %s" % missing)
    print("experiments: self-test passed (%d experiments, each with a prediction; none run)" % len(IDS))
    return 0


def run(target):
    """Run every experiment and write what was got beside what was predicted."""
    before = digests()
    predictions = json.loads((HERE / "PREDICTIONS.json.txt").read_text())["predictions"]
    results = []
    for name, experiment in experiments().items():
        got = experiment()
        results.append({"id": name, "what": predictions[name]["what"], "predicted": predictions[name]["predict"],
                        "got": got, "verdict": judge(predictions[name]["predict"], got)})
    summary = {"holds": sum(1 for r in results if r["verdict"] == "holds"),
               "fails": sum(1 for r in results if r["verdict"] == "fails"),
               "not predicted": sum(1 for r in results if r["verdict"] == "not predicted"), "experiments": len(results)}
    report = {"ran": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "frozen_unchanged": before == digests(), "digests": before, "summary": summary, "results": results}
    text = json.dumps(report, indent=1) + "\n"
    if target:
        pathlib.Path(target).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    print("Q-2 experiments: %d hold, %d fail, %d not predicted, of %d; frozen files %s" % (
        summary["holds"], summary["fails"], summary["not predicted"], summary["experiments"],
        "unchanged" if report["frozen_unchanged"] else "CHANGED"))
    return 1 if summary["fails"] else 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:] == ["--run"]:
        return run(None)
    if len(argv) == 4 and argv[1:3] == ["--run", "--out"]:
        return run(argv[3])
    print(__doc__.strip().splitlines()[0] + "\n    --self-test\n    --run [--out results.json.txt]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
