# Opportunities for the DSP skill, from the firmware research

2026-12-18. What [F00](qualification.md) and [F01](f01/case-study.md) support, checked against what the DSP skill already says. Nothing in the installed DSP skill was changed. The proposals marked *proposed* are on a separate branch, `research/dsp-integer-loops`, with its own draft pull request (#73), stacked on the branch of the research.

## Already covered: no change

| Finding | Where the skill has it |
|---|---|
| Rounding against truncation in recirculating structures; limit cycles; truncate toward zero to end them | `fixed-point.md`, rule 3 |
| An arithmetic right shift leaves −1 in a feedback path: a DC offset, a tail that never ends | `fixed-point.md`, rule 4 |
| A shift discards bits: a smoother stops short of its target | `fixed-point.md`, rule 2. The F01 instance, a gain that settles at 3999 for an ideal 4000, is this rule at a gain of one half |
| Gains made of shifts give decay times in coarse steps | `reverb-design.md`, "No multiplier at all" |
| Saturating every partial sum is wrong; sum wide, saturate once | `fixed-point.md`, rule 1 |

## Proposed

| Finding | Evidence | Change |
|---|---|---|
| **A loop's tail ends when its amplitude is one step.** A state of b steps below full scale rings to −6.02 b dB, whatever the loop gain; the gain decides how many passes that takes. Ten bits are needed to reach −60 dB at all. | F01, frozen criteria that held: an impulse of 8192 gives fourteen echoes to silence with a half in the loop, twenty-eight with three quarters; −60 dB comes at 9.97 and 24.01 passes | A short section and one block in `fixed-point.md` |
| **Overflow inside a loop.** Driven by 30000, a comb with a half gives a cycle of 16310 and −27381 where the ideal is 60000; a loop that limits at the store gives 32767. A first-order loop recovers when the drive stops; second-order sections can sustain an overflow oscillation with no input, which was not shown. | F01, frozen criteria that held | The same block |
| **A limit applied before rounding can wrap.** An accumulator limited to 1 − 2⁻¹⁵ and then stored rounded half up gives −32768. | F00, `firsat`: the frozen output, and the analyst's model reproduced it exactly | The same block |
| **Saturating arithmetic of the kind processors provide** was listed under *not covered*. | The three findings above | `fixed-point.md` moves it to covered, with its scope stated |
| **A second integer implementation.** Where every rounding step is specified, a model written from the description alone reproduced fourteen of fifteen programmes sample for sample. | F00, the prediction check | One sentence in *How to verify fixed-point code* |

## Recorded, not proposed

| Finding | Why not |
|---|---|
| A one's-complement store is off by one, and the complement of a value rebuilt from two halves is off by two | Specific to hardware without two's-complement subtraction. It belongs to the firmware skill's analysis reference, where it is |
| A halving rule that treats odd and even negatives differently puts a small offset on a symmetric signal | An instance of rule 4 |
| Delay length is free in instructions where addressing wraps modulo the memory size | A property of an addressing mode, not of an algorithm. It is in the firmware skill's analysis reference |
| Every instruction changes the accumulator, so a programme must compute, store and read back | Machine-specific |

## No evidence either way

Pitch shifting, fractional delay, modulation, multirate processing, graph scheduling and instruction-level optimisation were not examined: no firmware was opened and the case study covered a comb and nothing else. The earlier DSP studies remain the source for the first two. Parameter smoothing and control-rate updates were exercised in F00 but added nothing to what the skill has.
