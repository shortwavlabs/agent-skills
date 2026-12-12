# Fixed point and devices

## Is it needed

A processor with a floating-point unit (Cortex-M4F, M7, M33 with FPU: Daisy Seed, Teensy 3.5 to 4.1, RP2350) runs the
floating-point output, and that is easier to get right. Fixed point is for the others: Cortex-M0+ (RP2040), M3, and
small AVR or 8-bit parts, if those are fast enough at all.

## What `-real fixed` does

Every `real` becomes Q16.16 in an `int32_t`: largest value 32767.99998, step 1/65536 = 0.0000153.

- **Code written for floating point does not carry over.** Of the fourteen other examples eleven do not compile, because
  a constant such as `48000.0` is out of range; `noise` and `drive` compile and give wrong results; only `width`
  works. [fixed_voice.vult](../examples/fixed_voice.vult) is written for it, in kHz.
- The compiler rejects constants that are too large. It does not notice products, sums or inputs that overflow: they
  wrap. Keep intermediate values below 32767, filter states included.
- Small constants fold to a multiple of the step without a word: `x / samplerate()` with `-samplerate 48000` becomes one
  step, 27% low.
- Increments are coarse: a phase step resolves `rate / 65536`, 0.73 Hz at 48 kHz, and is rounded down.
- A one-pole stops moving when `a * (x - y)` falls below one step: at 20 Hz and 48 kHz the output can rest 0.006 away
  from its input.
- Products round down, so feedback paths can settle at a small negative offset.

## Functions

Measured against double precision, runtime of 0.4.15:

| Function | Range | Largest error |
|---|---|---|
| `exp` | -10 to 1 | 0.00014 |
| `exp` | 1 to 10 | 1.4 near 10; holds 32767.99998 from 10.4 |
| `sin`, `cos` | angle (for `cos`, angle + pi/2) from -pi/2 up | 0.0045 |
| `sin` | **below -pi/2** | **2.0: wrong**. v1 fixed it. Add 2 pi first |
| `tan` | 0 to 0.78 | 0.0004 |
| `tanh` | -10 to 10 | 0.00005 |
| `tanh` | **10.4 to 11.8 in size** | **2.0: the sign flips**, in both versions. Clip to -10..10 first |
| `sqrt` | 0 to 30000 | 0.00002 |
| `log`, `log10`, `pow` | | **not implemented**: it compiles and returns nonsense; `log(2) + 2^2` gave 32768 |
| `a / b` | `b` = 0 | 0, without a trap |

`exp`, `tanh` and `tan` are loops and divisions: replace them by `@[table]` in a sample loop.

## Verify

Build the same file in floating and in fixed point and compare on the desktop, then look at what only fixed point gets
wrong: overflow at full-scale input and highest resonance, pitch at the lowest note, the resting value after a long
decay, and noise. Compile as C++20 with the undefined-behaviour sanitizer.

`fixed_voice.vult` at 44.1, 48 and 96 kHz: 440 Hz is 2.3 cents flat at worst, the filter is at -2.99 dB at its cutoff,
and blocks, reset and a second instance give the same bits.

## Memory on a device

- 0.4.15's `_init` builds the context on the stack: 1.5 MB for the echo, 262 KB for the reverb, 33 KB for the vibrato
  (compiled for Cortex-M7). Zero the memory and call the `@[init]` function instead
  ([how](code-generation.md#around-the-kernel)), or use v1, which initializes in place.
- Buffers are sized by the source: shorten the example's 192001 to what the rate and the longest time need.
- Put large contexts in external memory on a Daisy Seed (64 MB SDRAM) and small, busy ones in fast memory. Do not
  assume that SDRAM is zero at start-up.
- Generated code needs no heap, no exceptions and no RTTI. `random()` pulls in the C library's `rand`.

## Qualifying on a device

**Not evaluated here: no board was used and no firmware was linked.** The generated examples were compiled to objects for
`thumbv7em`, Cortex-M7, which shows that they translate, and nothing about speed or sound. To qualify one:

1. Build with the vendor's toolchain and record compiler, options, clock, block size and sample rate.
2. Measure cycles around the kernel with the cycle counter (`DWT->CYCCNT`) over at least 10 s of audio: mean, 99th
   percentile and largest. Include the events that cost most, such as a filter sweep or all voices starting at once.
3. Compare the largest with `clock / rate * block`. Leave a margin for the driver, and for what you did not
   measure.
4. Fill the stack with a pattern and read how much was used. Check the map file for the context's place and size.
5. Play a known signal through the board, record it, and compare with the desktop render at the same rate, after
   aligning the latency. Differences above the converter's noise need a reason.
6. Run for an hour with the parameters moving: no underrun, no drift of the cycle count, no DC.
