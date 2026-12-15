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
else is subtracted. Decide what share the DSP may take and call that the budget. The share is a project decision: half is a
convention some start from, so that the rest of the system and the worst case both fit; it is not a finding.

## Count before measuring

Counting is exact, costs nothing and works before the hardware exists.

- **Per sample**: memory reads, memory writes, multiplies, adds, divisions, calls to `exp`, `log`, `sin`, `sqrt`,
  and branches that depend on the signal. Operations are not equal: a division or a library call usually costs
  several multiplies or many, by an amount to look up or measure for the processor; without a floating-point
  unit every floating-point operation is a library call.
- **Per block or per parameter change**: coefficient calculations. Move transcendental functions here.
- **Memory**: every delay length, table and state variable, summed.

The examples of this skill, as an illustration of the bookkeeping. Five kinds of figure, kept apart:

- **State**: the members the algorithm needs, summed by hand from the declarations.
- **Object size**: `sizeof`, which adds alignment padding and, for a class holding `std::vector`s, the containers'
  own pointers (24 bytes each here). Read on one desktop build (clang, arm64, 64-bit); it differs with the
  compiler, the word size and the standard library.
- **Allocated buffers**: bytes requested from the heap by `prepare`, counted by replacing `operator new`. The
  allocator's own overhead per block is not included.
- **Operations per sample**: an estimate, counted by reading the source. Not a measurement of anything.
- **Measured on a target**: nothing. No figure below comes from embedded hardware.

| Example | State | Object size (desktop build) | Allocated buffers | Operations per sample (estimated) |
|---|---|---|---|---|
| `DcBlockerQ15` | 20 bytes: one 64-bit and three 32-bit integers | 24 bytes (4 of padding) | none | 1 multiply (32 x 32 into 64 bits), 4 adds, 1 shift, 1 saturation |
| `AllpassFraction` | 12 bytes: three floats | 12 bytes | none | 1 multiply, 2 adds |
| `FractionalDelay`, cubic read, prepared for 4800 samples | The buffer and two indices | 40 bytes | 32,768 bytes: 8192 floats, the length rounded up to a power of two | 1 write, 4 reads, about 10 multiplies |
| `Compressor` | 36 bytes: nine floats | 36 bytes | none | 1 `log10`, 1 `pow`, a few multiplies; 1 square root more with the mean-square detector |
| `LookaheadLimiter`, look-ahead `L` = 64 | Three arrays of `L` floats, one of `L` 64-bit times, and its scalars | 160 bytes | 1,280 bytes: `20 L` | 1 division when over the ceiling; about 3 comparisons on average and at most `L`; 3 index wraps by `%` |
| `FdnReverb` at 48 kHz | 8731 floats of delay (7277 in the four lines, 1454 in the diffusers) and its scalars | 296 bytes | 34,924 bytes, in 8 blocks | 8 reads, 8 writes, about 16 multiplies, 12 comparisons |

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
| Subnormal numbers | A decaying filter or reverberator tail. On processors that handle them in microcode or software each operation is commonly reported to cost many times more; how much on a given processor was not measured here | Flush them ([utilities.md](utilities.md#denormal-prevention)); test with silence after signal |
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
