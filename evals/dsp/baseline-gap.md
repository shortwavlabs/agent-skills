# The `dsp` skill before this research: baseline and gaps

Read on 2026-12-14 at `cd65819`: `skills/dsp/SKILL.md` and all five references, 2,427 lines. Nothing in the skill was
compiled or run for this page. Every statement below about a defect is **read, not run**: a candidate to confirm in the
harness before the skill is changed.

## What the skill is

A cookbook of 94 fenced C++ blocks, by its own account derived from the musicdsp.org archive, in five
references (filters, effects, synthesis, analysis, utilities) behind a 91-line `SKILL.md`. It has no examples folder,
no scripts, no tests and no evaluation record. Nothing under `evals/` exercised it before this folder.

## Strengths

- Broad vocabulary: an agent finds a starting shape for most common blocks (RBJ biquads, three state-variable forms,
  ladder filters, windowed-sinc FIR, Hermite interpolation, mip-mapped wavetables, envelope followers, dither).
- `SKILL.md` is short, routes by task, and states five sound principles (rate independence, denormals, smoothing,
  audio-thread safety, prewarping).
- It hands circuit-accurate work to its sibling skill instead of duplicating it.

## Weaknesses

1. **No evidence.** No snippet has a test, a measured response or a stated error. The skill cannot say which of its
   snippets work.
2. **Recipes without decisions.** There is no guidance on choosing between alternatives (which interpolator for a
   modulated delay, which reverb structure for a memory budget), and no failure modes beyond denormals and clicks.
3. **Floating point on a desktop is assumed.** Arithmetic that does not behave like `float` is absent (table below).
4. **Candidate defects**, listed at the end.

## Coverage against the research areas

The "Elsewhere" column rests on the headings of the sibling skills' references and on a search of `skills/` for
the terms of each row, not on a full reading of them. It names a sibling skill that already covers the point for its own purpose; the research must refer to it,
not repeat it. A sibling's coverage does not help an agent that has only `dsp` loaded.

| Area | In `dsp` today | Elsewhere in the repository | Gap |
|---|---|---|---|
| Q formats, accumulator headroom, guard bits | Nothing. "Fixed-point" appears twice, as a label on float code and on one noise generator | `vult-dsp` fixed-point reference: Q16.16 as that compiler emits it, with measured function errors | **Open** |
| Rounding, truncation bias, saturation against wraparound | Nothing | One line in `vult-dsp` (products round down; sums wrap) | **Open** |
| Limit cycles, coefficient quantization, filter structure under quantization | Nothing. Direct form I only, no discussion of forms | Two case studies (`circuit-to-dsp`, `bbd-modeling`) report tiny limit cycles of floating-point models; nothing on fixed point or on filter forms | **Open** |
| Dither and noise shaping | One TPDF dither with second-order shaping, no explanation of when or why | None | Partial |
| Circular buffers, multi-tap, delay-memory budgeting | A static delay and one feedback delay, `%` indexing | `faust-dsp`, `vult-dsp` examples (echo, vibrato) | Partial |
| Fractional delay: linear, cubic, Lagrange, allpass | Four polynomial interpolators as formulas; no allpass or Lagrange, no comparison of response or cost | Coherent-tone error measurement in `dsp-engineer`; `faust-dsp` tabulates its library's Lagrange delays against linear | **Open** as a decision |
| Modulated delay, Doppler, chorus, flanger | No chorus or flanger. The feedback delay claims no pitch artifacts under a changing delay time | Variable-clock rendering in `bbd-modeling`, for that device | **Open** |
| Reverb: comb and allpass networks, feedback delay networks, matrices, decay control, modulation, memory | A six-row table of approaches and one delay-time helper. No implementation, no stability condition | One four-line feedback delay network with a Hadamard matrix each in `vult-dsp` and `faust-dsp`, as tested examples | **Open** |
| Pitch shifting in the time domain | Nothing. One offline granular stretch | Named as ready-made objects in `plugdata-patch`; no method | **Open** |
| Phaser, LFOs, phase accumulators, table oscillators | Present | Present | Covered; fixed-point phase accumulators are not |
| Envelope detection, compression, limiting | Present; the "RMS" compressor detects peaks | Compander of one device family in `bbd-modeling` | Partial; companding as a technique is open |
| Clipping, gain staging, headroom in a chain | Waveshapers only | Aliasing and oversampling in `guitar-dsp` | Partial |
| FM, wavetables, sample interpolation, anti-aliasing | Present | Present | Covered |
| Voice allocation, polyphony | Nothing | `faust-dsp` polyphony | Out of scope unless a case study needs it |
| Cost per sample, memory per algorithm, block against sample processing, memory placement, deterministic timing | An x86-only cycle counter | Device qualification steps in `vult-dsp`; CPU budget of one engine in `bbd-modeling`; performance of a validated model in `circuit-to-dsp` | **Open** as a general method |
| Verification of an audio algorithm | Nothing | The shared kernel suite under `evals/dsp-languages`; engineering checks in `dsp-engineer` | **Open** for this skill |

## Candidate defects (read, not run)

| Where | What it looks like |
|---|---|
| `effects.md`, feedback delay | Says interpolation gives "delay time changes without pitch artifacts". A moving read position changes pitch whatever the interpolator; the delay time is also unsmoothed |
| `effects.md`, "RMS Compressor" | Detects `fabsf`, not a mean square; the gain law is linear in level, not in decibels |
| `effects.md`, lookahead limiter | Scans the whole window for every sample |
| `effects.md`, polynomial waveshaper | Heading says third harmonic, comment says second |
| `filters.md`, `RCFilter::getHighpass` | Uses `input`, which is not in scope: would not compile |
| `filters.md`, `LinkwitzRiley4` | Coefficients and state, no processing function |
| `filters.md`, formant filter | Coefficient table is a placeholder |
| `filters.md` and `SKILL.md`, smoother | `exp(-2*pi / (t * sr))` is called time-based; its time constant would be `t / (2*pi)` |
| `SKILL.md` and `utilities.md`, denormals | Described as an x86 matter cured by `-ffast-math`; nothing for ARM, where the mechanism and the flags differ |
| `utilities.md`, fast math | Pointer-cast type punning (undefined in C++); `long` assumed to be 32 bits; an SSE intrinsic presented as portable |
| `utilities.md`, benchmark | x86 `rdtsc` only, result truncated to 32 bits |
| `synthesis.md`, formant carrier | Takes the sine of whole multiples of 2 pi: always zero |
| `synthesis.md`, smooth random LFO | Frequency starts at zero, so the phase never wraps and the first target, read uninitialized, is never set |
| `synthesis.md`, pink noise | Shifts a sum of 16-bit values right by 16 bits; depends on the range of `rand()` |
| `synthesis.md`, sinc-train sawtooth | Phase advance and wrap do not look consistent |
| `analysis.md`, Goertzel (first form) | Uses a real exponential where the complex one belongs |
| `analysis.md`, beat detector | The `else` belongs to the second `if`, so the upper threshold has no effect |
| `analysis.md`, partial analysis | The harmonic number is used as a frequency in hertz |
| `analysis.md`, tree limiter | A fragment: no sliding window |

## A provenance question about the skill itself

The skill says it is derived from a community archive of code snippets. The licence of each snippet is not recorded
in the skill. That is the same question this research asks of firmware, and it is the owner's to decide; it is listed
in the [tracker](README.md#open-questions).
