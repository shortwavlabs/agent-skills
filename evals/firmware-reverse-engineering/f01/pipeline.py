"""The pipeline of the MIDIverb's machine: five models of which word's opcode is in force at a slot and which
word's delta is added at the end of it, and original programmes that tell them apart.

Source: MAME, src/mame/alesis/midiverb.cpp at commit 296d44749f3d5e111552d823318c9368128d83f5 (BSD-3-Clause),
sha256 cc8f05ed3359ad4729f4c8f59ad571da3fa4ea0227eaf28bef4f62acad1fab29. Its loop, lines 159-177 and 252, at
slot pc reads the opcode of word pc-2, the delta of word pc-1, and adds that delta to the address after the slot.
The rest of the slot is restated from lines 181-252 and is what machine.py models. In its pull request #13283
(2025-01-28) the author writes that in the hardware "instructions in the ROM don't match the instructions being
executed, and neither do their addresses".

A model is a latency and an order. At slot s the opcode in force is word (s - latency) mod 128; the delta added
at the end of the slot is that same word's (order "after") or the next word's (order "before"):

  A   (0, after)    machine.py, the model of the F01 case study
  N   (1, after)    the driver's comment read literally
  L2  (2, after)    the driver's latency with F01's pairing
  B0  (0, before)   F01's latency with the driver's pairing
  D   (2, before)   the driver's loop

The predictions were worked out by hand and committed in pipeline-criteria.toml before this file existed.
No microcode of any product is used: every programme here is original. Standard library only; the experiment
reads its criteria with tomllib and needs Python 3.11, the self-test does not.
"""
SIZE, SLOTS = 16384, 128
IN, OUT_R, OUT_L = 0x00, 0x60, 0x70
ADDHF, LDHF, STPOS, STNEG = 0, 1, 2, 3
MODELS = {"A": (0, "after"), "N": (1, "after"), "L2": (2, "after"), "B0": (0, "before"), "D": (2, "before")}


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def documented_half(v):
    """The driver's formula, line 234: ((sign << 15) | (v >> 1)) + sign."""
    sign = v >> 15 & 1
    return (((sign << 15) | (v >> 1)) + sign) & 0xFFFF


def indices(slot, latency, order):
    """The word that supplies the opcode at a slot, and the word that supplies the delta added at its end."""
    if order not in ("after", "before"):
        raise ValueError("order is 'after' or 'before', not %r" % (order,))
    op = (slot - latency) % SLOTS
    return op, op if order == "after" else (op + 1) % SLOTS


def run(words, inputs, latency=0, order="after"):
    """words: 128 (opcode, delta) pairs. Returns both outputs and the final memory, accumulator, register, address."""
    if len(words) != SLOTS:
        raise ValueError("a programme is 128 words, not %d" % len(words))
    ram, a, r, offset = [0] * SIZE, 0, 0, 0
    left, right = [], []
    for x in inputs:
        for slot in range(SLOTS):
            op_at, delta_at = indices(slot, latency, order)
            op = words[op_at][0]
            bus = 0
            if slot == IN:
                bus = x & 0xFFFF
            if op == STPOS:
                bus = r
            if op == STNEG:
                bus = ~r & 0xFFFF
            if not (op & 2 or slot == IN):
                bus = ram[offset]
            if op & 2 or slot == IN:
                ram[offset] = bus
            if slot == OUT_R:
                right.append(s16(bus))
            if slot == OUT_L:
                left.append(s16(bus))
            if op & 1:
                a = 0
            if slot not in (IN, OUT_R, OUT_L):
                a = (a + documented_half(bus)) & 0xFFFF
                r = a
            offset = (offset + words[delta_at][1]) % SIZE
    return {"left": left, "right": right, "ram": ram, "a": a, "r": r, "offset": offset}


def rho(words):
    """The re-encoding that makes the driver's machine run a programme as F01's machine runs it."""
    return [(words[(j + 2) % SLOTS][0], words[(j + 1) % SLOTS][1]) for j in range(SLOTS)]


def rho_inv(words):
    return [(words[(k - 2) % SLOTS][0], words[(k - 1) % SLOTS][1]) for k in range(SLOTS)]


def programme(at):
    """All words (ADDHF, 0) except the words at the indices named."""
    words = [(ADDHF, 0)] * SLOTS
    for slot, word in at.items():
        words[slot] = word
    return words


FIXTURES = {
    "E1": (programme({126: (STPOS, 0)}), [4096]),
    "E2": (programme({96: (STPOS, 0)}), [512]),
    "E3": (programme({10: (STPOS, 8), 11: (ADDHF, -8)}), [1024]),
    "E5": (programme({127: (ADDHF, 7), 0: (ADDHF, -7)}), [1024]),
    "E6": (programme({96: (STPOS, 0), 120: (LDHF, 0)}), [128, 128, 128]),
    "U": (programme({}), [4096, 4096]),
}


def self_test():
    """The mechanics of the family against values worked out by hand from the driver's loop and the definitions."""
    # the driver's loop: slot pc takes the opcode of word pc-2 and the delta of word pc-1
    if [indices(s, 2, "before") for s in (0, 1, 2, 3, 126, 127)] != [(126, 127), (127, 0), (0, 1), (1, 2), (124, 125), (125, 126)]:
        raise RuntimeError("D: the driver's index arithmetic")
    if (indices(0, 0, "after"), indices(127, 0, "after"), indices(0, 1, "after"), indices(1, 1, "after")) != ((0, 0), (127, 127), (127, 127), (0, 0)):
        raise RuntimeError("A and N: the opcode of the word, or of the word before")
    if [indices(s, 2, "after") for s in (0, 1, 2)] != [(126, 126), (127, 127), (0, 0)]:
        raise RuntimeError("L2: two slots late, own delta")
    if (indices(0, 0, "before"), indices(127, 0, "before")) != ((0, 1), (127, 0)):
        raise RuntimeError("B0: the next word's delta")
    # under D each opcode runs at the address its own word's delta has already reached: word k's opcode is in
    # force at slot k+2; its own delta was added at the end of the slot before, and the next word's follows
    for k in range(SLOTS):
        s = (k + 2) % SLOTS
        if indices(s - 1, 2, "before")[1] != k or indices(s, 2, "before")[1] != (k + 1) % SLOTS:
            raise RuntimeError("D: own delta one slot before own opcode, the next word's at the end of own slot")
    # the re-encoding and its inverse on a programme whose word j is (j mod 4, j)
    toy = [(j % 4, j) for j in range(SLOTS)]
    if rho(toy) != [((j + 2) % 4, (j + 1) % SLOTS) for j in range(SLOTS)] or rho_inv(rho(toy)) != toy or rho(rho_inv(toy)) != toy:
        raise RuntimeError("rho: word j carries the opcode of j+2 and the delta of j+1")
    # line 234: an even negative value halves one further than toward zero, an odd one the same
    if (documented_half(8192), documented_half(0xFFFC), documented_half(0xFFFD), documented_half(0xFFFE)) != (4096, 0xFFFF, 0xFFFF, 0):
        raise RuntimeError("documented: 8192 -> 4096, -4 -> -1, -3 -> -1, -2 -> 0")
    for bad in ((0, "sideways"), (0, "")):
        try:
            indices(0, *bad)
        except ValueError:
            continue
        raise RuntimeError("an order other than after or before is refused")
    try:
        run(toy[:3], [0])
    except ValueError:
        pass
    else:
        raise RuntimeError("a programme of three words is refused")
    print("pipeline: self-test passed")


if __name__ == "__main__":
    self_test()
