# Research targets

2026-12-14, first ranking. A target is a question about engineering with a device as its anchor, not a device to
reproduce. Scores are judgements of the author, 0 to 3, made before any case study; they order the work and prove
nothing.

| Criterion | 3 means |
|---|---|
| Documentation | A primary source exists and is obtainable: a processor manual, a service manual, a published paper |
| Architecture certainty | The relation of firmware, control processor, audio processor and memory is documented |
| Transfer | The lesson applies to C++ on a desktop and on an embedded board today |
| Verifiable | The lesson can be turned into an experiment of our own with a numeric criterion |
| Provenance | The work needs no firmware content, or only a small image examined privately |

## Ranking

| Rank | Question | Anchors in the archive | Doc. | Arch. | Transfer | Verif. | Prov. | State of evidence |
|---|---|---|---|---|---|---|---|---|
| 1 | What does 24-bit fractional arithmetic with a wide accumulator ask of a filter or a feedback loop: headroom, rounding, saturation, limit cycles? | Access Virus B and C (DSP56300) | 3 | 2 | 3 | 3 | 3 | Architecture documented (secondary). The arithmetic is in the manufacturer's manual, not yet read |
| 2 | How is a reverberator built when the only operations are add, halve, negate and a delay-memory access, 128 times per sample? | Alesis MIDIverb, MIDIFEX | 2 | 3 | 3 | 3 | 2 | Architecture documented (secondary). No primary source identified yet |
| 3 | Which reverberation structures give a dense, stable, controllable decay for a given memory and step budget? | Roland DEP-5 (fixed-program chip); Lexicon units | 3 | 1 | 3 | 3 | 3 | The published literature carries this (L1 to L4, L11), recalled and not yet read. Lexicon hardware: not established |
| 4 | Which fractional-delay method suits a modulated delay: error, response, cost, behaviour in feedback? | Any chorus, flanger or modulated reverb in the list | 3 | 0 | 3 | 3 | 3 | Literature (L5, L11), not yet read. Needs no device |
| 5 | How does a time-domain pitch shifter hide its splices, and what do latency and grain length cost? | Eventide H949, H3000 | 1 | 0 | 3 | 3 | 3 | Hardware remembered only. Depends on finding published descriptions |
| 6 | What does a vendor-specific effects processor with a host-loaded program look like to its programmer? | Ensoniq ES5510 machines, DP/2, DP/4 | 2 | 2 | 2 | 2 | 2 | MAME has a model of the processor, not yet read. DP/2 and DP/4 hardware: not established |
| 7 | How do companded samples and variable-rate playback shape noise and aliasing? | E-mu and Linn drum machines | 1 | 0 | 2 | 3 | 3 | Remembered only |
| 8 | How is frequency modulation done without multipliers? | Yamaha DX7 family | 2 | 0 | 2 | 3 | 3 | Remembered only; a MAME driver exists, not read |

Not ranked, for lack of any source so far: Sony DPS, Yamaha SPX and REV, Digitech, Zoom, Korg effects, Behringer,
Line 6, Nord Modular. They stay candidates. A device moves up when a source establishes its architecture and it
promises something the selected group does not.

## Proposed first group

Four studies that complement one another: two arithmetic regimes, and the two algorithm families the skill lacks
most.

1. **Fractional arithmetic on a general-purpose audio processor** (rank 1). From the manufacturer's manual. No
   firmware is needed.
2. **A reverberator without a multiplier** (rank 2). From the emulator's description and whatever primary document
   can be found. Whether the device's microprogram is examined at all is an [open question](README.md#open-questions).
3. **Reverberation structures under a budget** (rank 3). From the literature, with experiments of our own.
4. **Fractional delay under modulation** (rank 4). From the literature, with experiments of our own.

Pitch shifting (rank 5) follows if published descriptions are found; without them it is abandoned and recorded as
such.

## What these are expected to add to the skill

Proposals, to be confirmed by the research and by the baseline evaluation:

- A fixed-point reference: formats, headroom and guard bits, rounding and its bias, saturation against wraparound,
  limit cycles, coefficient precision, with examples that are compiled and measured.
- Delay and reverberation: a decision between interpolators, modulated delay without discontinuities, comb, allpass
  and feedback-delay-network structures with their stability conditions and memory cost.
- A budget method: steps and memory per algorithm, estimated before building and measured after, with desktop,
  cross-compiled and hardware figures kept apart.
- A harness for the skill's own examples, on the pattern of the kernel suite in `evals/dsp-languages`, and
  corrections of the [candidate defects](baseline-gap.md#candidate-defects-read-not-run) it confirms.
- A short decision guide in `SKILL.md`. No device-by-device material.
