---
name: vintage-dsp-modeling
description: Modeling digital signal processing as a vintage machine implemented it, with a provenance level for every part of a model (EXACT from a recovered programme, DERIVED from documentation, APPROXIMATED from measurement). Covers the numerical behaviour of fixed-point vintage machines where documented and checked on models (word lengths, accumulators, saturation, truncation, rounding, limit cycles, multiplierless gains, quantized coefficients, delay memory), their documented architectures, internal sample rates and control rates, converter models, models built from predictions frozen in advance, sample-for-sample objective validation, and how to assess an emulation's budget on an embedded target before anything is measured. Use when emulating a vintage digital reverb, effect, delay or pitch shifter from a description, service manual or recovered programme, when grading such a model, or when budgeting one for a target; not for reading firmware, for general DSP design, or for analog circuits.
---

# Vintage DSP Modeling

Model digital signal processing as a vintage machine implemented it, and say for every part of the model how much of
the machine it reproduces. An approximation is never presented as a device's implementation.

## Standing of this skill

Written on 2026-12-19 in a session on GLM 5.4, the model named for its development and qualification. **It has not
been qualified on any model**: no independent evaluation session has been run. Its deterministic experiments have
been run: [qualification](references/qualification.md) keeps the two apart.

**No model is a device's implementation.** No firmware was opened and nothing was measured on hardware. Each
statement in the references carries an evidence label:

| Label | Class, as `research-provenance` names it | Means |
|---|---|---|
| VERIFIED | measured | Reproduced by a program on a model in the research record: a restated model of one documented machine, the Alesis MIDIverb; a synthetic processor; five programmes written for the TMS32010's arithmetic. Never on a device |
| REPORTED | documented | What a named source says, and the page was read: a service manual, a reference manual, an emulator's driver. In the provenance skill's terms it is documented and checked; the source may still be wrong |
| INFERRED | inferred | Argued from evidence |
| NONE | unknown | No evidence was found. The topic is on the [research agenda](references/research-agenda.md) and in no model |

The topic-by-topic record of the evidence is `evals/vintage-dsp-modeling/evidence-map.md` in the research
repository. Nothing here was judged by ear and nothing was measured on a target.

## When to use it, and when another skill

Use it to:

- build a model of a vintage digital device from a description handed over by `firmware-reverse-engineering`, from a
  service manual, or from measurements;
- decide which of a machine's behaviours to reproduce: word length, accumulator, rounding, overflow, internal
  sample rate, converters, the rate at which controls move;
- grade a model against a reference implementation or a recording, and name it;
- count what an emulation costs on a target, and say what may be claimed before a measurement exists.

| Skill | Does | Does not |
|---|---|---|
| `firmware-reverse-engineering` | Identifies the processor, reads authorized binaries, establishes instruction semantics, emulates, and hands over a description with its evidence | Build a DSP model or validate its sound |
| `vintage-dsp-modeling` (this one) | Turns a description or a document into a model with a provenance level; the numerical behaviour of documented machines as far as models of them were checked; objective validation; assessing an emulation on a target | Open an image; restate general DSP |
| `dsp` | General algorithms, mathematics, implementation and optimization: filter design, the rules of fixed-point arithmetic, integer loops, fractional delay, reverberator design, resource budgets | Say what a particular device does |

Analog circuits and bucket-brigade delays belong to `circuit-to-dsp`, `spice-circuit-modeling` and `bbd-modeling`;
the method of measurement to `dsp-engineer`.

## How to work

1. **Fix the input and its standing.** A description of a recovered programme, a document, or measurements. Write
   which, with its revision and page. A model cannot be more exact than its input.
2. **Write the expectations before the model.** Predictions worked out by hand, with their criteria and stimuli,
   committed before any model runs. Keep held-out stimuli that the model never sees.
3. **Build at the machine's level.** Its internal sample rate, word lengths, accumulator, rounding, overflow,
   converters and control rate, each as documented or recovered. Where the source is silent, say so, and run each
   plausible reading apart instead of choosing one and calling it the machine: report what each changes. On the
   TMS32010 the two settings of the overflow mode and ten rates of one written coefficient were run that way, and
   each changed some programmes and left others alone.
4. **Grade against something independent.** Sample for sample against an implementation the model does not share
   code with, on the frozen stimuli; against the device only where a recording exists. Report every miss with its
   cause. A criterion is not moved to meet a result.
5. **Name the model by its lowest level and say what was not checked.**

Two findings from the research stand behind steps 2 and 3. A model written from a description reproduced fourteen of
fifteen programmes sample for sample, and failed on the fifteenth where the description was silent about a mode
change. A first run that missed 46 of 86 frozen predictions found a misread instruction in a few seconds; the
passing runs that followed were worth less. [Modeling](references/modelling.md) has both.

## Provenance levels

Every element of a model carries one of three levels, and the model is named by its lowest.

| Level | The element | Checked |
|---|---|---|
| EXACT | The device's own programme or table, run under its arithmetic rules, step for step | Sample for sample against what was recovered, with the decoder and the execution model qualified first |
| DERIVED | Built from a document, without the programme: a service manual, a patent, an application note | Against frozen predictions; against the device's output only where one exists |
| APPROXIMATED | Fitted to measurements or to literature | Within tolerances frozen before the fitting |

No model in the research record is EXACT: none was built from a recovered programme.

## References

| Read | When |
|---|---|
| [Machine arithmetic](references/machine-arithmetic.md) | Choosing word lengths, accumulator behaviour, rounding, gains and coefficients for the model of a fixed-point machine |
| [Architectures](references/architectures.md) | What a documented machine's schedule, memory and control path were; what an emulator's description is worth |
| [Modeling](references/modelling.md) | Building and grading a model: rates, converters, control, comparison, naming |
| [Embedded assessment](references/embedded-assessment.md) | Counting and measuring an emulation on a target; what a desktop run can and cannot establish |
| [Applying the skill](references/application.md) | Guidance for the Furman project's emulation and for EPROM on the Daisy Seed: what transfers, and what is not claimed |
| [Qualification](references/qualification.md) | What has and has not been tested of this skill, and of GLM 5.4 on it; how a modelling task is scored |
| [Research agenda](references/research-agenda.md) | What evidence would turn a reported or a missing topic into a verified one |

`python3 scripts/grade.py reference model` compares two sample files, sample for sample or within a tolerance fixed
beforehand, and reports every difference; `--self-test` checks the comparison.

Coordinate with the installed `research-provenance`, `resource-budgeting`, `development-coordination` and
`workspace-housekeeping` skills: keep the source, run and decision records they ask for. If they are unavailable,
keep equivalent records; do not infer permission from this skill. A device's programme, coefficients and samples
are not reproduced or redistributed here: a model is an independently authored implementation of a behaviour.
