# F01: why 24 predictions missed

Written on 2026-12-18, after the third run of the [case study](case-study.md), at the owner's request that every remaining miss be analysed. **No limit is changed.** [criteria.toml](criteria.toml) is as committed in `88fce42` and [experiment-results.tsv](experiment-results.tsv) is as the third run printed it, with one row added that has no limit (last section).

Every corrected value below was derived after the measured value was known, so **none of them is a prediction**. They are explanations, and each is held to a rule that gives the measured value without running the machine: [failures.py](failures.py), whose `--check` exits 1 if a rule does not reproduce the committed value, if a value outside its limits is not listed here, or if more than one value has no limit.

| Cause | Values |
|---|---|
| A clear instruction and a cell for it, which only the misread instruction needed | 5 |
| The complement of the output is rebuilt in two halves; the frozen ideal stored it exactly | 9 |
| Arithmetic in the hand-worked criteria | 7 |
| A truncating loop stops one step below its fixed point | 3 |

## 1. A clear instruction and a cell for it (5 values)

| Value | Frozen | Measured |
|---|---|---|
| comb `state_cells` | 8 | 7 |
| comb_three_quarters `slots` | 11 | 10 |
| comb_three_quarters `state_cells` | 15 | 14 |
| negated_comb `slots` | 11 | 10 |
| negated_comb `state_cells` | 8 | 7 |

The criteria were worked out against the first versions of the programmes (`microcode.py` at `88fce42`). Those began each computation with an `LDHF`, taken as a store of zero that cleared the accumulator at a cell of its own. `LDHF` is a load. The first run found it, and the programmes were rewritten; the criteria stayed.

In the rewritten programmes the accumulator is zero right after the input slot, so no clear is needed and no cell is set aside for one. Each frozen count is the corrected programme's count plus one: one cell in all three programmes, and one instruction in the two that also keep a second half or a complement. The comb's instruction count passed because its first version stored at the right output slot, which the corrected programme does not.

These five say nothing about the machine. They are what a freeze costs when the design changes after it, and the method should keep paying it.

## 2. The complement is rebuilt (9 values)

| Value | Frozen | Measured |
|---|---|---|
| negated_comb `nonzero_echoes` | 14 | 12 |
| negated_comb `echo_3` | −1024 | −1023 |
| negated_comb `echo_8` | 31 | 30 |
| negated_comb `echo_12` | 1 | 0 |
| negated_comb `echo_13` | −1 | 0 |
| negated_comb `ideal_max_error` | 1 | 2 |
| negated_comb `oracle_mismatches` | 0 | 11 |
| negated_rules `toward_zero_nonzero` | 14 | 12 |
| negated_rules `documented_nonzero` | 13 | 12 |

The frozen numbers and the frozen oracle assumed that the ring keeps the exact complement of each output: w = ~y. The instruction set cannot do that. An output comes back into the register only through two half-loads, so the register holds 2·half(y), and the store complements that: w = ~(2·half(y)). Consequence 6 of the case study says so in words; the numbers were not recomputed with it.

Under an impulse of 8192, halving toward zero, the echoes go:

| Echo | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Frozen oracle, exact complement | 8192 | −4096 | 2047 | −1024 | 511 | −256 | 127 | −64 | 31 | −16 | 7 | −4 | 1 | −1 |
| Rebuilt complement | 8192 | −4096 | 2047 | −1023 | 510 | −255 | 126 | −63 | 30 | −15 | 6 | −3 | 0 | 0 |
| The comb it approaches, y = x − ½y | 8192 | −4096 | 2048 | −1024 | 512 | −256 | 128 | −64 | 32 | −16 | 8 | −4 | 2 | −1 |

The second echo already shows the loss: the complement of −4096 is 4095, and half of 4095 toward zero is 2047. The third shows the rebuild: 2·half(2047) is 2046, its complement is −2047, and half of that is −1023. Each pass loses one step in the rebuild and, on an odd negative value, one in the halving. The twelfth echo is zero and the tail stays zero: the complement of zero is −1, whose half toward zero is zero, whose rebuilt complement is again −1.

- `ideal_max_error` is 2: the rebuilt train departs from y = x − ½y by 2 at the fourth echo (510 against 512) and at every second echo after it.
- `oracle_mismatches` is 11: the frozen oracle differs from the machine at the third echo and at each of the ten after it.
- Over 730 samples the count is the same 12 under halving toward zero. Under the driver's rule it is 12 as well: the frozen 13 is what the exact complement gives under that rule, one echo fewer than toward zero, and the rebuild takes one more.

## 3. Arithmetic in the hand-worked criteria (7 values)

**The input passes through the same halving (3).**

| Value | Frozen | Measured |
|---|---|---|
| half_rules `documented_echo_1` | −4095 | −4094 |
| half_rules `documented_nonzero` | 13 | 12 |
| half_rules `documented_sum` | −16370 | −16356 |

The frozen chain took the impulse as entering the loop whole and applied the driver's asymmetric rule to the loop alone: −8192, −4095, −2047, −1023, −511, −255, −127, −63, −31, −15, −7, −3, −1. The input is added to itself in halves, and under that rule 2·half(−8192) is −8190. The chain is then −8190, −4094, −2046, −1022, −510, −254, −126, −62, −30, −14, −6, −2, 0: twelve echoes, sum −16356.

**One echo too many in a sum (1).**

| Value | Frozen | Measured |
|---|---|---|
| half_rules `floor_sum` | −16385 | −16384 |

One hundred samples hold fifteen echoes, at samples 0, 7, …, 98. Halving toward minus infinity they are −8192, −4096, …, −2, −1, −1, which sum to −16384. The frozen sum has sixteen terms.

**Three wrong numbers (3).**

| Value | Frozen limits | Measured | The expression |
|---|---|---|---|
| decay `passes_60db_three_quarters` | 24.0111 to 24.0114 | 24.0118 | ln 1000 ÷ ln 4/3 = 24.01177 |
| density `single_comb_echo_rate` | 21.000 to 21.001 | 21.0013 | 23437.5 ÷ 1116 = 21.00134 |
| reach `max_delay_ms` | 699.07 to 699.09 | 699.0080 | 16383 ÷ 23437.5 = 0.699008 s |

The first is wrong in the fourth decimal. The second is what an integer sample rate would give: 23437 ÷ 1116 is 21.0009, inside the frozen limits. How the third was obtained is not recorded; it is wrong by 0.08.

## 4. A truncating loop stops one step short (3 values)

| Value | Frozen | Measured |
|---|---|---|
| dc_gain `out_2000` | 4000 | 3999 |
| dc_gain `out_2001` | 4000 | 3999 |
| dc_gain `ratio_2001` | 1.9989 to 1.9991 | 1.9985 |

4000 is a fixed point of y = 2000 + ½y, and the frozen value took the fixed point for the limit. Approached in steps that halve toward zero the output rises through 3992, 3996, 3998 to 3999: from 3998 the loop gives 2000 + 1999, and from 3999 it gives 2000 + 1999 again. The sequence never reaches 4000. An input of 2001 enters as 2·half(2001), which is 2000, as the criterion's comment says; so it gives the same 3999, and the ratio is 3999 ÷ 2001 = 1.9985.

## What the misses say about the method

- **Fourteen of the 24 were decided before any run** (groups 1 and 2). Five are the price of correcting a design after the freeze, which is the freeze working as intended. Nine are a consequence that the case study stated in prose while its numbers assumed otherwise; the remedy is a check before the run, that every stated consequence is also computed as a number and compared with the limits.
- **Ten are arithmetic (groups 3 and 4)**, of a kind a second derivation would find. The remedy is mechanical: commit the expression with each numeric limit, and evaluate it separately before the run, so that a limit is frozen as a derivation and not as a typed number.
- **None was repaired by moving a limit.** The frozen file keeps all 24 wrong.

## The 87th value

The table has 87 rows; 86 have limits frozen in `88fce42`: 62 inside, 24 outside. The 87th, `negated_comb rebuild_mismatches`, has none. It was added to `experiments.py` in `44dbc5f`, the results commit, after the third run, to test the explanation in section 2: whether the machine equals the recurrence the instruction set allows. It is 0 on all 100 samples. Because it was written after the result, it confirms that explanation and is not a prediction; because it has no limit, the program reports it as measured and it cannot fail. The third run's own table ([third-run.txt](runs/third-run.txt)) has the 86, and agrees with the committed table on every one of them.

## How to run

    python3 evals/firmware-reverse-engineering/f01/failures.py --check
    python3 evals/firmware-reverse-engineering/f01/failures.py --self-test
