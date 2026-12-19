# Evidence map: what the `vintage-dsp-modeling` skill says, and what stands behind it

2026-12-19. One row for each topic the owner named for the skill. The third column is the label of the strongest
evidence there is; the skill says no more than that. Labels: VERIFIED is reproduced by a program in this repository,
REPORTED is what a source says, INFERRED is argued from evidence, and NONE means no evidence was found.

Two things hold for every row. **No model in this repository is a device's implementation.** The VERIFIED rows were
verified on a synthetic processor (F00) or on a restated model of a documented machine (F01), never on hardware;
no firmware was opened and nothing was measured. And **the general rules behind the numbers are in the `dsp` skill**;
this skill points to them and adds what is specific to a machine.

| Topic | Evidence | Label | Where the skill says it |
|---|---|---|---|
| Fixed-point numerical behaviour | F00: 21 arithmetic vectors and the fixtures around rounding, saturation and the accumulator ([qualification](../firmware-reverse-engineering/qualification.md)). F01: three halving rules, of which the driver's treats even negatives differently from both truncation and flooring ([case study](../firmware-reverse-engineering/f01/case-study.md)). The DSP56300: 24-bit operands and 56-bit accumulators, from an excerpt of the family manual (register, F04). The TMS32010: the overflow mode and its two values, from the User's Guide SPRU013 (register, S20); both settings run on five programmes written for that arithmetic ([record](q2/RESULTS.md)) | VERIFIED on the models; REPORTED for the processors | [machine arithmetic](../../skills/vintage-dsp-modeling/references/machine-arithmetic.md) |
| Accumulator precision | F00: the accumulator's width, its guard bits and a limit applied before rounding change output samples; `firsat` gives −32768 where a wrapping sum gives −15873. F01: a 16-bit accumulator that wraps turns a drive of 30000 into a cycle of 16310 and −27381. PCM 70: a 32-bit microprogram word and 18 three-bit multiply-accumulates a cycle, from the service manual (register, F03) | VERIFIED on the models; REPORTED for the PCM 70 | the same |
| Saturation, truncation and rounding | F00: saturation selected by one bit of a mailbox word; a rounder against a truncator. F01: a one's-complement store is one below a negation; the output converter clamps at ±4095 in the driver's account. The TMS32010: a positive overflow stored shifted by one gives −1 and a negative one 0; rounding is a programme's doing, one added at shift 14 (User's Guide, pages 3-20 and 5-35 to 5-48; [Q-2](q2/RESULTS.md)) | VERIFIED on the models; REPORTED for the converter and the guide | the same |
| Limit cycles and numerical artifacts | F01: the overflow cycle above; 0 and −1 alternating for ever under halving toward minus infinity; a gain that settles at 3999 for an ideal 4000; quantization that begins at the seventh echo of a comb of three quarters ([failure analysis](../firmware-reverse-engineering/f01/failure-analysis.md)). The general rules: `dsp`, [integer loops](../dsp/case-studies.md) | VERIFIED on the models | the same |
| Multiplierless processing | The MIDIverb: no multiplier; each value on the bus is halved and added, so a gain is a sum of halves and a half costs one instruction. Source: the driver, and original programmes on its restated model | INFERRED for the hardware; VERIFIED on the model | the same |
| Quantized coefficients | F01: decay on a grid, −60 dB at 9.97 passes with a half in the loop and at 24.01 with three quarters. PCM 70: the low 24 bits of each control-store word are writable and a slave processor loads them (register, F03) | VERIFIED on the model; REPORTED for the PCM 70 | the same |
| Delay-memory constraints | The MIDIverb: 16,384 words; a delay of any length costs memory and no instruction (model). H3000: bulk memory addressed through registers that increment; PCM 70: position minus offset (primary manuals). Virus: three SRAM parts of about 128 kwords (secondary) | VERIFIED on the model; REPORTED | [architectures](../../skills/vintage-dsp-modeling/references/architectures.md) |
| Historical processor architectures | The earlier [survey](../dsp/architecture-survey.md) of what firmware holds; the register's rows F01 to F06, each with its source and its label | REPORTED throughout | the same |
| Internal sample-rate modeling | The MIDIverb's 23,437.5 Hz, as 6 MHz over 2 cycles and 128 instructions (driver). 160 steps to a 32 kHz frame in the DEP-5's reverb chip (secondary). 128 steps of 230 ns in the PCM 70 (primary). H3000: a 44.1 kHz sample clock and an element's clock given as about 18.6 MHz on one page and 18.35 MHz on another (primary; [record](q3/element.md)). No model was built to test what a rate does | REPORTED; the method is general | [modelling](../../skills/vintage-dsp-modeling/references/modelling.md) |
| Control-rate modulation | H3000: work passes through mailboxes, whose lines are named on pages 36 and 37. PCM 70: a slave processor loads the control store. DP/4+: a new algorithm is loaded when a preset is selected. The MIDIverb: a silence programme while effects are switched. F00: mailbox writes timed by the stimuli, reproduced on the synthetic processor. Q-2: ten rates of one written coefficient, each run apart on the TMS32010 programmes; a filter cannot time a rate, a gain without state can ([record](q2/RESULTS.md)) | VERIFIED on the synthetic processor and on the Q-2 programmes; REPORTED otherwise | the same |
| Converter modeling | The MIDIverb: a 12-bit converter of each kind, 13-bit odd input codes, a clamp at ±4095 (driver). DP/4+: 16-bit converters (primary). No converter model was built | REPORTED | the same |
| Vintage reverberation | F01's original comb programmes and their tails. The devices are reverberators (reported). The general structures: `dsp`, [reverb design](../../skills/dsp/references/reverb-design.md) | VERIFIED on the model; no device's algorithm recovered | [machine arithmetic](../../skills/vintage-dsp-modeling/references/machine-arithmetic.md), for the comb programmes and the decay grid; [architectures](../../skills/vintage-dsp-modeling/references/architectures.md), for delay memory as the main state of a reverberator |
| Vintage modulation and pitch shifting | H3000: one converter is written asynchronously for pitch shifting. DP/4+: zero-crossing detection from 55 to 555 Hz for splice synchronization. The general theory: `dsp`, fractional delay | REPORTED; no model | the same |
| Behavioral identification | F00: a model written from a description alone reproduced 14 of 15 programmes; the fifteenth failed where the description was silent. F01 and the execution-model study: predictions frozen before the run, and what each miss taught | VERIFIED on the synthetic processor | the same, and [qualification](../../skills/vintage-dsp-modeling/references/qualification.md) |
| Objective and perceptual validation | Objective: sample-exact and trace-exact comparison, run in F00 and F01. Perceptual: nothing. No listening test and no perceptual metric was run | VERIFIED for the objective; NONE for the perceptual | the same, and [research agenda](../../skills/vintage-dsp-modeling/references/research-agenda.md) |
| Embedded budgets, emulation overhead, worst case, memory, real time, desktop against embedded | The fixed step counts of three machines are documented. The measurement method is in `dsp`, resource budgets. No emulation of a vintage machine was timed on any hardware, desktop or embedded | REPORTED for the schedules; NONE for the costs | [embedded assessment](../../skills/vintage-dsp-modeling/references/embedded-assessment.md) |
| Qualification of the skill on GLM 5.4 | Q-2: a package and a frozen table on the TMS32010 arithmetic ([record](q2/README.md)), run on 2026-12-19 as twenty-four deterministic experiments with predictions made by hand first: twenty-one held and three failed, each with its cause ([record](q2/RESULTS.md)). Q-3: the H3000 manual's pages on its processing elements read, seven predictions frozen, and the study deferred with its questions on the research agenda ([record](q3/README.md)). No session has run | VERIFIED for each reference against its own vectors and predictions; NONE for any agent | [qualification](../../skills/vintage-dsp-modeling/references/qualification.md) |
| The H3000's processing element | Three TMS32010 elements, each with a PROM pair that fixes its number, kept in step with each other and with the brain processor; input rate 44.1 kHz; a clock of about 18.6 MHz on page 27 and of 18.35 MHz on page 30; three mailboxes of two octal latches; a reset whenever the brain loads a programme (H3000 Service Manual, pages 26, 27, 30, 36 and 37, read from the scan). The instruction cycle is one period of the divided-by-four clock for forty-three instructions and more for seventeen (User's Guide, SPRU013) | REPORTED; predictions frozen, no model; the two clocks disagree | [architectures](../../skills/vintage-dsp-modeling/references/architectures.md) |

## What the skill therefore is

A provenance discipline, a method for building and grading a model, the documented arithmetic of a few machines as
far as models of them were checked, and a procedure for assessing an emulation on a target that has not been
measured. Its [research agenda](../../skills/vintage-dsp-modeling/references/research-agenda.md) lists, topic by
topic, what would turn a REPORTED or a NONE into a VERIFIED.

## What was decided, and when

- 2026-12-18: the owner names GLM 5.4 as the primary development and qualification model of this skill and of
  `firmware-reverse-engineering`. The [proposal](proposal.md) of that date recommended waiting; the owner decided
  otherwise on 2026-12-19 and asked for the skill, with the topics above and the rule that no reference carries
  speculative material.
- 2026-12-19: the skill is written, in a session on GLM 5.4. It has not been qualified on any model: no
  independent evaluation session has been run. The three prepared sessions are blocked on an owner action, recorded
  in the research [report](../firmware-reverse-engineering/report.md).
- 2026-12-19, later: the owner's fourth checkpoint. Evaluation sessions run through the GLM desktop application,
  one after another; Q-2 and Q-3 proceed; five achievements are to be kept apart, tool qualification, numerical
  model qualification, agent qualification, hardware fidelity and perceptual validation; guidance is written for
  two projects; and a future firmware study has limits that are not authorization. The skill's
  [qualification](../../skills/vintage-dsp-modeling/references/qualification.md) and
  [application](../../skills/vintage-dsp-modeling/references/application.md) references carry each.
- 2026-12-19, closing phase: the owner ends the development phase. Q-2's deterministic experiments are run, each
  reading of an open choice apart; three predictions of twenty-four fail and are recorded. One bounded search finds
  the TMS32010's User's Guide, which settles what the datasheet left open, and the manual's missing pages on the
  H3000's elements and mailboxes, which do not settle which of two clocks an element runs at; Q-3 is deferred. The
  tool guidance is rewritten against the guide. Unresolved questions go to the research agenda as a backlog.

## The two projects the owner named

- **EPROM**, an experimental programmable pedal for the Electro-Smith Seed3 kit, discussed elsewhere: no product
  code is in this repository. What the skill offers is the [embedded assessment](../../skills/vintage-dsp-modeling/references/embedded-assessment.md):
  what to count, what to measure on the target, and what may be said before a measurement exists. The Daisy Seed
  will be a qualification platform when there is something to run on it.
- **Furman modeling.** By the documents read on 2026-12-18 ([proposal](proposal.md), section 5), the Furman PQ-3 is
  an analogue equaliser with no digital processing. The skill has nothing to say about its circuit; what transfers
  is the method, if its emulation is ever implemented in fixed point or assessed on a target.
- 2026-12-19: at the owner's request, [guidance](../../skills/vintage-dsp-modeling/references/application.md) was
  written for applying the skill to both. Nothing of either is implemented or measured, and the recommendation to
  keep the Furman project where it is stands.
