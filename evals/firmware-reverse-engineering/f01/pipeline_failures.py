"""The thirteen predictions of the image test that the run did not confirm, each derived from its cause.

    python3 -B evals/firmware-reverse-engineering/f01/pipeline_failures.py --check

No machine is run here. Each rule is plain arithmetic on the stimulus, states the cause of the miss, and must give
the value the second run recorded. --check exits 1 unless every missed prediction of the run file has a rule that
reproduces its result and no rule lacks a miss. The criteria file is not changed: an amendment is the owner's.

The causes are two slips of the hand and one finding:

  - six vectors of a page that passes the input omitted the second impulse of the stimulus;
  - the delay's right converter was taken as reading the current input; the move to the delayed cell is the delta
    of slot 0x5F, so both converters read the delayed cell;
  - the comb's delta of -7 was placed one slot late. In the direction that matters, an F01-encoded comb read by the
    driver's machine is not silent: it emits one echo of half, six samples late.
Standard library only.
"""
import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "runs" / "pipeline-second-run.txt"
S2 = [4096, 0, 0, 4096] + [0] * 39        # the stimulus of the image test, first eight samples compared
FIRST = 8


def passthrough(x):
    return x[:FIRST]


def delayed(x, length):
    return [x[n - length] if n >= length else 0 for n in range(FIRST)]


def one_echo(x, length):
    return [x[n - length] // 2 if n >= length else 0 for n in range(FIRST)]


THE_SECOND_IMPULSE = "the page passes the input; the vector written by hand omitted the second impulse of the stimulus"
THE_RIGHT_CONVERTER = "the move to the delayed cell is the delta of slot 0x5F: both converters read the delayed cell"
THE_COMB_READ_AS_D = "the comb's delta of -7 is added after slot 3: the read at slot 4 lands on the input cell of" \
                     " sample n-6 and the store at slot 6 goes to cell n+1, which nothing reads"
THE_COMB_READ_AS_A = "rho moves the delta of -7 to word 1: the store of word 2 goes to an old input cell nothing" \
                     " reads again, and the converters emit the untouched input cell"

# name in the run file: (rule, cause)
RULES = {
    "read_A encoding_A through right": ((passthrough,), THE_SECOND_IMPULSE),
    "read_A encoding_A through left": ((passthrough,), THE_SECOND_IMPULSE),
    "read_A encoding_D through right": ((passthrough,), THE_SECOND_IMPULSE),
    "read_A encoding_D through left": ((passthrough,), THE_SECOND_IMPULSE),
    "read_D encoding_D through right": ((passthrough,), THE_SECOND_IMPULSE),
    "read_D encoding_D through left": ((passthrough,), THE_SECOND_IMPULSE),
    "read_A encoding_A delay7 right": ((delayed, 7), THE_RIGHT_CONVERTER),
    "read_D encoding_D delay7 right": ((delayed, 7), THE_RIGHT_CONVERTER),
    "read_A encoding_D comb7 right": ((passthrough,), THE_COMB_READ_AS_A),
    "read_A encoding_D comb7 left": ((passthrough,), THE_COMB_READ_AS_A),
    "read_D encoding_A comb7 state": ((one_echo, 6), THE_COMB_READ_AS_D),
    "read_D encoding_A comb7 right": ((one_echo, 6), THE_COMB_READ_AS_D),
    "read_D encoding_A comb7 left": ((one_echo, 6), THE_COMB_READ_AS_D),
}


def value(name, rule, s2):
    if name.endswith(" state"):
        if rule[0] is one_echo:
            return ["audible", "memory"]
        raise RuntimeError("no state rule for %s" % name)
    function, *rest = rule
    return function(s2, *rest)


def missed(run_file):
    """The run's missed predictions: name -> result, read from the lines the run marked."""
    out = {}
    for line in run_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("X "):
            name, rest = line[2:].split(" predicted ", 1)
            predicted, actual = rest.split(" result ", 1)
            out[name.strip()] = (ast.literal_eval(predicted.strip()), ast.literal_eval(actual.strip()))
    return out


def problems(run_file=RUN, rules=RULES, s2=S2):
    found = []
    misses = missed(run_file)
    for name, (predicted, actual) in misses.items():
        if name not in rules:
            found.append("%s: missed, with no stated cause" % name)
            continue
        rule, cause = rules[name]
        try:
            derived = value(name, rule, s2)
        except RuntimeError as error:
            found.append(str(error))
            continue
        if derived != actual:
            found.append("%s: the cause gives %r, the run has %r" % (name, derived, actual))
    for name in rules:
        if name not in misses:
            found.append("%s: has a rule and was not missed" % name)
    if len(misses) != 13:
        found.append("%d predictions missed, not 13" % len(misses))
    return found


def self_test():
    """The rules against the run, and three planted faults."""
    if problems():
        raise RuntimeError("the committed run: %s" % problems())
    if one_echo(S2, 6) != [0, 0, 0, 0, 0, 0, 2048, 0] or delayed(S2, 7) != [0, 0, 0, 0, 0, 0, 0, 4096]:
        raise RuntimeError("one echo of half six samples late; the delay of seven")
    wrong = dict(RULES, **{"read_D encoding_A comb7 right": ((passthrough,), THE_COMB_READ_AS_D)})
    if not any("the cause gives" in p for p in problems(rules=wrong)):
        raise RuntimeError("a wrong rule is refused")
    missing = {k: v for k, v in RULES.items() if k != "read_A encoding_A through left"}
    if not any("no stated cause" in p for p in problems(rules=missing)):
        raise RuntimeError("a miss without a cause is refused")
    other = S2[:3] + [0] + S2[4:]
    if not any("the cause gives" in p for p in problems(s2=other)):
        raise RuntimeError("another stimulus is refused")
    print("pipeline failures: self-test passed; 13 misses: 6 of the second impulse, 2 of the right converter, 2 of the comb read as A, 3 of the comb read as D")
    # an echo is audible and depends on an earlier input
    if value("read_D encoding_A comb7 state", RULES["read_D encoding_A comb7 state"][0], S2) != ["audible", "memory"]:
        raise RuntimeError("one echo is audible and depends on an earlier input")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        found = problems()
        for line in found:
            print(line)
        print("pipeline failures: %s" % ("all 13 accounted for by their causes" if not found else "NOT accounted for"))
        sys.exit(1 if found else 0)
    self_test()
