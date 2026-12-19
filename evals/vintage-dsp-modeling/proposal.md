# Proposal: a `vintage-dsp-modeling` skill

A proposal for the owner, 2026-12-18. No such skill exists yet: nothing under `skills/` has been created or changed for it. It is asked for by the owner's decision that `firmware-reverse-engineering` and "the forthcoming `vintage-dsp-modeling` skill" target GLM 5.4 as their primary development and qualification model.

Labels are the research's: VERIFIED is reproduced by a program in this repository; INFERRED is argued from evidence; REPORTED is what a source says.

**Status, 2026-12-19.** The owner decided on 2026-12-19 to create the skill, with its topics and the rule that no reference carries speculative material, without waiting for step 1 of section 6. It is written: `skills/vintage-dsp-modeling`, in a session on GLM 5.4. What it says for each topic, and the evidence and label behind it, is in [evidence-map.md](evidence-map.md). Sections 6 to 8 below are as written on 2026-12-18: the skill was not preceded by Q-2, and it has not been qualified on any model.

## 1. What it would be for

A skill for **modelling digital signal processing as a vintage machine implemented it**, and for saying exactly how much of the machine each part of the model reproduces.

The two studies of this initiative leave a gap between two existing skills. `firmware-reverse-engineering` recovers what a programme computes and stops at "transferable engineering knowledge". `dsp` designs and implements signal processing, mostly without a device in view. Between them is the work of building a model of a particular device's processing from evidence, which is neither: an integer-exact emulation of a recovered algorithm, a fixed-point filter whose coefficients are the device's own quantised table, a control path that moves once every sixteen samples.

Three things would be in it, and nothing else:

1. **A provenance level for every element of a model.** The same labels at every level:
   - **EXACT**: reproduces the device's arithmetic step for step, from its recovered programme and arithmetic rules. Checked sample for sample.
   - **DERIVED**: built from documentation (a service manual, a patent, an application note) without the programme. Checked against frozen predictions, and against the device's output only if output exists.
   - **APPROXIMATED**: fitted to measurements or to literature. Checked within frozen tolerances.
   A model is named by its lowest level. An approximation is never presented as the device's implementation.
2. **The arithmetic of those machines, where there is evidence for it.** Each statement carries its source. What the research supports today is narrow: [dsp-opportunities.md](../firmware-reverse-engineering/dsp-opportunities.md).
3. **How a model is verified.** Expectations frozen before the model is written; deterministic comparison; an independent session on the target model.

## 2. Boundaries

| Neighbouring skill | It does | `vintage-dsp-modeling` would not |
|---|---|---|
| `firmware-reverse-engineering` | acquires, under authorization, and reads firmware; recovers the programme | read firmware, or extract code and tables. It takes a description as its input |
| `dsp` | designs and implements processing in general | restate general DSP. It takes its fixed-point rules from there and adds what is specific to a machine |
| `circuit-to-dsp` | turns a validated analogue circuit reference into a realtime model and proves it matches | model analogue circuits |
| `spice-circuit-modeling` | builds, qualifies and freezes circuit references | build references |
| `guitar-dsp` | guitar-specific processing and neural amp models | train models |

Also outside it, as throughout this initiative: bypassing protection, and reproducing or redistributing proprietary code, coefficients or samples. A model is an independently authored implementation of a behaviour.

## 3. What the evidence supports, and what it does not

**Supported (VERIFIED, on synthetic or restated machines only):**

- A model written from a description alone reproduced fourteen of fifteen runnable programmes sample for sample, where every rounding step was specified (F00's prediction check). Where the description left out a mode change, the model failed, and the check showed it.
- The accumulator's width, its guard bits, and whether it limits or wraps change output samples; so does the order of a limit and a rounding (F00; and the second freeze's vectors, [qualification.md](../firmware-reverse-engineering/qualification.md)).
- In an integer loop, the tail ends when the amplitude is one step; an overflow inside a loop can hold a cycle; a limit applied before rounding can wrap (F01, frozen criteria that held).

**Inferred (INFERRED, from one secondary source on a restated model):** shift-built gains give decay in coarse steps; delay length costs memory and never instructions; the rounding rule inside a loop decides whether a tail ends. Whether any hardware behaves so is unknown.

**Not supported:** pitch shifting, fractional delay, modulation, multirate processing, graph scheduling, converter and dither behaviour, instruction-level optimisation. No firmware was opened, no hardware was measured, and no model in this repository is a device's implementation.

So the skill, if begun now, would be small and honest: a provenance discipline with three labels, a verification method, and about half a page of arithmetic that is mostly already in the `dsp` skill.

## 4. Qualification strategy

The method is the one fixed for GLM 5.4 in [the runbook](../firmware-reverse-engineering/independent/RUNBOOK.md) and in the firmware skill's qualification reference: tasks, reference solutions and criteria frozen before evaluation; deterministic verification; independent evaluations in fresh, isolated sessions of the target model; every session recorded; Claude not used; no adaptation to other model families.

A modelling skill is tested differently from a reverse-engineering one: its input is a description, not an image.

| Step | Task given | What proves it | Needs |
|---|---|---|---|
| Q-1 | Given a programme's description and its arithmetic rules, write a model | Frozen outputs, sample for sample, on stimuli the model never saw | Nothing new: the independent package's X-5 is this task, and its criteria B-4 are its within-session form |
| Q-2 | Given a machine's arithmetic and a programme written for it, say which rounding, overflow and control-rate choices change the output, and by how much | A table of differences frozen beforehand; each later confirmed or corrected with its cause | The second freeze's vectors, committed; their use in a modelling task is not built |
| Q-3 | Given a service manual's description of a processing element (the H3000, whose manual is in the private records), derive a model | Predictions written by hand and committed before any model runs | Documentation only; no binary |
| Q-4 | Given recovered microcode (the MIDIverb), replace the restated model's assumptions with the programme's own | The restated model's behaviours confirmed or corrected | A binary study, which needs its own authorization |
| Q-5 | Given measurements of a real unit, grade a model EXACT, DERIVED or APPROXIMATED | Agreement within tolerances frozen before the model is fitted | Hardware, and a unit |

Q-1 exists. Q-2 is one day's work on what is already committed. Q-3 to Q-5 each need a decision of the owner and, for Q-4 and Q-5, something this initiative does not have.

For every step: the pass rule and the criteria are written and committed first; sessions are repeated, each scored on its own; a model that fails its criterion is a finding, and the criterion is not moved.

## 5. The Furman project

**What I take it to be.** The only project of that name in the workspace is `paranoid/furman-pq3`. I read its `README.md` and `docs/model-provenance.md` in full and the first rows of its assumptions register on 2026-12-18. I changed nothing there. If another project is meant, this section does not apply.

**What it is (REPORTED, from those documents).** A component-level ngspice reconstruction of the Furman PQ-3 parametric equaliser, a 1977–1982 analogue design: LF353 and RC4558 operational amplifiers, resistor-capacitor bands, signal diodes. It is kept as an electrical oracle "for a future DSP emulation". Every component value carries a provenance tag. No unit has been measured; the project says so in its first screen.

**Applicability: none to the device, and a little to the method.**

- The PQ-3 has no firmware, no microcode, no coefficients and no digital arithmetic. A skill that models vintage *digital* processing has nothing to contribute to its reconstruction, to its device models or to its uncertainty register. Applying it there would invite exactly the confusion its first rule forbids: a DSP emulation presented as the device.
- For the emulation the project intends, the skills that apply already exist: `spice-circuit-modeling` for the oracle and `circuit-to-dsp` for the model. The project's own practice (a direction of truth, hash manifests, golden data with byte-identical regeneration, a validation matrix that keeps its FAIL rows) is further along than what this initiative would bring it.
- Two things could transfer, and both are modest:
  1. **An independent session on the emulation.** Give a fresh, isolated GLM 5.4 session the oracle's documentation and frozen golden stimuli, have it write the emulation, and score the model on held-out golden stimuli it never saw. That is the runbook's method with another input. It would test an agent-written emulation for independence, not the oracle.
  2. **Fixed-point rules, if the emulation is implemented in fixed point.** The findings with evidence (sum wide and saturate once; a limit applied before rounding can wrap; rounding against truncation in recirculating structures) apply to any fixed-point recursive filter. They are general DSP engineering and live in the `dsp` skill; they would belong to the PQ-3 emulation only if it is built in fixed point, which the documents I read do not say.

**Recommendation.** Keep the Furman project where it is. Do not route it through `vintage-dsp-modeling`. If an independent session on the emulation is wanted, it can be run from the runbook as written, and I would help set it up.

## 6. Order, if the owner wants the skill

1. Q-2 on the committed vectors: a modelling task and its frozen table. This decides whether there is a skill to write, before anything is written.
2. A short `SKILL.md` with the three provenance levels, the boundaries of section 2 and the verification of section 4. No arithmetic of its own: it points to `dsp` for that.
3. Q-3 from the H3000 manual, under the same freeze discipline as F01.
4. Nothing further without a binary study (Q-4) or a measurement (Q-5), each with its own authorization.

## 7. Decisions asked of the owner

1. **Begin, or wait.** Begin with step 1 of section 6, or wait until a documented study (Q-3) has produced evidence of its own. I would wait for step 1's result before committing to a name and a directory.
2. **The Furman project.** Confirm that `paranoid/furman-pq3` is the project meant, and whether an independent session on its emulation is wanted.
3. **Evaluation sessions.** Three sessions on the existing package draw on the owner's plan. They are prepared and not launched.

## 8. What is not claimed

- That the skill exists, or that any file of it has been written.
- That any model in this repository is a device's implementation, or that any real processor's arithmetic has been reproduced.
- That the arithmetic in section 3 is complete, or new: most of it is in the `dsp` skill already.
- That GLM 5.4 has been qualified on any of it: no independent session has been run.
- Anything about the Furman PQ-3 beyond what its own documents say, which this session did not check.
