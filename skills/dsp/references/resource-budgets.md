# Resource Budgets for Embedded DSP

How to decide whether an algorithm fits a processor before building on it, and how to show afterwards that it did.
This page is a method. **It contains no embedded measurements**: every timing in this skill came from a desktop
computer and is labelled so. A desktop figure does not transfer to a microcontroller, in either direction.

## Contents

1. [What is budgeted](#what-is-budgeted)
2. [Count before measuring](#count-before-measuring)
3. [Measure on the target](#measure-on-the-target)
4. [The worst case, not the average](#the-worst-case-not-the-average)
5. [When it does not fit](#when-it-does-not-fit)
6. [What to write down](#what-to-write-down)

## What is budgeted

| Resource | Unit | Limit comes from |
|---|---|---|
| Processing time | Processor cycles per sample, or time per block against the block's duration | Clock rate divided by sample rate, less interrupts, the converter driver and everything else that runs |
| Memory for delay | Words (samples) | Total RAM less code's data, stacks and buffers; often the first limit a reverberator or long delay meets |
| Memory for tables and state | Bytes | The same RAM; flash for constant tables |
| Latency | Samples | Block size, plus any look-ahead, plus the converters |
| Word length | Bits | The processor's native multiply, and whether it has a floating-point unit |

The time budget per sample is `clock rate / sample rate` cycles: a 168 MHz core at 48 kHz has 3500, before anything
else is subtracted. Decide what share the DSP may take (half is a common starting point, so that the rest of the
system and the worst case both fit) and call that the budget.

## Count before measuring

Counting is exact, costs nothing and works before the hardware exists.

- **Per sample**: memory reads, memory writes, multiplies, adds, divisions, calls to `exp`, `log`, `sin`, `sqrt`,
  and branches that depend on the signal. A division or a library call can cost as much as dozens of multiplies;
  on a processor without a floating-point unit every floating-point operation is a library call.
- **Per block or per parameter change**: coefficient calculations. Move transcendental functions here.
- **Memory**: every delay length, table and state variable, summed.

The examples of this skill, counted at 48 kHz:

| Example | Memory | Per sample |
|---|---|---|
| `fractional_delay.hpp`, cubic read | Delay length rounded up to a power of two, plus 4 | 1 write, 4 reads, about 10 multiplies |
| `dc_blocker_q15.hpp` | 16 bytes | 1 multiply (32 x 32 into 64 bits), 4 adds, 1 shift, 1 saturation |
| `compressor.hpp` | 7 words | 1 `log10`, 1 `pow`, a few multiplies; plus a square root with the mean-square detector |
| `limiter.hpp`, look-ahead `L` | `L` words of audio, `2 L` of gain, `L` 64-bit times | 1 division when over the ceiling, about 3 comparisons on average and at most `L` |
| `fdn_reverb.hpp` | 7277 words of delay and 1454 of diffusion (about 35 kB as `float`) | 8 reads, 8 writes, about 16 multiplies, 12 comparisons |

The compressor's two library calls are its cost. Computing the gain once per block of 16 or 32 samples and ramping
it between blocks is the standard answer; it changes the attack by up to a block.

## Measure on the target

Counts become cycles only on the processor, compiler and flags that will ship.

1. **Time the processing of a block, many times, and keep the largest and the smallest.** The smallest is the cost
   of the code; the largest is what the system must survive. A cycle counter, a hardware timer, or a pin raised
   around the call and read on an oscilloscope all serve; which is available depends on the processor.
2. **Use the real block size and the real signal path**, with interrupts running as they will.
3. **Feed the worst input**, not silence or a sine: see the next section.
4. **Check the stack and the heap separately.** The audio path should use no heap at all; this skill's examples
   are tested for that.
5. **Record the build**: compiler, version, optimization flags, floating-point settings. A figure without them
   cannot be compared with the next one.

On a desktop the same code can still be timed for *comparison between candidates*: see
[utilities.md](utilities.md#blockloop-benchmarking). Report nanoseconds per sample, say it is a desktop, and do not
convert it to anything.

## The worst case, not the average

Audio has a deadline every block. An algorithm that is fast on average and slow sometimes fails sometimes.

| Source of a worst case | Example | What to do |
|---|---|---|
| Work that depends on the signal | The limiter's sliding minimum: about three comparisons usually, up to the whole window after a long ramp | Budget for the bound, or use a structure whose bound is small |
| Subnormal numbers | A decaying filter or reverberator tail: each operation can cost tens of times more on processors that handle them in microcode or software | Flush them ([utilities.md](utilities.md#denormal-prevention)); test with silence after signal |
| Parameter changes | Recomputing coefficients with `tan` or `exp` in the same block as audio | Spread them, or compute them outside the audio path |
| Cache and memory speed | Long delay lines read at scattered positions | Measure with the real lengths |
| Voices | A polyphonic instrument at full polyphony | Measure at the maximum, with all voices in their costliest state |

## When it does not fit

In order of how little they change the result:

1. Move work from per sample to per block or per parameter change.
2. Replace a library call by a table with interpolation, and state the error measured.
3. Lower the cost of the structure: fewer lines, a shorter read (four points to two), a cheaper interpolator where
   the [trade](fractional-delay.md) allows it.
4. Fixed point where there is no floating-point unit ([fixed-point.md](fixed-point.md)).
5. Lower the internal sample rate for the part that can bear it (a reverberator's tank, a control path).

Each is a change to the algorithm and needs its own verification: a cheaper version that passes the old tests is the
aim, and the tests are how to know.

## What to write down

For each processing block: the budget and where it came from; the counts; the measured smallest and largest time
per block on the target, with the build; the memory, by category; the input that gave the largest time. Unknown is
written as unknown. A desktop figure is written as a desktop figure.
