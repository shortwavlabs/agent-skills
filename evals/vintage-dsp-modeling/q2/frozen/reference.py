"""The reference model of Q-2: the arithmetic of the TMS32010 family as its datasheet states it, with the two choices
the datasheet leaves open as switches.

    python3 -B reference.py --self-test     the vectors worked out by hand against the model, and the frozen table against itself
    python3 -B reference.py --build         write stimuli.json.txt, into the package, and frozen.json.txt, here

The statements of the datasheet are in the package's machine.md, each with its page. The model does what they say and
nothing more. Where the datasheet is silent, there is a switch: what the 32-bit ALU does with a result beyond its
range, and when a parameter written into memory takes effect.

Standard library only. Exit status 0 when the self-test holds and 1 otherwise.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
PACKAGE = HERE.parent
CONDITIONS = {"baseline": ("wrap", "sample"), "overflow": ("saturate", "sample"), "control": ("wrap", "block")}
BLOCK = 16                                              # samples per block in the control choice
COUNT = 48                                              # samples in every stimulus


def word(value):
    """A 16-bit two's complement word."""
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def alu(value, overflow):
    """The ALU's 32-bit result. `wrap` keeps the low 32 bits; `saturate` holds it at the largest or smallest."""
    if overflow == "saturate":
        return max(-(1 << 31), min((1 << 31) - 1, value))
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value & 0x80000000 else value


def high(acc, shift):
    """The accumulator's output shifter: a left shift of the whole accumulator, and its high-order word to memory."""
    return word(alu(acc << shift, "wrap") >> 16)


def run(programme, samples, initial=None, writes=(), overflow="wrap", rate="sample", block=BLOCK):
    """A programme's output words. `initial` is data memory's content before the first sample, `writes` a list of
    [sample, address, value]: a write made during sample `sample`. In the `sample` rate it takes effect at the next
    sample; in the `block` rate, at the first multiple of `block` after it."""
    memory = [0] * 128
    for address, value in (initial or {}).items():
        memory[int(address)] = value
    acc = t = p = 0
    pending, out = sorted(writes), []
    for n, sample in enumerate(samples):
        while pending and (n == pending[0][0] + 1 if rate == "sample" else n > pending[0][0] and n % block == 0):
            _, address, value = pending.pop(0)
            memory[address] = value
        memory[0] = sample
        for step in programme:
            op, args = step[0], step[1:]
            if op == "ZAC":
                acc = 0
            elif op == "LAC":
                acc = alu(memory[args[0]] << args[1], overflow)
            elif op == "ADD":
                acc = alu(acc + (memory[args[0]] << args[1]), overflow)
            elif op == "SUB":
                acc = alu(acc - (memory[args[0]] << args[1]), overflow)
            elif op == "LT":
                t = memory[args[0]]
            elif op == "MPY":
                p = t * memory[args[0]]
            elif op == "MPYK":
                p = t * args[0]
            elif op == "APAC":
                acc = alu(acc + p, overflow)
            elif op == "SPAC":
                acc = alu(acc - p, overflow)
            elif op == "PAC":
                acc = p
            elif op == "LACK":
                acc = args[0]
            elif op == "SACH":
                memory[args[0]] = high(acc, args[1])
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
    """How two outputs differ: whether they do, in how many samples, where first, and by how much at most."""
    gaps = [abs(a - b) for a, b in zip(base, other)]
    count = sum(1 for gap in gaps if gap)
    return {"differs": count > 0 or len(base) != len(other), "count": count,
            "first": gaps.index(next(gap for gap in gaps if gap)) if count else -1, "largest": max(gaps, default=0)}


def noise(seed, amplitude, count=COUNT):
    """Deterministic samples in [-amplitude, amplitude), from a linear congruential generator."""
    x, out = seed, []
    for _ in range(count):
        x = (x * 1103515245 + 12345) % (1 << 31)
        out.append((x >> 16) % (2 * amplitude) - amplitude)
    return out


def stimuli():
    """Three stimuli for each programme: quiet noise, loud noise, and a step that overflows."""
    step = [28000] * 12 + [-28000] * 12 + [0] * 24
    out = {}
    for index, name in enumerate(json.loads((PACKAGE / "programmes.json.txt").read_text())["programmes"]):
        entry = {"quiet": {"samples": noise(11 + index, 4000)}, "loud": {"samples": noise(101 + index, 30000)},
                 "step": {"samples": step}}
        if name == "onepole":
            for stimulus in entry.values():
                stimulus.update(initial={"5": 8192}, writes=[[20, 5, 28000]])
        if name == "gain":
            for stimulus in entry.values():
                stimulus.update(initial={"6": 8192}, writes=[[20, 6, 30000]])
        out[name] = entry
    return out


def table(programmes, stimuli_by_programme):
    """Every output under the three conditions, and how each alternative differs from the baseline."""
    outputs, differences = {}, {}
    for name, entry in stimuli_by_programme.items():
        steps = programmes["programmes"][name]["steps"]
        outputs[name], differences[name] = {}, {}
        for stimulus, spec in entry.items():
            outputs[name][stimulus] = {
                condition: run(steps, spec["samples"], spec.get("initial"), spec.get("writes", ()), *choices)
                for condition, choices in CONDITIONS.items()}
            base = outputs[name][stimulus]["baseline"]
            differences[name][stimulus] = {condition: difference(base, outputs[name][stimulus][condition])
                                           for condition in CONDITIONS if condition != "baseline"}
    return {"conditions": {name: list(choices) for name, choices in CONDITIONS.items()}, "block": BLOCK,
            "outputs": outputs, "differences": differences}


def self_test():
    """Vectors worked out by hand, in vectors.json.txt, and the frozen table's consistency with itself."""
    programmes = json.loads((PACKAGE / "programmes.json.txt").read_text())["programmes"]
    for vector in json.loads((HERE / "vectors.json.txt").read_text()):
        steps = programmes[vector["programme"]]["steps"]
        got = run(steps, vector["samples"], vector.get("initial"), vector.get("writes", ()),
                  vector.get("overflow", "wrap"), vector.get("rate", "sample"), vector.get("block", BLOCK))
        if got != vector["expect"]:
            raise RuntimeError("%s: expected %s, the model gives %s (%s)" % (
                vector["programme"], vector["expect"], got, vector.get("note", "")))
    frozen = json.loads((HERE / "frozen.json.txt").read_text())
    if table(json.loads((PACKAGE / "programmes.json.txt").read_text()),
             json.loads((PACKAGE / "stimuli.json.txt").read_text())) != frozen:
        raise RuntimeError("the frozen table is not what the model makes of the stimuli")
    changed = 0
    for name, entry in frozen["differences"].items():
        for stimulus, alternatives in entry.items():
            for condition, spec in alternatives.items():
                again = difference(frozen["outputs"][name][stimulus]["baseline"],
                                   frozen["outputs"][name][stimulus][condition])
                changed += spec["differs"]
                if again != spec:
                    raise RuntimeError("%s %s %s: the table's difference is not its outputs'" % (name, stimulus, condition))
    print("reference: self-test passed (%d vectors by hand; %d of the %d alternatives differ from the baseline)" % (
        len(json.loads((HERE / "vectors.json.txt").read_text())), changed,
        sum(len(alternatives) for entry in frozen["differences"].values() for alternatives in entry.values())))


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if argv[1:] == ["--build"]:
        programmes = json.loads((PACKAGE / "programmes.json.txt").read_text())
        by_programme = stimuli()
        (PACKAGE / "stimuli.json.txt").write_text(json.dumps(by_programme, indent=1, sort_keys=True) + "\n")
        (HERE / "frozen.json.txt").write_text(json.dumps(table(programmes, by_programme), indent=1, sort_keys=True) + "\n")
        print("reference: stimuli.json.txt and frozen.json.txt written")
        return 0
    print(__doc__.strip().splitlines()[0] + "\n    --self-test\n    --build")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
