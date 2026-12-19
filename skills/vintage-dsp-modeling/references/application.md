# Applying the skill: two projects

Guidance for two projects outside this research, written on 2026-12-19 at the owner's request. **Nothing of either is
implemented here, nothing of either was measured, and nothing below is a specification of either.** Each takes what
this skill has been shown to support and no more: [qualification](qualification.md) says what has and has not been
tested. The achievements are kept apart there, and are kept apart here: no row of this file moves a model of
either project past DERIVED, and none of them is hardware fidelity or perceptual validation.

## The Furman modeling project

**What it is taken to be.** `paranoid/furman-pq3`, the only project of that name in the workspace: a component-level
ngspice reconstruction of the Furman PQ-3 parametric equaliser, a 1977–1982 analog design. It is kept as an
electrical oracle for a future DSP emulation, and every component value carries a provenance tag. That is REPORTED
from the project's own documents, read on 2026-12-18 and not since. No unit has been measured; the project says so
in its first screen. If another project is meant, this section does not apply.

**What the skill does not do for it.** The PQ-3 has no firmware, no microcode, no coefficients and no digital
arithmetic. Nothing in [machine arithmetic](machine-arithmetic.md) or [architectures](architectures.md) describes
anything in it, and `libasm`'s TMS32010 decoder has no bearing on it. Its reconstruction stays where it is, with
`spice-circuit-modeling` for the oracle and `circuit-to-dsp` for the model, as the research record's proposal
(`evals/vintage-dsp-modeling/proposal.md`) recommended on 2026-12-18. The recommendation is unchanged: the project is not routed through this skill.

**Where its method does apply: in assessing the emulation, when one is written.** In this order, and each written
down before the next:

1. **Freeze the reference first.** The oracle's output for named stimuli, with the simulator's version, its
   integration settings and the netlist's digest. An emulation is never tuned against a reference that is still
   being made.
2. **Predict before implementing.** Write, by hand, where the emulation is expected to leave the oracle and by how
   much: the diodes' nonlinearity, the amplifiers' slew rate, the step between the simulator's time and the audio
   rate, the aliasing a rate change lets in. Commit the predictions with the stimuli.
3. **Fix the tolerance and the alignment, with reasons.** An analog oracle and its digital emulation are not equal
   sample for sample. [grade.py](../scripts/grade.py) compares two files exactly, or within an absolute tolerance per
   sample that is fixed beforehand; align the two first and record how. A tolerance chosen after the comparison is
   not a tolerance.
4. **Grade on stimuli the emulation never saw.** Hold some golden stimuli out of the development of the emulation,
   as the runbook holds stimuli out of an analyst's session. Report how many samples differ, the first and the
   largest.
5. **Name what resulted.** An emulation fitted to a simulator's output is APPROXIMATED, from a model of the circuit.
   It is DERIVED from the schematic at best. It is not the unit, and nothing about how it sounds follows.

**If a session is given the work.** A fresh session can be given the oracle's documentation and frozen stimuli and
asked to write the emulation, and scored on held-out stimuli it never saw: the runbook's method with another input,
`evals/firmware-reverse-engineering/independent/RUNBOOK.md`. It would test an agent-written emulation. It would not
test the oracle, and if the session is on GLM 5.4 the correlated error of [qualification](qualification.md) applies
to it as to anything else.

**If the emulation is built in fixed point.** The findings with evidence, that a sum is made wide and saturated once,
that a limit applied before rounding can wrap, that rounding against truncation changes a recirculating structure,
are in the `dsp` skill and apply to any fixed-point recursive filter. A fixed-point emulation graded against a
floating-point oracle is compared within a tolerance fixed first.

**What would raise the claim.** A measurement of a real PQ-3, under a written protocol, compared with the oracle
first and with the emulation second: that is Q-5's step in [qualification](qualification.md), and needs a unit. A
listening test for anything about how it sounds. Neither is in hand.

## EPROM on the Daisy Seed

**What it is.** An experimental programmable pedal for the Electro-Smith Seed3 kit, discussed outside the research
repository. The Daisy Seed is to be its platform. **No hardware claim is made:** nothing has been measured on a
Daisy Seed, and this skill states no specification of one. Its clock, its memory and its audio block size are read
from its documentation when a budget is first drawn.

**What can be prepared before any hardware is connected.** The [embedded assessment](embedded-assessment.md) has
each in full:

1. The integer reference model of the machine emulated, with frozen vectors, graded with [grade.py](../scripts/grade.py).
2. The counting sheet: steps per sample, memory accesses, the machine's state, its programme store.
3. The list of measurements to make on the target, each with its stimulus: arithmetic on the frozen vectors, then
   timing per class of instruction, worst case over many blocks, memory from the linker map, missed deadlines.
4. The record of what to write down with every figure: hardware and revision, clock, compiler, flags, block size,
   rates, programmes, stimuli, the least, a typical and the largest time.

**What the target can be asked, and when.** The same frozen vectors as the desktop, compared bit for bit: that is
the first test on the hardware, and the claim is tested, not assumed. After it, timing, memory and deadlines, each
as a measurement on the named hardware. A figure from a desktop is reported as a desktop figure and converted to
nothing.

**What this research adds to it.** The MIDIverb's counting sheet, from its documented schedule, is one worked
example of section 2 of the embedded assessment. The TMS32010's User's Guide and the pages of the H3000 service
manual that were read on 2026-12-19 give a second, for a machine of three such elements: REPORTED figures, and a
clock the manual gives two ways, in `evals/vintage-dsp-modeling/q3/element.md`. If EPROM's machine is ever a
TMS32010, `libasm` is qualified for that processor alone, within limits that are stated: in the research record's
`tool-qualification.md`. None of this is a measurement, and none of it is a budget for the Seed.

**If a session is given the work.** The same discipline: the reference and the vectors frozen first, the session's
model scored by the program, the target's numbers taken on the target. Agent qualification of this skill has not
been run, on any task.

## What is not claimed for either

No measurement, no unit, no listener. No emulation of a vintage machine has been timed on any hardware. No model in
this repository is a device's implementation. The tool that is qualified is qualified on one architecture. The
reference of Q-2 is a model of a document. Each statement about either project is to carry its label.
