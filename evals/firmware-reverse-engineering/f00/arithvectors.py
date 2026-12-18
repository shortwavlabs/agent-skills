"""Hand-worked arithmetic vectors for FX16: short programmes, and what the accumulator, the status register and the
output must be, worked out by hand from isa.md.

Each vector is a headerless programme that reads one sample, does a few instructions, writes DAC and jumps back. For
every input the expected line is [output, A, SR]: the word written to DAC, and the accumulator and the status
register (SA | C << 1 | Z << 2 | N << 3 | V << 4) as they were just before that write. Flags keep their value from
one frame to the next unless an instruction changes them, so the inputs of a vector are read in order and the
expectations after the first depend on the frames before it.

What they cover: rounding (STR, STA, RND, a read of A); the accumulator's width and its guard bits; the wrap at 2^39
and the limit at 1 - 2^-15; SAT and what a store makes of it; the flags of ADD, SUB, ASL, LSR, NEG and CMP; a write
of SR and what it does and does not change; V staying set until SR is written; a branch on V.

freeze_b.py checks these against the reference interpreter before anything is frozen, and qualify.py runs the
analyst's emulator on them. A disagreement is investigated: nothing here is adjusted to make one disappear.
Standard library only.
"""
TOP, LOW = (1 << 31) - 1, -(1 << 31)
BIG, SMALL = (1 << 39) - 1, -(1 << 39)

SEVEN = "        ADD R4, A\n" * 7
HALF = "start:  MOVE #half, R1\n        MOVE ADC, R4\n        MPY R4, (R1)\n        %s\n        JMP start\n        .drom\nhalf:   .dw 16384\n"
LOOP300 = "start:  MOVE #coeffs, R0\n%sloop:   MOVE ADC, R4\n        MOVE #0x012C, R7\n        CLR\nagain:  MAC (R0), (R0)\n        SUB #1, R7\n        BNE again\n        STR DAC\n        JMP loop\n        .drom\ncoeffs: .dw 0x8000\n"
THREE = "start:  MOVE #three, R1\nloop:   MOVE ADC, R4\n        CLR\n        MAC R4, (R1)\n        MAC R4, (R1)\n        MAC R4, (R1)\n        SAT\n        %s\n        JMP loop\n        .drom\nthree:  .dw 29491\n"
SIMPLE = "start:  MOVE ADC, R4\n%s        JMP start\n"

# (name, text, inputs, expected [output, A, SR] per input, how the values were worked out)
VECTORS = [
    ("str_half_up", HALF % "STR DAC", [1, -1, 3, -3, 5, -5],
     [[1, 32768, 0], [0, -32768, 8], [2, 98304, 0], [-1, -98304, 8], [3, 163840, 0], [-2, -163840, 8]],
     "MPY by 0.5: A = 32768 x. STR adds 2^15 and shifts: +0.5 goes up to 1 and -0.5 goes up to 0."),
    ("sta_floor", HALF % "STA DAC", [1, -1, 3, -3, 5, -5],
     [[0, 32768, 0], [-1, -32768, 8], [1, 98304, 0], [-2, -98304, 8], [2, 163840, 0], [-3, -163840, 8]],
     "STA shifts without rounding: toward minus infinity, so -0.5 is -1."),
    ("rnd_then_read_a", HALF % "RND\n        MOVE A, DAC", [1, -1, 3, -3, 5, -5],
     [[1, 65536, 0], [0, 0, 4], [2, 131072, 0], [-1, -65536, 8], [3, 196608, 0], [-2, -131072, 8]],
     "RND rounds A itself and clears its low 16 bits; a read of A then gives bits 16 to 31, the rounded value."),
    ("read_a_is_truncation", HALF % "MOVE A, DAC", [1, -1, 3, -3, 5, -5],
     [[0, 32768, 0], [-1, -32768, 8], [1, 98304, 0], [-2, -98304, 8], [2, 163840, 0], [-3, -163840, 8]],
     "A read as an operand is bits 16 to 31: the same truncation as STA, taken before the MOVE's own flags."),
    ("eight_x_wraps_in_the_store", "start:  MOVE ADC, R4\n        MOVE R4, A\n" + SEVEN + "        STR DAC\n        JMP start\n",
     [8000, 4000, -8000, 4095, -4096, 0],
     [[-1536, 4194304000, 0], [32000, 2097152000, 0], [1536, -4194304000, 8], [32760, 2146959360, 0], [-32768, -2147483648, 8], [0, 0, 4]],
     "A holds 8 x with SA clear: 64000 for x = 8000, far above 1.0 and inside 2^39. The 16-bit store wraps it."),
    ("eight_x_limited_at_every_add", "start:  MOVE #1, SR\nloop:   MOVE ADC, R4\n        MOVE R4, A\n" + SEVEN + "        STR DAC\n        JMP loop\n",
     [8000, 4000, -8000, 4095, -4096, 0],
     [[-32768, TOP, 17], [32000, 2097152000, 17], [-32768, LOW, 25], [32760, 2146959360, 17], [-32768, LOW, 25], [0, 0, 21]],
     "With SA set every ADD is limited: at the fourth for 8000, and 1 - 2^-15 rounded is 0x8000. V stays set (bit 4) "
     "for the frames after; SA itself is bit 0."),
    ("wrap_at_2^39", LOOP300 % "", [0, 0],
     [[0, -455266533376, 20], [0, -455266533376, 20]],
     "300 products of 2^31: the 256th takes A to 2^39, one past the range, and it wraps to -2^39; 44 more give "
     "-2^39 + 44 x 2^31 = -212 x 2^31 = -106 x 2^16 x 2^16. A whole number of 16-bit units, and an even number of "
     "them, so the word is 0. The last SUB leaves Z and the wrap left V."),
    ("limit_at_every_product", LOOP300 % "        MOVE #1, SR\n", [0, 0],
     [[-32768, TOP, 21], [-32768, TOP, 21]],
     "The same with SA set: 2^31 is already past 1 - 2^-15, so the first product is limited and so is every one after."),
    ("sat_then_str", THREE % "STR DAC", [8000, 20000, -20000, 12000],
     [[21600, 1415568000, 0], [-32768, TOP, 16], [-32768, LOW, 24], [32400, 2123352000, 16]],
     "Three products of 0.9: 2.64 x, which passes 1.0 for x above 12124. SAT limits A and sets V; STR then rounds "
     "1 - 2^-15 up to 0x8000. The CLR is what makes each frame its own: A carries from one frame to the next."),
    ("sat_then_sta", THREE % "STA DAC", [8000, 20000, -20000, 12000],
     [[21599, 1415568000, 0], [32767, TOP, 16], [-32768, LOW, 24], [32399, 2123352000, 16]],
     "The same with STA: 1 - 2^-15 truncated is 32767, where rounded it was -32768; at the bottom both are -32768."),
    ("add_flags", SIMPLE % "        MOVE R4, R6\n        ADD R4, R6\n        MOVE SR, DAC\n", [0, 1, -1, 32767, -32768, 16384, -16384, 20000, -20000],
     [[4, 0, 4], [0, 0, 0], [10, 0, 10], [24, 0, 24], [22, 0, 22], [24, 0, 24], [26, 0, 26], [24, 0, 24], [18, 0, 18]],
     "x + x: C when the unsigned sum reaches 65536, V when the signed one does not fit, N from bit 15 of the result. "
     "32767 + 32767 is 65534: no carry, negative, an overflow (24). V set there is still set at -16384, where the sum "
     "fits: with its carry and its negative result, 26."),
    ("sub_flags", SIMPLE % "        MOVE #0, R6\n        SUB R4, R6\n        MOVE SR, DAC\n", [0, 1, -1, 32767, -32768, 16384, -16384, 20000, -20000],
     [[4, 0, 4], [10, 0, 10], [2, 0, 2], [10, 0, 10], [26, 0, 26], [26, 0, 26], [18, 0, 18], [26, 0, 26], [18, 0, 18]],
     "0 - x: C when 0 is below x as unsigned values, so for every x but 0; V only at -32768, and it stays. SUB "
     "leaves SA alone: with C, N and V the word is 26."),
    ("asl_flags", SIMPLE % "        ASL R4\n        MOVE SR, DAC\n", [0, 1, 16384, -32768, -1, 20000, -20000],
     [[4, 0, 4], [0, 0, 0], [24, 0, 24], [22, 0, 22], [26, 0, 26], [24, 0, 24], [18, 0, 18]],
     "ASL: C is the bit shifted out of bit 15, V when the doubled value does not fit. -1 shifted is -2: no new "
     "overflow, so V is what -32768 left."),
    ("lsr_flags", SIMPLE % "        LSR R4\n        MOVE SR, DAC\n", [0, 1, 2, -1, -32768, 32767],
     [[4, 0, 4], [6, 0, 6], [0, 0, 0], [2, 0, 2], [0, 0, 0], [2, 0, 2]],
     "LSR: C is the bit shifted out of bit 0; V is not touched and N is always 0."),
    ("neg_flags", SIMPLE % "        NEG R4\n        MOVE SR, DAC\n", [0, 1, -1, -32768, 20000, -20000],
     [[4, 0, 4], [8, 0, 8], [0, 0, 0], [24, 0, 24], [24, 0, 24], [16, 0, 16]],
     "NEG: V only at -32768, where -x does not fit; C is not touched."),
    ("cmp_flags", SIMPLE % "        CMP #0x0064, R4\n        MOVE SR, DAC\n", [100, 101, 99, -1, -101, 0],
     [[4, 0, 4], [0, 0, 0], [10, 0, 10], [8, 0, 8], [8, 0, 8], [10, 0, 10]],
     "CMP against 100: N when x is below it as a signed value, C when it is below it as an unsigned one, so a negative "
     "x gives N without C."),
    ("sr_write_bits", SIMPLE % "        AND #31, R4\n        MOVE R4, SR\n        MOVE #7, R5\n        MOVE SR, DAC\n", [0, 1, 31, 5, 18, 21],
     [[0, 0, 0], [1, 0, 1], [19, 0, 19], [1, 0, 1], [18, 0, 18], [17, 0, 17]],
     "A write of SR takes the five bits of the value and no more. The MOVE after it sets Z and N and leaves SA, C and V."),
    ("sa_selects_the_limit", SIMPLE % "        MOVE R4, R6\n        AND #1, R4\n        MOVE R4, SR\n        LSR R6\n        MOVE R6, A\n        ADD R6, A\n        ADD R6, A\n        STR DAC\n",
     [24576, 24577, 8192, 8193, 49152, 49153],
     [[-28672, 2415919104, 0], [-32768, TOP, 19], [12288, 805306368, 0], [12288, 805306368, 3], [8192, 4831838208, 0], [-32768, TOP, 19]],
     "Bit 0 of the input is written to SA. With it clear 3 (x >> 1) stays in A however large; with it set every ADD is "
     "limited. The LSR sets C from bit 0 of x, the same bit."),
    ("v_stays_until_written", SIMPLE % "        ASL R4\n        MOVE SR, DAC\n", [16384, 1, 1],
     [[24, 0, 24], [16, 0, 16], [16, 0, 16]],
     "16384 doubled is 0x8000: negative and an overflow. For 1 nothing overflows, and V is still set."),
    ("v_cleared_by_a_write", SIMPLE % "        ASL R4\n        MOVE SR, R5\n        AND #16, R5\n        MOVE R5, R7\n        MOVE #0, R6\n        MOVE R6, SR\n        MOVE R7, DAC\n",
     [16384, 1, 1],
     [[16, 0, 0], [0, 0, 0], [0, 0, 0]],
     "V after the ASL is kept in R7, then SR is written with 0: the next frame starts with V clear, so 1 gives 0."),
    ("branch_on_v", "start:  MOVE ADC, R4\n        MOVE R4, R6\n        ADD R4, R6\n        BVS over\n        MOVE #1, R7\n        JMP out\nover:   MOVE #2, R7\nout:    MOVE R7, DAC\n        JMP start\n",
     [1, 20000, -20000, 16383, 16384, -16385],
     [[1, 0, 0], [2, 0, 16], [2, 0, 18], [2, 0, 16], [2, 0, 16], [2, 0, 18]],
     "BVS takes the branch when x + x does not fit: 2, otherwise 1. V stays set after the first overflow: 16383 "
     "sums to 32766 and still branches. A negative x doubles past 65536, which is a carry."),
]

COVERS = {"rounding": ("str_half_up", "sta_floor", "rnd_then_read_a", "read_a_is_truncation"),
          "accumulator width and guard bits": ("eight_x_wraps_in_the_store", "eight_x_limited_at_every_add"),
          "wrap and limit at 2^39": ("wrap_at_2^39", "limit_at_every_product"),
          "SAT and the store": ("sat_then_str", "sat_then_sta"),
          "flags of 16-bit operations": ("add_flags", "sub_flags", "asl_flags", "lsr_flags", "neg_flags", "cmp_flags"),
          "a write of SR": ("sr_write_bits", "sa_selects_the_limit"),
          "V until it is written": ("v_stays_until_written", "v_cleared_by_a_write", "branch_on_v")}
NAMES = tuple(v[0] for v in VECTORS)


def self_test():
    """The shape of the table, and one value from each group by a second route."""
    for name, text, inputs, expected, why in VECTORS:
        if len(expected) != len(inputs) or any(len(line) != 3 for line in expected):
            raise RuntimeError("%s: one line of three values for every input" % name)
        if not 0 <= expected[0][2] <= 31 or any(line[1] < SMALL or line[1] > BIG for line in expected):
            raise RuntimeError("%s: a status of five bits, an accumulator of 40" % name)
    if sorted(sum(COVERS.values(), ())) != sorted(NAMES):
        raise RuntimeError("every vector is named under what it covers")
    by = {v[0]: v for v in VECTORS}
    # -2^39 + 44 x 2^31 is 44 - 256 = -212 times 2^31, which is -212 x 2^15 = -6946816 units of 2^16: exact, and a
    # multiple of 65536 of them, so the 16-bit word is 0. (A first hand value here was -316, from a quotient taken
    # to be -6947131.75; this second route refused it before anything was frozen.)
    if by["wrap_at_2^39"][3][0][1] != (44 - 256) * (1 << 31) or ((by["wrap_at_2^39"][3][0][1] + 0x8000) >> 16) % 0x10000 != 0:
        raise RuntimeError("the wrap: worked again from the powers of two")
    eight = by["eight_x_wraps_in_the_store"]
    if eight[3][0][1] != 8 * 8000 * 65536 or eight[3][0][0] != (64000 - 0x10000) or eight[3][3] != [8 * 4095, 8 * 4095 * 65536, 0]:
        raise RuntimeError("eight times 8000 kept to 16 bits, and eight times 4095")
    if by["str_half_up"][3][0][0] != 1 or by["sta_floor"][3][0][0] != 0 or by["sta_floor"][3][1][0] != -1:
        raise RuntimeError("half up against floor, for +0.5 and -0.5")
    sat = by["sat_then_str"][3]
    three = 3 * 2 * 20000 * 29491
    if sat[1][1] != (1 << 31) - 1 or sat[2][1] != -(1 << 31) or not (three > (1 << 31) - 1) or sat[3][1] != 3 * 2 * 12000 * 29491:
        raise RuntimeError("SAT: three products of 0.9 pass 1.0 at 20000 and not at 12000")
    print("arithvectors: self-test passed")


if __name__ == "__main__":
    self_test()
