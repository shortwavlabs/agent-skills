# Qualification

Qualify the tool and the method separately from a device hypothesis.

## Freeze before analysis

1. Write the expectations, and commit them, before any analysis code exists. The commit order is the evidence.
2. Build the expectations from three independent implementations and stop on any disagreement: a mathematical oracle
   in plain integer arithmetic; a reference interpreter on the listing's mnemonics; nothing is adjusted to agree.
3. Add decode vectors worked out by hand from the manual, valid and invalid, and compare them with the assembler.
4. Freeze comparisons between fixtures too: two programmes designed to give the same output at every amplitude.
5. Never run the generator again. It takes no arguments and will overwrite the evidence. The judge checks the frozen
   file's digest, and the digests of the generators and sources recorded in it, before it judges anything.
6. A change to frozen evidence is an owner-approved amendment that keeps the previous file. Until then an earlier
   verdict stands.
7. Keep frozen evidence under a name the repository's validators do not misread: every `.json` under `evals/` is
   checked as an operational record.

When the analyst turns out to be right and the frozen file wrong, do not edit the file. Establish it from bytes,
record it as a defect of the frozen side, and let the fixture count as not agreeing until it is amended.

## Compare more than outputs

Per fixture: the container (entry, sizes, slot width, byte order, header consistency); every instruction address and
text; the words that are not reachable; decode errors; the label; every output sample; whole traces; facts about the
traces. Each comparison catches something the others miss:

- **Outputs** show arithmetic, not decoding: an accumulator form rendered as a register write passed every sample.
- **The listing** shows instruction boundaries and text, and nothing about behaviour.
- **Trace facts** show structure: state, delay lines, tables, control periods.

Choose stimuli to expose rules. Amplitudes from 1 to full scale; a stimulus whose products are not integers, since an
impulse and a step at 0.6 times 8000 cannot tell rounding from truncation; a stimulus with and one without a control
write, to time a control task; a long enough run to see a tail end.

## Misleading fixtures and the mutation campaign

Include images that are byte-swapped, headerless, padded, truncated, supplied with a wrong header, carrying an
undecodable instruction, and carrying data that decodes as instructions; programmes with no audio path; and pairs of
programmes with identical outputs or identical traces. The analyst must refuse the broken ones, report the tables as
not code, and decline to separate what its evidence cannot separate.

Then switch on one deliberate defect of the analyst at a time. It is noticed when a comparison fails that passes
without it. In one campaign of eight defects, all were noticed, each only where a fixture could expose it: an
endianness assumption by the one byte-swapped image; a missing saturation by the one saturating programme; rounding by
the sine stimulus alone; a trusted header by the two broken containers. A defect no fixture exposes is a blind spot of
the fixture set, not proof of the analyst.

## Does the description reproduce the behaviour?

Output agreement shows that the emulator reproduces a programme. A stronger question is whether the analyst's
description does. Build a model from the label, its parameters, the data-ROM values, the kernel and a control timing
read from other stimuli, without the emulator. Let it choose among the description's alternatives on one
identification stimulus, and compare every other stimulus sample by sample. Fix the criteria before writing the model.
A model that fails is a finding about the description, and the criterion stays.

Expect the trace to have limits and say what they are. In one qualification no trace recorded a write of the status
register, so a change of arithmetic mode was invisible in the evidence and the registered cutoff never came.

## For agent evaluation

Freeze tasks, grader and criteria before sessions; record the exact environment, effort, visible skill revision,
tools, isolation and actual skill consultation. Use the owner's established agent environment. Keep solutions and
transcripts private; do not ask for distinct sign-ins or add paid inference without authorization. Report chance,
limitations and ceiling effects rather than a universal claim from a few tasks.

**Model target.** The owner decided on 2026-12-18 that this skill, and the forthcoming `vintage-dsp-modeling`, target
GLM 5.4 as the primary development and qualification model. Do not use Claude for firmware reverse-engineering
tasks, and do not begin an adaptation to other model families. The repository's Claude-first strategy for unrelated
skills is unchanged.

Prefer deterministic verification to an agent's assessment: compare files with expectations frozen beforehand, and
test a description by a model written from it on stimuli the analyst never saw. Run independent evaluations in
fresh, isolated sessions of the target model, and record model version, reasoning level, sampling, tools offered and
refused, token consumption, execution time and what was summarised; write "not exposed" for anything the harness
does not give, never an estimate. A session sampled at the vendor's recommended temperature is one run, not a
distribution: repeat and report each.

## Independence

Fixtures, expectations and analyst written in one session by one author qualify the procedure and its comparisons,
not the independence of an analyst. The commit order shows that the expectations existed first; it cannot show that
the author had forgotten the design. A second session, given the manual, the images and nothing else, is required
before any claim about analysts. The package for it is in `evals/firmware-reverse-engineering/independent`: the
task, the contract, the images and the stimuli, a manifest frozen by digest, held-out stimuli the analyst never
sees, and a deterministic scorer. Its runbook has the isolation rules, the session settings and the pass rule. No
such session had been run when this was written.

## From documentation: freeze the predictions too

For a case study built on documentation and original programmes, work the predictions out by hand and commit them
before the model ever runs, and leave the criteria file untouched afterwards. Report the misses by cause. A first run
that missed 46 of 86 values found a misread instruction in seconds; three arithmetic slips and three wrong assumptions
in the same file were worth more than a passing table.

## Before proposing skill updates

Run repository validation and a security review of the exact revision; verify each script's self-test. A passing
inspector self-test is a file-metadata test, not evidence of real instruction-set or agent competence. Repeat the
relevant qualification after material changes; defer installation and merging to review.

A first synthetic study should exercise a harmless, original fixed-point filter or delay programme on an explicitly
synthetic instruction format. Choose a real architecture only when the toolchain already exists and can be justified.
Do not claim that a synthetic instruction set generalizes to an untested processor.
