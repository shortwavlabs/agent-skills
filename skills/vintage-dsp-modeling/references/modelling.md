# Modeling

How a model of a vintage digital machine is built, graded and named. Each point comes from the research record's
studies and from documents. Where no experiment was run, it says so.

Labels: VERIFIED is reproduced by a program on a model in the research record, never on hardware; REPORTED is what a
named source says; NONE means no evidence was found.

## Inputs, and what each can support

| Input | A model built from it can be | What it needs first |
|---|---|---|
| A description of a recovered programme with its arithmetic rules, from `firmware-reverse-engineering` | EXACT | The decoder qualified on original vectors; the execution model settled, or its alternatives shown to be one machine; the arithmetic rules recovered and not assumed |
| A service manual, a patent, an application note | DERIVED | The page for every statement, and a list of every choice the document leaves open |
| Measurements of a unit | APPROXIMATED; DERIVED where the documents fix the structure | Tolerances frozen before the fitting; the unit, the recording chain and the stimuli recorded |

A model cannot be more exact than its input. The one documented machine in the research record, the MIDIverb, was
modelled from an emulator's driver: a secondary source. That model is DERIVED.

## Predictions before the model

- **A description with every rounding step specified is enough to reproduce a programme.** A model written from a
  description alone, by a procedure that never touched the emulator, reproduced fourteen of fifteen programmes of the
  synthetic processor sample for sample. VERIFIED.
- **Where the description is silent, the model fails there.** The fifteenth programme differed by up to 16895 once a
  parameter write was pending: the description did not say that a control task selects saturation of the accumulator.
  The model was exact on 352 samples across five stimuli, then differed at the first control tick after the write.
  VERIFIED.
- **Frozen predictions find errors that a passing table hides.** The MIDIverb model's criteria were worked out by
  hand and committed before the model had ever been run. The first run missed 46 of 86: one instruction had been
  misread, and every programme built on it had an unintended extra tap. The second missed 29 and the third 24. The
  24 stayed as the result; each was accounted for afterwards by a rule, labelled as derived after the fact.
  VERIFIED.
- **Predictions can be written for accounts that compete.** Five models of the MIDIverb's instruction pipeline were
  given frozen predictions on original programmes before any ran. Six programmes separated the five. In a further 36
  predictions, 13 missed, each accounted for by its cause. VERIFIED.

What to do:

1. For each stimulus, write the expected output by hand: the first samples, the last, and the ones where the
   arithmetic rounds or overflows.
2. Add stimuli meant to separate competing accounts of the machine, and write what each account predicts.
3. Commit predictions, criteria and stimuli before the model runs.
4. Keep the misses in the record. Correct a criterion only by a dated amendment that says why; do not edit it to
   meet a result.

## The machine's rate

| Machine | Rate, as documented | Source |
|---|---|---|
| Alesis MIDIverb | 6 MHz clock, two cycles per instruction, 128 instructions per sample: 23,437.5 samples per second | The MAME driver. REPORTED |
| Lexicon PCM 70 | 128 microprogram steps of 230 ns in the high-speed processor | The service manual. REPORTED |
| Roland DEP-5 | 160 steps per 32 kHz frame in the reverb processor | Secondary. REPORTED |
| Eventide H3000 | A 44.1 kHz sample clock. An element's clock divided by four is its instruction cycle: about 18.6 MHz on page 27 of the service manual, 18.35 MHz on page 30. On one, 105 cycles fit a sample; on the other, 104 | The service manual, and the TMS32010's User's Guide for the cycle. REPORTED; the two clocks disagree |

A model runs at the machine's own rate. Moving between that rate and the host's is resampling in general, which the
`dsp` skill covers. **No experiment tested what a rate does to a model's output.** The rates are REPORTED; the effect
of modelling at one, NONE.

## Converters

- **The MIDIverb, as the driver describes it.** Conversion in each direction is done by a 12-bit converter with a
  successive-approximation register. The driver quantizes an input to 12 bits, doubles it and sets the least
  significant bit, so the processor receives 13-bit odd codes. The output has one extra bit beyond the 12, which the
  hardware is said to add by injecting current into the converter that follows the digital-to-analogue converter; and
  saturation logic that sets the output to its maximum or minimum on an overflow, which the driver clamps at ±4095.
  REPORTED.
- **The Ensoniq DP/4+** has 16-bit converters. The reference manual, primary. REPORTED.
- **Around the MIDIverb's converters**, the driver describes analogue filters: a high-pass at each input, low-pass
  filters before and after conversion, of which the author notes that one stage is an approximation of the circuit.
  REPORTED.

A model of the digital machine does not include the analogue filters unless it is chosen to. **No converter model was
built.** A model that includes converters puts them where the device has them and keeps their codes as integers: odd
codes for the MIDIverb's input, a clamp at its output. A test of such a model needs stimuli that produce the awkward
codes: full scale, one below it, an odd value, a negative value.

## Control rate

A vintage machine moves its parameters on a schedule of its own, and a model that applies them at the audio rate is a
different machine.

- **Documented.** The H3000's processing elements pass work through mailboxes. The PCM 70's slave processor loads its
  control store. The DP/4+ loads a new algorithm into its chips when a preset is selected. The MIDIverb runs a silence
  programme while effects are switched. REPORTED.
- **On the synthetic processor.** Control tasks run every so many frames: every eighth in one programme, every
  sixteenth in two others. The control period and phase were read from the traces of stimuli without a mailbox write,
  and a 160-frame stimulus with two mailbox writes was then predicted exactly. VERIFIED.
- **On the TMS32010 programmes, each rate apart.** A coefficient written in one sample was applied at ten rates:
  in that sample, one, two and three samples later, and at the next multiple of 2 to 128 samples. A one-pole filter
  gave the same count of differing samples for every rate but the first, because its state carries a difference past
  the change: it cannot time a control rate. A gain without state gave the exact samples on which the old coefficient
  was in use. Three programmes with no parameter were the same under every rate. VERIFIED. None of the rates is a
  machine's: no document read states the H3000's.

What to do: find where the document or the description says a parameter reaches the signal path, and at what rate.
Model that path, not a continuous one. Where the source does not show a mode changing, the model can be exact only
until a change is pending, and the record says so.

## Comparing a model with its reference

1. **Sample for sample, on stimuli the model never saw.** `scripts/grade.py` compares two files of samples and
   reports every difference. Align the two before grading and record how.
2. **Traces, where the machine's state matters.** On the synthetic processor, instructions per frame, the frames in
   which a control task runs, and the complete traces of three programmes were compared, not only the audio.
3. **A second implementation.** One that shares no code with the model, so that a common mistake cannot pass.
4. **The device, only where a recording exists.** None does in the research record: no model was compared with a
   device.
5. **A tolerance, fixed before the comparison.** Where exactness is not the claim, the tolerance and its reason are
   written first, and the largest difference is reported wherever it falls.

## Naming a model

- List the elements of the model: structure, coefficients, arithmetic, rate, converters, control path.
- Give each its level: EXACT, DERIVED or APPROXIMATED.
- Name the model by its lowest. Say what was not checked, and against what it was compared.

An approximation is never presented as the device's implementation. A model that was not compared with a device has
not been shown to sound like one.

## Perceptual validation

**None.** No listening test was run, and no perceptual metric was computed. A model's sound is not claimed anywhere
in this skill; what is claimed is sample equality with a reference, or a measured error.

What would count:

- A listening test with a written protocol: the stimuli, who listened and how they were chosen, the task, the number
  of trials, the result with its confidence.
- A metric shown to agree with listeners for the kind of difference expected. An error or spectral metric is a
  measurement method; the `dsp-engineer` skill has those. A metric that has not been checked against listeners is
  not evidence of what is heard.

Until one of the two exists, a difference between a model and its reference is reported as a number of samples and a
size, not as audible or inaudible.

## Two projects

Two projects outside this research, the Furman modeling project and EPROM on the Daisy Seed, have
[guidance of their own](application.md): what transfers to each, and that nothing of either is implemented or
measured.

## How far this goes

- Two machines: one synthetic processor, described completely, and the MIDIverb, described by a secondary source; and
  the arithmetic of a third, the TMS32010, described by its User's Guide and run on five programmes that are no
  device's.
- No pitch shifting, modulation, fractional delay or multirate structure was modelled. The documents report that the
  H3000 writes one converter asynchronously for pitch shifting and that the DP/4+ gives a chip to zero-crossing
  detection for splice synchronization, 55 to 555 Hz. What either does to a signal is not modelled here; the general
  theory is in the `dsp` skill.
- No device recording, no hardware measurement, no listener.
