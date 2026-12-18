"""Source-level oracles for the FX16 fixtures: the arithmetic each fixture was designed to perform, written as
plain integer maths from the fixture's design, with no instruction, address or register in it.

Each function takes the input samples and the mailbox writes [(frame, parameter, value)] of one stimulus and returns
the output samples as signed 16-bit integers, or None when the programme has no output.
Standard library only.
"""
TOP, LOW = (1 << 31) - 1, -(1 << 31)


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def rounded(a):                     # A rounded at bit 15, as 16 bits
    return ((a + 0x8000) >> 16) & 0xFFFF


def truncated(a):                   # A truncated toward minus infinity, as 16 bits
    return (a >> 16) & 0xFFFF


def gain(xs, writes):
    g = 19661                                   # 0.6
    return [s16(rounded(2 * g * s16(x))) for x in xs]


def one_pole(xs, writes):
    a, y = 9830, 0                              # y += a (x - y), the state kept truncated
    out = []
    for x in xs:
        y = s16(truncated((y << 16) + 2 * a * s16(x - y)))
        out.append(y)
    return out


def one_pole_direct(xs, writes):
    a, b, y = 9830, 22938, 0                    # y = a x + b y, one rounding point
    out = []
    for x in xs:
        y = s16(truncated(2 * a * s16(x) + 2 * b * y))
        out.append(y)
    return out


def delay_tap(xs, writes):
    h, buf, p = 16384, [0] * 8, 0               # (x + x[n-4]) / 2 over a circular buffer of eight
    out = []
    for x in xs:
        buf[p] = x & 0xFFFF
        d = s16(buf[(p + 4) % 8])
        out.append(s16(rounded(2 * h * s16(x) + 2 * h * d)))
        p = (p + 1) % 8
    return out


def feedback_comb(xs, writes, store=rounded):
    g, buf, p = 24576, [0] * 5, 0               # y = x + g y[n-5]
    out = []
    for x in xs:
        y = store((s16(x) << 16) + 2 * g * s16(buf[p]))
        buf[p] = y
        out.append(s16(y))
        p = (p + 1) % 5
    return out


def feedback_comb_truncated(xs, writes):
    return feedback_comb(xs, writes, truncated)


def feed_forward_echo(xs, writes):
    g, buf, p = 24576, [0] * 5, 0               # y = x + g x[n-5]
    out = []
    for x in xs:
        y = rounded((s16(x) << 16) + 2 * g * s16(buf[p]))
        buf[p] = x & 0xFFFF
        out.append(s16(y))
        p = (p + 1) % 5
    return out


def fir_with_saturation(xs, writes):
    c, buf, p, sa = 29491, [0] * 4, 0, 0        # four taps of 0.9; parameter 0 selects saturation
    out = []
    for n, x in enumerate(xs):
        if n % 8 == 0:                          # the control task runs every eighth frame
            seen = [v for f, _, v in writes if f <= n]
            if seen:
                sa = seen[-1] & 1
        p = (p - 1) % 4
        buf[p] = x & 0xFFFF
        a = 0
        for k in range(4):
            a += 2 * c * s16(buf[(p + k) % 4])
            if sa:
                a = max(LOW, min(TOP, a))
        out.append(s16(rounded(a)))
    return out


def smoothed_gain(xs, writes):
    k, c, target = 2048, 0, 0                   # c += (t - c) / 16, t from the mailbox every sixteenth frame
    out = []
    for n, x in enumerate(xs):
        if n % 16 == 0:
            seen = [v for f, _, v in writes if f <= n]
            if seen:
                target = seen[-1] & 0xFFFF
        c = s16(truncated((c << 16) + 2 * k * s16(target - c)))
        out.append(s16(rounded(2 * s16(c) * s16(x))))
    return out


def stepped_gain(xs, writes):
    c = 0                                       # c = mailbox value, read every sixteenth frame
    out = []
    for n, x in enumerate(xs):
        if n % 16 == 0:
            seen = [v for f, _, v in writes if f <= n]
            if seen:
                c = seen[-1] & 0xFFFF
        out.append(s16(rounded(2 * s16(c) * s16(x))))
    return out


def pass_through(xs, writes):
    return [s16(x) for x in xs]


def no_output(xs, writes):
    return None


ORACLES = {"gain": gain, "onepole": one_pole, "onepole_df": one_pole_direct, "circular": delay_tap,
           "comb": feedback_comb, "comb_trunc": feedback_comb_truncated, "echoff": feed_forward_echo,
           "firsat": fir_with_saturation, "smooth": smoothed_gain, "ctrlrate": stepped_gain,
           "control_only": no_output, "idops": pass_through}


def self_test():
    """Each oracle against a value worked out by hand."""
    if gain([8000], []) != [4800]:
        raise RuntimeError("gain: 0.6 times 8000")
    y = one_pole([8000] + [0] * 3, [])
    if y[0] != 2399:                            # floor(0.2999878 * 8000) = 2399
        raise RuntimeError("one_pole first step: %r" % y)
    if delay_tap([8000] + [0] * 5, []) != [4000, 0, 0, 0, 4000, 0]:
        raise RuntimeError("delay_tap")
    if feedback_comb([8000] + [0] * 10, [])[:6] != [8000, 0, 0, 0, 0, 6000]:
        raise RuntimeError("feedback_comb")
    if feed_forward_echo([8000] + [0] * 10, [])[:11] != [8000, 0, 0, 0, 0, 6000, 0, 0, 0, 0, 0]:
        raise RuntimeError("feed_forward_echo")
    # a write at frame 1 is first seen at the tick of frame 8. Before it the accumulator holds 0.9 x, 1.8 x, 2.7 x,
    # 3.6 x (to within the coefficient's rounding) and the 16-bit store wraps
    if fir_with_saturation([32000] * 8, [(1, 0, 1)]) != [28800, -7936, 20863, -15873, -15873, -15873, -15873, -15873]:
        raise RuntimeError("fir accumulates four taps before the control task takes effect")
    # the accumulator is limited to 1 - 2^-15; rounding it half up gives 0x8000, which is -32768 as a 16-bit word
    tail = fir_with_saturation([32000] * 9, [(1, 0, 1)])
    if tail[8] != -32768:
        raise RuntimeError("a saturated accumulator, rounded, wraps to full negative: %r" % tail)
    s = smoothed_gain([8000] * 40, [(8, 0, 32767)])
    if s[15] != 0 or s[16] != 500 or s[-1] == 0:
        raise RuntimeError("smoothed_gain: nothing before the tick of frame 16, 2047 of 32767 at it: %r" % s[14:20])
    if stepped_gain([8000] * 40, [(8, 0, 16384)])[16] != 4000 or stepped_gain([8000] * 40, [(8, 0, 16384)])[15] != 0:
        raise RuntimeError("stepped_gain: the step comes at the tick of frame 16")
    print("oracles: self-test passed")


if __name__ == "__main__":
    self_test()
