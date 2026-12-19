"""Run the experiments of the MIDIverb case study and compare each value with criteria.toml.

  experiments.py           run every experiment; write experiment-results.tsv
  experiments.py --check   the same, and exit 1 if a verdict differs from the committed table

Each value is printed as "experiment key value least most verdict". The criteria were written by hand and committed
before this file produced a result; a value outside its limits is a miss and stays one. One value has no limit: it
was added after the third run to test an explanation, so it is reported as measured and cannot fail
(failure-analysis.md, the 87th value).
Standard library only.
"""
import math
import pathlib
import sys
import tomllib

import machine
import microcode

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "experiment-results.tsv"
L = 7


def impulse(amplitude, count):
    return [amplitude] + [0] * (count - 1)


def alternating(amplitude, period, count):
    return [amplitude if (n // period) % 2 == 0 else -amplitude for n in range(count)]


def echoes(samples):
    """The output at 0, L, 2L ...: one value per pass through a loop of length L."""
    return samples[::L]


def nonzero(values):
    return sum(1 for v in values if v)


def mismatches(a, b):
    return sum(1 for u, v in zip(a, b) if u != v) + abs(len(a) - len(b))


# ---- integer recurrences: what each programme was designed to compute, written without an instruction -----------
def comb_recurrence(xs, length, halve):
    y, out = [0] * length, []
    for n, x in enumerate(xs):
        a = (2 * halve(x & 0xFFFF) + halve(y[n % length])) & 0xFFFF      # the accumulator wraps at 16 bits
        y[n % length] = a
        out.append(machine.s16(a))
    return out


def ideal_comb(xs, length, halve):
    """y = x + half(y[n-length]) as one integer recurrence, with x not taken through two halves."""
    y, out = [0] * length, []
    for n, x in enumerate(xs):
        a = (x + machine.s16(halve(y[n % length]))) & 0xFFFF
        y[n % length] = a
        out.append(machine.s16(a))
    return out


def three_quarters_recurrence(xs, length, halve):
    y, h, out = [0] * length, [0] * length, []
    for n, x in enumerate(xs):
        a = (2 * halve(x & 0xFFFF) + halve(y[n % length]) + halve(h[n % length])) & 0xFFFF
        y[n % length] = a
        h[n % length] = halve(a)
        out.append(machine.s16(a))
    return out


def negated_recurrence(xs, length, halve):
    """The design: the complement of each output, exactly. The instruction set cannot store that: R gets an
    output back only through two halves, which clear the last bit of an odd value."""
    w, out = [0] * length, []
    for n, x in enumerate(xs):
        a = (2 * halve(x & 0xFFFF) + halve(w[n % length])) & 0xFFFF
        w[n % length] = ~a & 0xFFFF
        out.append(machine.s16(a))
    return out


def rebuild_recurrence(xs, length, halve):
    """What the instruction set allows: the complement of the output as it can be rebuilt, in two halves."""
    w, out = [0] * length, []
    for n, x in enumerate(xs):
        a = (2 * halve(x & 0xFFFF) + halve(w[n % length])) & 0xFFFF
        w[n % length] = ~(2 * halve(a)) & 0xFFFF
        out.append(machine.s16(a))
    return out


def experiments():
    out = {}

    def put(name, **values):
        out[name] = values

    tz, doc, fl = machine.half_toward_zero, machine.half_as_documented, machine.half_floor
    probe = [-32768, -32767, -1, 0, 1, 32767]
    p = microcode.through()
    r = machine.run(p.words(), probe, tz)
    put("through", mismatches=mismatches(r["right"], probe), slots=p.used, state_cells=p.state_cells,
        channels_differ=mismatches(r["left"], r["right"]))

    p = microcode.delay(5)
    r = machine.run(p.words(), impulse(8192, 12), doc)
    put("delay", first_nonzero=next(i for i, v in enumerate(r["right"]) if v), nonzero_samples=nonzero(r["right"]),
        peak=max(r["right"]), slots=p.used, state_cells=p.state_cells)

    p = microcode.comb(L)
    xs = impulse(8192, 100)
    e = echoes(machine.run(p.words(), xs, tz)["right"])
    put("comb", nonzero_echoes=nonzero(e), echo_1=e[1], echo_2=e[2], echo_3=e[3], echo_13=e[13], echo_14=e[14],
        ideal_mismatches=mismatches(e, echoes(ideal_comb(xs, L, tz))),
        documented_rule_mismatches=mismatches(e, echoes(machine.run(p.words(), xs, doc)["right"])),
        slots=p.used, state_cells=p.state_cells, channels_differ=mismatches(machine.run(p.words(), xs, tz)["left"], machine.run(p.words(), xs, tz)["right"]))

    p = microcode.comb_three_quarters(L)
    xs = impulse(8192, 210)
    got = machine.run(p.words(), xs, tz)["right"]
    e = echoes(got)
    put("comb_three_quarters", nonzero_echoes=nonzero(e), echo_1=e[1], echo_2=e[2], echo_3=e[3], echo_7=e[7], echo_27=e[27],
        echo_28=e[28], oracle_mismatches=mismatches(got, three_quarters_recurrence(xs, L, tz)), slots=p.used,
        state_cells=p.state_cells, channels_differ=mismatches(got, machine.run(p.words(), xs, tz)["left"]))

    p = microcode.negated_comb(L)
    xs = impulse(8192, 100)
    got = machine.run(p.words(), xs, tz)["right"]
    e = echoes(got)
    ideal, y = [], 0
    for k in range(len(e)):                       # y = x - half(y[n-L]) with the same halving: the comb this approaches
        y = machine.s16((8192 if k == 0 else 0) + machine.s16(tz((-y) & 0xFFFF)))
        ideal.append(y)
    put("negated_comb", nonzero_echoes=nonzero(e), echo_1=e[1], echo_2=e[2], echo_3=e[3], echo_8=e[8], echo_12=e[12],
        echo_13=e[13], echo_14=e[14], ideal_max_error=max(abs(a - b) for a, b in zip(e, ideal)),
        oracle_mismatches=mismatches(got, negated_recurrence(xs, L, tz)), slots=p.used, state_cells=p.state_cells,
        rebuild_mismatches=mismatches(got, rebuild_recurrence(xs, L, tz)))    # added after the third run: no limit

    p = microcode.comb(L)
    xs = impulse(-8192, 100)
    runs = {name: machine.run(p.words(), xs, rule) for name, rule in (("toward_zero", tz), ("documented", doc), ("floor", fl))}
    e = {name: echoes(r["right"]) for name, r in runs.items()}
    pos = {name: echoes(machine.run(p.words(), impulse(8192, 100), rule)["right"]) for name, rule in (("toward_zero", tz), ("documented", doc), ("floor", fl))}
    put("half_rules", toward_zero_nonzero=nonzero(e["toward_zero"]), toward_zero_echo_1=e["toward_zero"][1],
        toward_zero_sum=sum(runs["toward_zero"]["right"]), toward_zero_echo_14=e["toward_zero"][14],
        documented_nonzero=nonzero(e["documented"]), documented_echo_1=e["documented"][1],
        documented_sum=sum(runs["documented"]["right"]), documented_echo_13=e["documented"][13],
        floor_nonzero=nonzero(e["floor"]), floor_echo_1=e["floor"][1], floor_sum=sum(runs["floor"]["right"]),
        floor_echo_14=e["floor"][14],
        positive_samples_differing=mismatches(pos["toward_zero"], pos["documented"]) + mismatches(pos["toward_zero"], pos["floor"]))

    p = microcode.negated_comb(L)
    xs = impulse(8192, 730)
    runs = {name: machine.run(p.words(), xs, rule)["right"] for name, rule in (("toward_zero", tz), ("documented", doc), ("floor", fl))}
    put("negated_rules", toward_zero_nonzero=nonzero(echoes(runs["toward_zero"])),
        documented_nonzero=nonzero(echoes(runs["documented"])), floor_nonzero=nonzero(echoes(runs["floor"])),
        floor_at_721=runs["floor"][103 * L], floor_at_728=runs["floor"][104 * L])

    p = microcode.comb(L)
    xs = [30000] * 300
    got = machine.run(p.words(), xs, tz)["right"]
    put("overflow", last14_max=max(got[-14:]), last14_min=min(got[-14:]), ideal_gain=1 / (1 - 0.5),
        oracle_mismatches=mismatches(got, comb_recurrence(xs, L, tz)))

    p = microcode.comb(L)
    a = machine.run(p.words(), [2000] * 200, tz)["right"][-1]
    b = machine.run(p.words(), [2001] * 200, tz)["right"][-1]
    put("dc_gain", out_2000=a, out_2001=b, ratio_2001=b / 2001)

    p = microcode.comb(L)
    got = machine.run(p.words(), alternating(2000, L, 200), tz)["right"]
    put("response", last14_max=max(got[-14:]), last14_min=min(got[-14:]), peak_gain_ideal=1 / (1 - 0.5),
        notch_gain_ideal=1 / (1 + 0.5))

    p = microcode.comb_three_quarters(L)
    e = echoes(machine.run(p.words(), impulse(8192, 210), tz)["right"])
    half, three = math.log(1000, 2), math.log(1000) / math.log(4 / 3)
    put("decay", passes_60db_half=half, passes_60db_three_quarters=three, ideal_echo_24=8192 * (3 / 4) ** 24,
        machine_echo_24=e[24], tail_beyond_60db_half=14 - half, tail_beyond_60db_three_quarters=28 - three)

    lengths, second = (1116, 1188, 1277, 1356), int(machine.RATE)
    times = {k * n for n in lengths for k in range(second // n + 1) if k * n <= second}
    put("density", distinct_echoes_first_second=len(times), echo_rate_per_second=sum(machine.RATE / n for n in lengths),
        single_comb_echo_rate=machine.RATE / lengths[0])

    def one_hop(delay):
        d = (-delay) % machine.SIZE
        return d < machine.SIZE // 2 or d - machine.SIZE >= -machine.SIZE // 2

    put("reach", delays_in_one_hop=sum(1 for n in range(1, machine.SIZE) if one_hop(n)),
        max_delay_ms=(machine.SIZE - 1) / machine.RATE * 1000, slots_at_16000=microcode.comb(16000).used,
        instruction_ns=1e9 / (machine.CLOCK / machine.CYCLES_PER_INSTRUCTION), sample_us=1e6 / machine.RATE)
    return out


def table(results, criteria):
    rows = ["experiment\tkey\tvalue\tleast\tmost\tverdict"]
    for name, values in results.items():
        limits = criteria.get(name, {})
        if set(limits) - set(values):
            raise SystemExit("%s: criteria.toml names values the experiment does not produce: %s" % (name, sorted(set(limits) - set(values))))
        for key, value in values.items():
            lim = limits.get(key)
            text = str(value) if isinstance(value, int) else "%.4f" % value
            verdict = "measured" if lim is None else "pass" if lim[0] <= float(value) <= lim[1] else "FAIL"
            rows.append("\t".join([name, key, text, str(lim[0]) if lim else "", str(lim[1]) if lim else "", verdict]))
    return "\n".join(rows) + "\n"


def main():
    criteria = tomllib.loads((HERE / "criteria.toml").read_text())
    results = experiments()
    text = table(results, criteria)
    for line in text.splitlines()[1:]:
        print(line.replace("\t", "  "))
    lines = text.splitlines()[1:]
    missed, unlimited = text.count("\tFAIL"), sum(1 for line in lines if line.endswith("\tmeasured"))
    print("%d values: %d inside limits frozen beforehand, %d outside, %d with no limit" % (
        len(lines), len(lines) - missed - unlimited, missed, unlimited))
    if "--check" in sys.argv:
        same = [l.split("\t") for l in text.splitlines()] == [l.split("\t") for l in RESULTS.read_text().splitlines()]
        print("the table is the committed one" if same else "the table DIFFERS from experiment-results.tsv")
        return 0 if same else 1
    RESULTS.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
