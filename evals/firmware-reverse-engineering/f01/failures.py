"""The values of experiment-results.tsv that are outside limits frozen beforehand: why each one missed.

Written after the third run of the case study, from the programmes and the criteria as committed. Nothing here
changes a limit, a verdict or the table. Every cause is a rule in integers or exact arithmetic that does not run
the machine, and every rule gives the measured value. That is what makes them explanations after the fact, not
predictions: a prediction is frozen before its value exists. failure-analysis.md sets out each derivation.

  failures.py             print the rows: frozen limits, measured value, what the cause gives, the cause
  failures.py --check     the same, and exit 1 unless every rule gives the committed value, no other value is
                          outside its limits, and exactly one value has no limit
  failures.py --self-test wrong causes, a missing row and a second unlimited value must be refused

Python 3.9 or later. Standard library only.
"""
import math
import pathlib
import sys

import machine

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "experiment-results.tsv"
L = 7
TOWARD_ZERO, DOCUMENTED, FLOOR = machine.half_toward_zero, machine.half_as_documented, machine.half_floor
s16 = machine.s16


def train(impulse, samples, halve, keep):
    """The echoes of one ring of L cells under an impulse: y[k] = 2 half(x) + half(w), and w is what the ring
    keeps of y. Between echoes the output is zero, so the echoes carry every sum and count here."""
    out, w = [], 0
    for k in range(-(-samples // L)):
        y = (2 * halve(impulse if k == 0 else 0) + halve(w)) & 0xFFFF
        w = keep(y, halve)
        out.append(s16(y))
    return out


def itself(y, halve):
    """The comb keeps its output."""
    return y


def exact(y, halve):
    """What the frozen oracle assumed: the negated comb keeps the complement of its output."""
    return ~y & 0xFFFF


def rebuilt(y, halve):
    """What the instruction set allows: an output comes back into the register through two halves, so the ring
    keeps the complement of the output as two halves rebuild it."""
    return ~(2 * halve(y)) & 0xFFFF


def half_subtracting(samples, halve):
    """y = x - half(y[n-L]) with the same halving: the comb the negated one was meant to be."""
    y, out = 0, []
    for k in range(-(-samples // L)):
        y = s16((8192 if k == 0 else 0) + s16(halve((-y) & 0xFFFF)))
        out.append(y)
    return out


def fixed_point(x):
    """A constant x into a comb that halves toward zero, from silence until the output no longer moves."""
    y = 0
    for _ in range(200):
        y = s16(2 * TOWARD_ZERO(x) + TOWARD_ZERO(y))
    return y


def nonzero(values):
    return sum(1 for v in values if v)


REBUILT = train(8192, 100, TOWARD_ZERO, rebuilt)
FROZEN_ORACLE = train(8192, 100, TOWARD_ZERO, exact)
NEGATIVE_DOCUMENTED = train(-8192, 100, DOCUMENTED, itself)
NEGATIVE_FLOOR = train(-8192, 100, FLOOR, itself)
AT_2000, AT_2001 = fixed_point(2000), fixed_point(2001)

CLEAR, COMPLEMENT, INPUT_PATH, ECHOES = "a clear instruction and a cell for it", "the complement is rebuilt", \
    "the input passes through the same halving", "one echo too many in the sum"

# experiment, key, cause, what the cause gives. The five costs are the corrected programmes' own counts: the
# frozen count is each of them plus one, which the check below tests.
ROWS = [
    ("comb", "state_cells", CLEAR, 7),
    ("comb_three_quarters", "slots", CLEAR, 10),
    ("comb_three_quarters", "state_cells", CLEAR, 14),
    ("negated_comb", "slots", CLEAR, 10),
    ("negated_comb", "state_cells", CLEAR, 7),
    ("negated_comb", "nonzero_echoes", COMPLEMENT, nonzero(REBUILT)),
    ("negated_comb", "echo_3", COMPLEMENT, REBUILT[3]),
    ("negated_comb", "echo_8", COMPLEMENT, REBUILT[8]),
    ("negated_comb", "echo_12", COMPLEMENT, REBUILT[12]),
    ("negated_comb", "echo_13", COMPLEMENT, REBUILT[13]),
    ("negated_comb", "ideal_max_error", COMPLEMENT,
     max(abs(a - b) for a, b in zip(REBUILT, half_subtracting(100, TOWARD_ZERO)))),
    ("negated_comb", "oracle_mismatches", COMPLEMENT, sum(1 for a, b in zip(REBUILT, FROZEN_ORACLE) if a != b)),
    ("negated_rules", "toward_zero_nonzero", COMPLEMENT, nonzero(train(8192, 730, TOWARD_ZERO, rebuilt))),
    ("negated_rules", "documented_nonzero", COMPLEMENT, nonzero(train(8192, 730, DOCUMENTED, rebuilt))),
    ("half_rules", "documented_echo_1", INPUT_PATH, NEGATIVE_DOCUMENTED[1]),
    ("half_rules", "documented_nonzero", INPUT_PATH, nonzero(NEGATIVE_DOCUMENTED)),
    ("half_rules", "documented_sum", INPUT_PATH, sum(NEGATIVE_DOCUMENTED)),
    ("half_rules", "floor_sum", ECHOES, sum(NEGATIVE_FLOOR)),
    ("decay", "passes_60db_three_quarters", "a logarithm", math.log(1000) / math.log(4 / 3)),
    ("density", "single_comb_echo_rate", "a division", machine.RATE / 1116),
    ("reach", "max_delay_ms", "a conversion", (machine.SIZE - 1) / machine.RATE * 1000),
    ("dc_gain", "out_2000", "a truncating loop stops one step short", AT_2000),
    ("dc_gain", "out_2001", "a truncating loop stops one step short", AT_2001),
    ("dc_gain", "ratio_2001", "a truncating loop stops one step short", AT_2001 / 2001),
]
UNLIMITED = ("negated_comb", "rebuild_mismatches")


def read_table(text=None):
    """(experiment, key) -> (value, least, most, verdict) of the committed table."""
    rows = {}
    for line in (RESULTS.read_text() if text is None else text).splitlines()[1:]:
        name, key, value, least, most, verdict = line.split("\t")
        rows[(name, key)] = (value, least, most, verdict)
    return rows


def shown(value):
    """A value as the table prints it."""
    return str(value) if isinstance(value, int) else "%.4f" % value


def problems(rows, table):
    """Why `rows` does not account for every value of `table` that is outside its limits."""
    out, listed = [], set()
    for name, key, cause, value in rows:
        listed.add((name, key))
        if (name, key) not in table:
            out.append("%s %s: not in the table" % (name, key))
            continue
        measured, least, most, verdict = table[(name, key)]
        if verdict != "FAIL":
            out.append("%s %s: is not outside its limits" % (name, key))
        if shown(value) != measured:
            out.append("%s %s: the cause gives %s, the table has %s" % (name, key, shown(value), measured))
        if cause == CLEAR and not (least == most == str(value + 1)):
            out.append("%s %s: the frozen count is not %d plus one: [%s, %s]" % (name, key, value, least, most))
    for name, key in sorted(table):
        if table[(name, key)][3] == "FAIL" and (name, key) not in listed:
            out.append("%s %s: outside its limits and not accounted for" % (name, key))
    unlimited = sorted(k for k, line in table.items() if line[3] == "measured")
    if unlimited != [UNLIMITED] or table[UNLIMITED][0] != "0":
        out.append("values with no limit: %r" % unlimited)
    return out


def self_test():
    """The check must refuse what it is for."""
    table = read_table()
    if problems(ROWS, table):
        raise RuntimeError("\n".join(problems(ROWS, table)))
    # the frozen assumption, the exact complement, put back as a cause
    frozen = [(n, k, c, v) for n, k, c, v in ROWS]
    for i, (n, k, c, v) in enumerate(frozen):
        if (n, k) in {("negated_comb", "echo_3"), ("negated_comb", "echo_8")}:
            frozen[i] = (n, k, c, FROZEN_ORACLE[int(k[5:])])
    refused = problems(frozen, table)
    if not any("echo_3: the cause gives -1024" in r for r in refused):
        raise RuntimeError("the exact complement is not refused: %r" % refused)
    # a row left out
    refused = problems([r for r in ROWS if r[1] != "max_delay_ms"], table)
    if refused != ["reach max_delay_ms: outside its limits and not accounted for"]:
        raise RuntimeError("a missing row is not refused: %r" % refused)
    # a frozen count that is not the measured one plus one
    changed = dict(table)
    changed[("comb", "state_cells")] = ("7", "7", "7", "FAIL")
    refused = problems(ROWS, changed)
    if refused != ["comb state_cells: the frozen count is not 7 plus one: [7, 7]"]:
        raise RuntimeError("a cost that matches is not refused: %r" % refused)
    # a second value with no limit
    changed = dict(table)
    changed[("reach", "delays_in_one_hop")] = ("16383", "", "", "measured")
    refused = problems(ROWS, changed)
    if not refused or not all("with no limit" in r for r in refused):
        raise RuntimeError("a second unlimited value is not refused: %r" % refused)
    print("failures: self-test passed")


def main():
    if "--self-test" in sys.argv:
        return self_test()
    table = read_table()
    for name, key, cause, value in ROWS:
        measured, least, most, verdict = table[(name, key)]
        print("%s %s: frozen [%s, %s], measured %s; %s gives %s" % (name, key, least, most, measured, cause, shown(value)))
    bad = problems(ROWS, table)
    ok = sum(1 for name, key, _, _ in ROWS if not any(r.startswith("%s %s:" % (name, key)) for r in bad))
    print("%d values are outside their limits; %d of the %d listed are accounted for; %d of %d values have no limit" % (
        sum(1 for line in table.values() if line[3] == "FAIL"), ok, len(ROWS),
        sum(1 for line in table.values() if line[3] == "measured"), len(table)))
    for line in bad:
        print("REFUSED:", line)
    return 1 if "--check" in sys.argv and bad else 0


if __name__ == "__main__":
    sys.exit(main())
