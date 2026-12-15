---
name: dsp
description: Digital signal processing algorithms, engineering guidance and tested implementations for real-time audio. Covers filter design (biquad, Moog ladder, SVF, FIR, Linkwitz-Riley), audio effects (delay, reverb, dynamics, modulation, distortion, stereo processing), sound synthesis (oscillators, bandlimited waveforms, FM/PM, noise generation, envelopes), spectral analysis (FFT, envelope detection, beat detection), DSP utilities (fast math, interpolation, denormal prevention, dithering), and decision guidance for fractional delay, reverberator design, fixed-point arithmetic and embedded resource budgets. Use this skill whenever implementing audio DSP in C/C++, building synthesizers or effects, writing filter code, generating waveforms, or any task involving digital audio processing — even if the user doesn't explicitly mention "DSP."
---

# DSP — Digital Signal Processing for Audio

Building blocks and engineering guidance for real-time audio DSP in C/C++: reference code for filters, effects,
synthesis and analysis; decision guidance for the choices that have no single right answer; and a small set of
complete, tested implementations.

## When to Use This Skill

- Implementing audio filters, effects, synthesizers, or analyzers in C/C++
- Writing `processBlock()`, `process()`, or sample-by-sample DSP loops
- Designing biquad coefficients, Moog ladder filters, or state variable filters
- Building delay lines, reverbs, compressors, limiters, waveshapers, or stereo processors
- Generating bandlimited waveforms, noise, or envelopes
- Writing DSP for a processor without floating point, or to a memory and processing budget

For circuit-accurate emulation of a specific analog circuit (matching a schematic or SPICE reference), load `circuit-to-dsp` as well: it decides structure, solver, integrator and rate from measured error; this skill supplies the building blocks.

## How to Work

An algorithm is a choice among alternatives, and this skill is not a list of answers. For anything beyond a one-line
utility:

1. **State what is required**: sample rates, latency, the processor and whether it has floating point, memory, and
   what the result must guarantee (a ceiling never passed, a decay time, a tuning).
2. **Choose by the trade.** Where a choice has consequences the references say when each alternative fits and what
   it costs, with the measurements behind it and how far they go. Read that before picking; a finding about one
   structure is not a rule for all.
3. **Start from tested code** where there is some: `examples/` first (written for this skill, each with a stated
   contract and tests), then a reference block.
4. **Verify what was built**, not what was intended. Each decision reference ends with how. At the least: silence
   and DC in; the extremes of every parameter; more than one sample rate; a long run; a sanitizer build
   (`-fsanitize=address,undefined`); no allocation or lock in the audio path.
5. **Say what was not checked.** A number is not a sound: none of the guidance here was judged by ear, and none was
   measured on embedded hardware.

## Architecture

Read the file(s) for the task at hand.

**Decision guidance** (when to use what, what it costs, how to verify):

| Reference | Read it when |
|-----------|-------------|
| `references/fractional-delay.md` | Any delay read between samples: chorus, flanger, vibrato, a tuned loop or string. Which interpolator, and what it does to level, pitch and decay |
| `references/reverb-design.md` | Designing or sizing a reverberator: memory and operations, decay, density, structures compared |
| `references/fixed-point.md` | Integer arithmetic anywhere: word lengths, overflow, rounding, limit cycles, coefficient precision |
| `references/resource-budgets.md` | Targeting a microcontroller or a fixed CPU share: counting cost, measuring it, worst cases |

**Tested implementations** (`examples/`, with `examples/tests.cpp`; see `examples/README.md`): a fractional delay
line with three reads and an all-pass, a Q15 DC blocker, a compressor, a look-ahead limiter, a feedback-delay-network
reverberator.

**Reference code by domain:**

| Reference | Coverage | When to read |
|-----------|----------|-------------|
| `references/filters.md` | Biquad/RBJ, Moog ladder, SVF, FIR, DC block, formant, parameter smoothing, crossover | Any filter implementation |
| `references/effects.md` | Delay, reverb, compressor/limiter, phaser/wah, waveshaper/distortion, lo-fi, stereo, convolution | Any audio effect |
| `references/synthesis.md` | Oscillators, bandlimited waveforms, FM/PM, DSF, noise, envelopes, Chebyshev waveshaping, LFOs | Any sound generation |
| `references/analysis.md` | FFT, DFT, Goertzel, Walsh-Hadamard, envelope following, beat detection, LPC | Spectral analysis, detection |
| `references/utilities.md` | Fast math, interpolation, clipping, denormals, dithering, MIDI conversion, parameter mapping, benchmarking, lock-free FIFO | Conversion, audio safety, optimization |

The reference blocks are fragments: each is checked on its own, but none is a finished processor. Most are adapted
from the musicdsp.org archive; `references/sources.md` says which entry each came from, who the entry credits, and
what was changed. That file records where code came from; it does not say what licence applies to it, and for
most entries the archive states none. The examples were written for this skill and are the preferred starting
point for new implementations.

## Implementation Principles

These principles apply across all domains:

### Sample Rate Independence
Always derive coefficients from the sample rate. Never hard-code values that assume 44.1 kHz.

```cpp
// Coefficient from frequency and sample rate
float w0 = 2.0f * M_PI * cutoffHz / sampleRate;
```

### Denormal Prevention
Floating-point denormals (subnormal numbers near zero) can cost tens of times the normal CPU per operation, most severely on x86. In a feedback path, add a tiny offset to state variables:

```cpp
static constexpr float kDenormal = 1e-24f;
// In process loop:
state += kDenormal;
```

Or set the processor's flush-to-zero mode on the audio thread (`references/utilities.md`, Denormal Prevention). `-ffast-math` does not do that reliably: on arm64 it does not at all.

### Parameter Smoothing
Never change filter coefficients or gain values instantaneously — this causes clicks. Smooth parameters with a one-pole lowpass:

```cpp
// Time-based smoothing coefficient: reaches 63% of a step after smoothTimeMs
float a = expf(-1.0f / (smoothTimeMs * 0.001f * sampleRate));
// Per sample:
smoothedValue = a * smoothedValue + (1.0f - a) * targetValue;
```

### Audio Thread Safety
The process callback must never allocate memory, take locks, or call blocking OS functions. Pre-allocate all buffers, use lock-free communication for parameter updates, and avoid virtual dispatch in hot loops.

### Bilinear Transform / Prewarping
Most digital filters are derived from analog prototypes via the bilinear transform. The key mapping:

```
w0 = 2 * pi * fc / Fs
```

For higher accuracy at high frequencies, apply frequency prewarping:

```
wa = 2 * Fs * tan(w0 / 2)
```

## Code Conventions

All code examples in this skill use C/C++ with these conventions:

- `float` for audio samples (32-bit), `double` for coefficient calculation
- `sampleRate` or `sr` for sample rate in Hz
- `M_PI` for pi (define as `#ifndef M_PI ... #endif` for portability)
- Processing functions take input sample and return output sample
- State variables are class members (not globals)
- All frequencies in Hz unless explicitly noted otherwise
