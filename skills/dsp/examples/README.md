# Tested examples

Five small implementations written for this skill, each complete, each with tests that state what it guarantees.
They are not adapted from the MusicDSP archive or from any other code: the methods are standard and the sources
named in each file are for the method. Use them as they are, or as the pattern for the same job in another form.

| File | What it is | Its guarantees, each tested |
|---|---|---|
| [fractional_delay.hpp](fractional_delay.hpp) | A delay line read at the nearest sample, linearly or with a four-point cubic; a first-order all-pass for a fixed fraction | Whole delays exact; error and level of each read at stated frequencies; the all-pass delays by what was asked; a moving read shifts pitch by the slope; a delay that is out of range or not a number stays inside the buffer |
| [dc_blocker_q15.hpp](dc_blocker_q15.hpp) | A DC blocker in 16-bit fixed point | A constant of either sign ends at exactly zero; a full-scale step saturates and does not wrap; within 2 steps of the same filter in double precision; the cutoff it reports is the cutoff it has |
| [compressor.hpp](compressor.hpp) | A feed-forward compressor, peak or mean-square detector, soft knee | The static curve; attack and release times; continuity of the knee; silence ends at exactly zero state |
| [limiter.hpp](limiter.hpp) | A look-ahead peak limiter | No sample above the ceiling for any input tried; a steady overdriven sine stays a sine (third harmonic under -80 dB); a signal under the ceiling is delayed and otherwise bit-identical; not-a-number in does not poison it |
| [fdn_reverb.hpp](fdn_reverb.hpp) | Four delay lines through an orthogonal matrix, with diffusion and damping | The decay asked for is the decay measured, within 5%, at 44.1, 48 and 96 kHz; delay lengths share no factor; the tail ends at exactly zero with no subnormal value; finite at the longest decay |

Every example is also tested for allocation through C++ `operator new`: none while processing. `prepare`
allocates and belongs outside the audio callback.

**What that does and does not show.** The count sees `new` and the standard containers. It does not see a direct
`malloc`, and it says nothing about locks, system calls, page faults on memory touched for the first time, or how
long a call can take. Those are argued from the source: no example takes a lock, calls the system, or waits; the
limiter's work per sample is bounded by its look-ahead and usually small. Real-time safety on a given system is
established on that system.

## Contracts

Each header begins with its contract: what must be called before use, which calls are safe during audio, the
range of each parameter and what happens outside it, what happens to samples that are not finite, the sample
rates it was tested at, and what it leaves out. In short:

- **Prepare first, outside the audio callback.** Used before that, each example is safe and does little.
- **Parameters outside their range are held to it**; a parameter that is not a number takes a stated fallback.
  Each case is tested.
- **One thread at a time.** No setter is synchronized: handing a new value to the audio thread is the caller's job.
- **Signed right shifts** in the fixed-point example must be arithmetic. C++17 leaves that to the compiler; a
  `static_assert` in the file refuses one that does otherwise.

These are **reference implementations to read, test against and adapt**. None is a finished processor: there is no
parameter smoothing, no channel handling beyond what each file states, no host integration, and no measurement on
the hardware it would run on.

## Running the tests

```bash
c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all tests.cpp -o tests && ./tests
```

No framework and no dependency beyond a C++17 compiler. The same command runs in this repository's continuous
integration on Linux (x86-64); it was written and run on macOS (arm64). The sanitizers are part of the test: reads
outside a buffer and overflow of a signed integer fail it.

Each limit in `tests.cpp` is derived beside the test or in the reference it names. To see that a test means
something, break the example and run it again; these were tried:

| Change | What fails |
|---|---|
| Discard the accumulator's fraction in the DC blocker | A constant input stops 381 steps from zero |
| All-pass coefficient `1 - d` in place of `(1 - d) / (1 + d)` | A delay of 0.5 samples measures 0.33 |
| Limiter without the sliding minimum | The steady sine passes the ceiling and its third harmonic rises to -61 dB |
| Compressor or reverberator without the step that ends small values | State or output becomes subnormal |
| Feedback matrix scaled so that it is no longer orthogonal | The decay measures 0.73 of what was asked |
| No upper limit on the delay asked for | The sanitizer stops the run |

One change did **not** fail: a 32-bit accumulator in the DC blocker. Its result fits 32 bits exactly, as the file
says; the 64-bit register is margin, not necessity.

## What they are not

- Not the best of their kind. Four lines make a sparse reverberator; a sample-peak limiter is not a true-peak
  limiter; a cubic is not the best interpolator for every job. Each file and its reference say what was traded.
- Not measured on embedded hardware. See [resource-budgets.md](../references/resource-budgets.md).
- Not judged by ear. Every guarantee above is a number.
