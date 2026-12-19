"""Source-level oracles for the F00-B fixtures: accwrap, accsat, flags16, vclip and sawrite.

oracles.py is one of the generators of the original frozen file and is not changed: its digest is part of that file's
provenance. These are kept apart from it. Each function is the arithmetic the fixture was designed to perform, as
plain integer maths from the fixture's design and the rules of isa.md section 5, with no instruction, address or
register in it. It takes the input samples and the mailbox writes of one stimulus and returns the outputs.
Standard library only.
"""
TOP, LOW = (1 << 31) - 1, -(1 << 31)             # the data range in A, the limit when SA is 1
BIG, SMALL = (1 << 39) - 1, -(1 << 39)           # the whole accumulator


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def rounded(a):                                  # A rounded at bit 15, as 16 bits
    return ((a + 0x8000) >> 16) & 0xFFFF


def accumulate(a, value, sa):
    """A takes `value` under the accumulator rules: limited with SA, wrapped modulo 2^40 without."""
    if sa:
        return max(LOW, min(TOP, value))
    if value > BIG or value < SMALL:
        return ((value + (1 << 39)) % (1 << 40)) - (1 << 39)
    return value


def constant_wrap(xs, writes):
    """300 products of -1 by -1, 2^31 each: the accumulator passes 2^39 and wraps."""
    a = 0
    for _ in range(300):
        a = accumulate(a, a + 2 * (-32768) * (-32768), 0)
    return [s16(rounded(a))] * len(xs)


def constant_limit(xs, writes):
    """The same with SA set: limited to 1 - 2^-15 at the first product and at every one after."""
    a = 0
    for _ in range(300):
        a = accumulate(a, a + 2 * (-32768) * (-32768), 1)
    return [s16(rounded(a))] * len(xs)


def flags_of_input(xs, writes):
    """Five status bits of 16-bit operations on the input, packed into one word."""
    out = []
    for x in xs:
        u = x & 0xFFFF
        bit = [int(not -32768 <= 2 * s16(x) <= 32767),      # V of x + x
               int(u + u >= 0x10000),                       # C of x + x
               int(0 < u),                                  # C of 0 - x
               int(((0 - u) & 0xFFFF) >> 15),               # N of 0 - x
               int(u == 100)]                               # Z of x against 100
        out.append(s16(sum(b << k for k, b in enumerate(bit))))
    return out


def latched_overflow_guard(xs, writes):
    """x + x until the first frame in which that does not fit in 16 bits; x from then on. V stays set."""
    latched, out = False, []
    for x in xs:
        latched = latched or not -32768 <= 2 * s16(x) <= 32767
        out.append(s16(x) if latched else s16(2 * s16(x)))
    return out


def stepped_polarity(xs, writes):
    """The sign of the output follows bit 4 of the mailbox, read into the overflow flag every sixteenth frame."""
    invert, out = 0, []
    for n, x in enumerate(xs):
        if n % 16 == 0:
            seen = [v for f, _, v in writes if f <= n]
            if seen:
                invert = (seen[-1] >> 4) & 1
        out.append(s16(-s16(x)) if invert else s16(x))
    return out


ORACLES = {"accwrap": constant_wrap, "accsat": constant_limit, "flags16": flags_of_input,
           "vclip": latched_overflow_guard, "sawrite": stepped_polarity}


def self_test():
    """Each oracle against a value worked out by hand from isa.md."""
    # 300 products of 2^31: the 256th takes A to 2^39, one past the range, and it wraps to -2^39; 44 more give
    # -2^39 + 44 x 2^31 = -455266533376 = -212 x 2^31: exactly -6946816 units of 2^16, a multiple of 65536 of them,
    # so the 16-bit word is 0.
    if constant_wrap([0], []) != [0] or accumulate(0, 1 << 39, 0) != SMALL:
        raise RuntimeError("constant_wrap: the accumulator wraps at 2^39")
    if constant_limit([0], []) != [-32768]:
        raise RuntimeError("constant_limit: 1 - 2^-15 rounded half up is 0x8000")
    # x = 8000: no overflow, no carry, x is not 0, -x is negative, x is not 100: bits 2 and 3, 12
    # x = 100: no overflow, no carry, 0 < 100 so the borrow, -100 is negative, and equal: bits 2, 3 and 4, 28
    if flags_of_input([8000, 32768, -8000, 100, 0, 20000], []) != [12, 15, 6, 28, 0, 13]:
        raise RuntimeError("flags_of_input: %r" % flags_of_input([8000, 32768, -8000, 100, 0, 20000], []))
    # doubled while it fits; 20000 doubled is 40000, which does not, and every frame after is x whatever the input
    if latched_overflow_guard([1, 20000, -20000, 16383, 16384, -16385], []) != [2, 20000, -20000, 16383, 16384, -16385]:
        raise RuntimeError("latched_overflow_guard")
    # 32767 doubled is 65534, which is -2 as 16 bits: it does not fit, so that frame already gives x, and the
    # frame after is not doubled either
    if latched_overflow_guard([32767, 1, -32768, 0], []) != [32767, 1, -32768, 0]:
        raise RuntimeError("latched_overflow_guard: latched in the frame whose sum does not fit, and never released")
    # a write at frame 8 is first read at the tick of frame 16
    if stepped_polarity([8000] * 20, [(8, 0, 16)])[15:17] != [8000, -8000] or stepped_polarity([8000] * 20, [(8, 0, 2)])[16] != 8000:
        raise RuntimeError("stepped_polarity: the sign turns at the tick after a write with bit 4")
    print("oracles_b: self-test passed")


if __name__ == "__main__":
    self_test()
