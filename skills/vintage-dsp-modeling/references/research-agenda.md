# Research agenda

The topics on which the evidence is REPORTED or NONE, and what would turn each into a VERIFIED statement. Nothing in
this file is in a model. A topic is added to the other references only when a source or an experiment supports it.
The four H3000 rows are the backlog of Q-3, which was deferred in the closing phase; its frozen predictions and the
record of what was found are in the research record, under `evals/vintage-dsp-modeling/q3`.

Labels: VERIFIED is reproduced by a program on a model in the research record, never on hardware; REPORTED is what a
named source says; NONE means no evidence was found.

| Topic | What is known | What would verify it | Needs |
|---|---|---|---|
| Arithmetic of the TMS32010 family (Eventide H3000) | REPORTED from the User's Guide: the overflow mode and its two values, the output shifter's shifts, rounding as a programme's doing. VERIFIED on a model for five programmes that are no device's. Which setting the H3000's own programmes use is not known: they were not read | The device's programmes read under authorization, or a unit driven past the accumulator's range and compared with a model | Authorization for an image, or a unit |
| The H3000 element's clock | REPORTED twice, and the two disagree: about 18.6 MHz on page 27 of the service manual, 18.35 MHz on page 30. On one a programme of 105 cycles fits a 44.1 kHz sample, on the other it does not | A note on the schematic, the crystal's marking, or a measurement on a unit | The unit, or its schematic |
| How a programme and a parameter reach an H3000 element | REPORTED: the mailboxes and every read and write line, and a reset whenever the Brain loads a programme. The handshake between a write and the element's next sample, and the order of a load, are not stated on the pages read | The Brain's programme, or a page that states the handshake, built into a model with frozen predictions | An image, with authorization; or a further page |
| The H3000's sample schedule | REPORTED: three elements that must run on the same clock cycle, and a 44.1 kHz sample clock. Which element processes which sample: not read | A programme of one element, or a page that assigns the work | As above |
| Arithmetic of the DSP56300 family (Access Virus) | REPORTED: 24-bit operands, 56-bit accumulators, separate address generation for X and Y, from an excerpt | The rest of the family manual: rounding, saturation and limiting, with vectors | The full manual; a DSP56300 study approved |
| The Ensoniq ES5510 | REPORTED: the instruction as an emulator's recent decoder describes it | The manufacturer's documentation, and a decoder written from it and qualified on original vectors | A document. None is in the record |
| The MIDIverb's halving rule | VERIFIED on the model for three rules. Which one the hardware has is unknown | The device's microcode read under the driver, or a measurement of a unit | Authorization for the image, or a unit |
| The MIDIverb's instruction pipeline | Two accounts, one machine under an exact re-encoding. The driver's author says the hardware delays the instruction and its address | The two videos the driver is based on; a manual; the device's microcode | The videos; authorization |
| Whether the MIDIverb's accumulator saturates | Unknown for the hardware. The driver's wraps and clamps at the converter | A schematic, or a measurement of an overdriven unit | A manual; a unit |
| Converter codes of a real unit | REPORTED: 13-bit odd input codes and a clamp at ±4095, in the driver | A recording of tones that produce the awkward codes, compared with a model | A unit, an audio interface, a written protocol |
| What a rate does to a model | REPORTED for three machines' rates; NONE for the effect | One machine modelled at its own rate and at a host's rate, the outputs compared | An original experiment; nothing to acquire |
| Control-rate behaviour of a documented machine | REPORTED for four machines; VERIFIED on the synthetic processor, and on the TMS32010 programmes for ten rates of one written coefficient, none of them a machine's | The H3000 manual's mailbox timing, or the PCM 70's control-store timing, built into a model with frozen predictions | Documentation, or an image with authorization |
| Pitch shifting and modulation | REPORTED: one converter written asynchronously in the H3000; zero-crossing detection from 55 to 555 Hz in the DP/4+ | A model of a documented splice method, with frozen predictions | Documents: manuals, patents. A programme needs authorization |
| A device's own coefficients | NONE in this repository, by rule | A model run with a preset's stored words against ideal coefficients, reported as an aggregate | Authorization. No coefficient is published |
| A device's reverberation programme | VERIFIED only for original comb programmes on the MIDIverb model | A recovered programme run as the machine runs it | Authorization |
| Perceptual validation | NONE | A listening test with a written protocol, or a metric shown to agree with listeners | Listeners; a unit or a reference |
| Cost of an emulation on a target | NONE | The first measurement on the Daisy Seed, recorded as the embedded assessment asks | The Seed3 kit and a programme to run |

## Statements not to use

The research record's survey of architectures holds a list of statements from memory that were not checked against any
source: processor families of several devices, and the arithmetic of two general-purpose families. None is used in this
skill, and none is to be until a primary source is recorded for it. A statement remembered is not a finding.

## What was tried and left open

- **Summing several combs on the MIDIverb model.** Awkward, because every store changes the accumulator. What it
  costs in instructions was not established.
- **An all-pass on that machine.** Not built.
- **A structure with several branches on the MIDIverb model.** Not built.
- **The minimum cost of a construction.** The instruction counts in [machine arithmetic](machine-arithmetic.md) are
  what the research's programmes used, not a minimum.

## What is outside the skill

Pitch shifting, fractional delay, modulation, multirate processing, graph scheduling, converter and dither behaviour
and instruction-level optimization were named as unsupported in the proposal of 2026-12-18. For four of them this
skill now has what documents report and no model: pitch shifting and modulation, converters and rates. For graph
scheduling, dither and instruction-level optimization no evidence was sought. They are in no model.
