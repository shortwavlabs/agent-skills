"""Original microcode for the machine model in machine.py. Nothing here is microcode of any product.

Each sample executes all 128 instructions, whether or not they do useful work. Three slots are fixed: the input is
stored at slot 0, the right output is taken at 0x60 and the left at 0x70. Two properties of the instruction set
shape every programme written here:

  - Every instruction that is not at a converter slot changes A and R. A value therefore cannot be kept across
    instructions that do something else: a computation is a run of consecutive instructions that ends at the slot
    that uses its result, and it starts with a clear (LDHF at a cell whose content no longer matters).
  - The address of each instruction is the address of the previous one plus that instruction's delta. An
    instruction that does something useful at address X also carries the delta that brings the next instruction
    to where it needs to be. Instructions that do nothing useful keep the address they are at.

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
    """y = x + 1/2 y[n-length]: x added to itself in halves, the old output added in a half."""
    m = Microcode(length + 1)
    m.at(IN, LDHF, 0)
    m.at(OUT_R - 4, LDHF, -length - 1)        # A = 0, at a cell no instruction stores anything else into
    m.at(OUT_R - 3, ADDHF, 0)
    m.at(OUT_R - 2, ADDHF, 0)
    m.at(OUT_R - 1, ADDHF, -length)
    m.at(OUT_R, STPOS, 0)                     # the right output is R, which is also the new state
    m.at(OUT_L, ADDHF, 0)                     # the left output reads the stored state back
    return m


def comb_three_quarters(length):
    """y = x + 3/4 y[n-length]: a half and the half of a stored half. The half of each output is kept for
    `length` samples in a second ring, in the cell the old output has just been read from."""
    m = Microcode(2 * length + 1)
    m.at(IN, LDHF, 0)
    m.at(OUT_R - 5, LDHF, -2 * length - 1)
    m.at(OUT_R - 4, ADDHF, 0)
    m.at(OUT_R - 3, ADDHF, 0)
    m.at(OUT_R - 2, ADDHF, -length)
    m.at(OUT_R - 1, ADDHF, -2 * length)
    m.at(OUT_R, STPOS, 0)
    m.at(OUT_L, ADDHF, 0)
    m.at(OUT_L + 1, LDHF, -length)            # the old output has been read: its cell is free
    m.at(OUT_L + 2, ADDHF, 0)                 # R = half of the new output
    m.at(OUT_L + 3, STPOS, -length)           # kept where it is read, two lengths later
    return m


def negated_comb(length):
    """y = x + half(complement of y[n-length]): subtraction is a store of the complement of R, which is
    one less than the negation, so this is not y = x - 1/2 y[n-length]."""
    m = Microcode(length + 1)
    m.at(IN, LDHF, 0)
    m.at(OUT_R - 4, LDHF, -length - 1)
    m.at(OUT_R - 3, ADDHF, 0)
    m.at(OUT_R - 2, ADDHF, 0)
    m.at(OUT_R - 1, ADDHF, -length)
    m.at(OUT_R, STPOS, 0)
    m.at(OUT_L, ADDHF, 0)
    m.at(OUT_L + 1, LDHF, -length)
    m.at(OUT_L + 2, ADDHF, 0)
    m.at(OUT_L + 3, ADDHF, 0)
    m.at(OUT_L + 4, STNEG, 0)                 # the complement of the new output replaces it in its own cell
    return m


PROGRAMMES = {"through": through, "delay": delay, "comb": comb, "comb_three_quarters": comb_three_quarters,
              "negated_comb": negated_comb}


def self_test():
    """The builder's mechanics, against values worked out by hand."""
    m = comb(7)
    words = m.words()
    if len(words) != SLOTS or m.used != 7:
        raise RuntimeError("a comb uses seven of the 128 slots")
    # slot 0x5C sits at -8, 0x5D to 0x5F at 0, 0, -7 and 0x60 back at 0: each delta is the difference
    if [words[s][1] for s in (0, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F, 0x7F)] != [0, -8, 8, 0, -7, 7, 1]:
        raise RuntimeError("deltas carry the address from one placed slot to the next: %r" % [words[s] for s in (0x5B, 0x5C, 0x5E, 0x5F, 0x7F)])
    if sum(d for _, d in words) % SIZE != 1:
        raise RuntimeError("over a sample the address advances by exactly one cell")
    if any(not -8192 <= d <= 8191 for _, d in comb(16000).words()):
        raise RuntimeError("a delta is 14 bits in two's complement, whatever the length")
    if sum(d for _, d in comb(16000).words()) % SIZE != 1:
        raise RuntimeError("a length near the memory size still advances by one cell")
    print("microcode: self-test passed")


if __name__ == "__main__":
    self_test()
