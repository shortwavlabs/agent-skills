"""Original microcode for the machine model in machine.py. Nothing here is microcode of any product.

Each sample executes all 128 instructions, whether or not they do useful work. Three slots are fixed: the input is
stored at slot 0, the right output is taken at 0x60 and the left at 0x70. Two properties of the instruction set
shape every programme written here:

  - A is zero only immediately after the input slot, and no later instruction clears it without loading a half
    into it. A computation therefore starts at slot 1 and ends in a store; nothing is carried from there to the
    output slots 95 instructions later.
  - An output slot with a read emits the memory word at its address, so the outputs read back what was stored.

The first version of these programmes assumed that LDHF writes a zero and used it as a clear away from slot 0.
It reads. The frozen predictions caught that in the first run; case-study.md says what it cost.

Addresses are written relative to this sample's input cell, 0; negative offsets are cells written earlier.
A programme declares how many instructions it uses and how many cells of state it keeps.
"""
SIZE, SLOTS = 16384, 128
IN, OUT_R, OUT_L = 0x00, 0x60, 0x70
ADDHF, LDHF, STPOS, STNEG = 0, 1, 2, 3


class Microcode:
    def __init__(self, state_cells):
        self.slots, self.state_cells = {}, state_cells

    def at(self, slot, op, offset):
        self.slots[slot] = (op, offset)

    def words(self):
        where, at = [], 0
        for slot in range(SLOTS):
            if slot in self.slots:
                at = self.slots[slot][1] % SIZE
            where.append(at)
        out = []
        for slot in range(SLOTS):
            op = self.slots[slot][0] if slot in self.slots else ADDHF
            nxt = where[slot + 1] if slot + 1 < SLOTS else 1      # the next sample's input cell is one cell on
            d = (nxt - where[slot]) % SIZE
            out.append((op, d - SIZE if d >= SIZE // 2 else d))
        return out

    @property
    def used(self):
        return len(self.slots)


def through():
    """The input, unchanged: stored at slot 0 and read back at both output slots."""
    m = Microcode(0)
    m.at(IN, LDHF, 0)
    m.at(OUT_R, ADDHF, 0)
    m.at(OUT_L, ADDHF, 0)
    return m


def delay(length):
    """The input from `length` samples earlier. The length costs memory and no instruction."""
    m = Microcode(length)
    m.at(IN, LDHF, 0)
    m.at(OUT_R, ADDHF, -length)
    m.at(OUT_L, ADDHF, -length)
    return m


def comb(length):
    """y = x + 1/2 y[n-length]: x added to itself in halves, the old output added in a half, the result stored."""
    m = Microcode(length)
    m.at(IN, LDHF, 0)
    m.at(1, ADDHF, 0)
    m.at(2, ADDHF, 0)
    m.at(3, ADDHF, -length)
    m.at(4, STPOS, 0)                       # the state replaces the input in its own cell
    m.at(OUT_R, ADDHF, 0)                   # both outputs read the stored state
    m.at(OUT_L, ADDHF, 0)
    return m


def comb_three_quarters(length):
    """y = x + 3/4 y[n-length]: a half and the half of a stored half. The half of each output is kept for
    `length` samples in a second ring, in the cell the old output has just been read from."""
    m = Microcode(2 * length)
    m.at(IN, LDHF, 0)
    m.at(1, ADDHF, 0)
    m.at(2, ADDHF, 0)
    m.at(3, ADDHF, -length)
    m.at(4, ADDHF, -2 * length)
    m.at(5, STPOS, 0)
    m.at(6, LDHF, 0)                        # LDHF loads half: R = half of the new output
    m.at(7, STPOS, -length)                 # kept where it is read, two lengths later
    m.at(OUT_R, ADDHF, 0)
    m.at(OUT_L, ADDHF, 0)
    return m


def negated_comb(length):
    """y = x + half(complement of y[n-length]): subtraction is a store of the complement of R, which is
    one less than the negation, so this is not y = x - 1/2 y[n-length]. The complement is stored only
    after the output slots have read the output: a second version stored it into the same cell first and
    the converters emitted the complement."""
    m = Microcode(length)
    m.at(IN, LDHF, 0)
    m.at(1, ADDHF, 0)
    m.at(2, ADDHF, 0)
    m.at(3, ADDHF, -length)
    m.at(4, STPOS, 0)
    m.at(OUT_R, ADDHF, 0)
    m.at(OUT_L, ADDHF, 0)
    m.at(OUT_L + 1, LDHF, 0)                # the output, in halves, back into R
    m.at(OUT_L + 2, ADDHF, 0)
    m.at(OUT_L + 3, STNEG, 0)               # its complement replaces it in its own cell
    return m


PROGRAMMES = {"through": through, "delay": delay, "comb": comb, "comb_three_quarters": comb_three_quarters,
              "negated_comb": negated_comb}


def self_test():
    """The builder's mechanics, against values worked out by hand."""
    m = comb(7)
    words = m.words()
    if len(words) != SLOTS or m.used != 7:
        raise RuntimeError("a comb uses seven of the 128 slots")
    # slots 0 to 2 at 0, slot 3 at -7, slot 4 back at 0, and the sample ends one cell on
    if [words[s][1] for s in (0, 1, 2, 3, 4, 0x7F)] != [0, 0, -7, 7, 0, 1]:
        raise RuntimeError("deltas carry the address from one placed slot to the next: %r" % [words[s] for s in (2, 3, 4, 0x7F)])
    if [words[s][0] for s in (0, 1, 2, 3, 4, OUT_R, OUT_L)] != [LDHF, ADDHF, ADDHF, ADDHF, STPOS, ADDHF, ADDHF]:
        raise RuntimeError("a comb: a load, three half-adds, a store, two reads")
    if sum(d for _, d in words) % SIZE != 1:
        raise RuntimeError("over a sample the address advances by exactly one cell")
    for length in (1, 8000, 16000):
        if any(not -8192 <= d <= 8191 for _, d in comb(length).words()) or sum(d for _, d in comb(length).words()) % SIZE != 1:
            raise RuntimeError("a delta is 14 bits in two's complement, and a sample still advances by one cell, at length %d" % length)
    m = comb_three_quarters(7)
    if m.used != 10 or m.state_cells != 14 or [m.words()[s][1] for s in (2, 3, 4, 6, 0x5F)] != [-7, -7, 14, -7, 7]:
        raise RuntimeError("three quarters: ten slots, two rings, the chain 0, -7, -14, 0, 0, -7: %r" % [m.words()[s] for s in (2, 3, 4, 5, 6, 7, 0x5F)])
    m = negated_comb(7)
    if m.used != 10 or m.state_cells != 7 or [m.words()[s][0] for s in (OUT_L + 1, OUT_L + 2, OUT_L + 3)] != [LDHF, ADDHF, STNEG] \
            or [m.words()[s][0] for s in (OUT_R, OUT_L)] != [ADDHF, ADDHF]:
        raise RuntimeError("the negated comb reads its output at both output slots, then rebuilds it and stores its complement")
    print("microcode: self-test passed")


if __name__ == "__main__":
    self_test()
