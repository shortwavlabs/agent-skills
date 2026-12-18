# Report: vintage digital audio research initiative

2026-12-18. One research session on the mission brief of Shortwav Labs. Branch `research/firmware-reverse-engineering`, draft pull request #72. The proposed change to the DSP skill is on `research/dsp-integer-loops`, draft pull request #73, stacked on #72.

**No firmware was downloaded, opened, decoded or executed. No third-party disassembler or emulator was installed or run. Nothing is merged or installed.** Every programme, microcode list and model in this repository is original. None of them is a device's implementation, and nothing here says what any product's firmware does.

## What was delivered

| # | Deliverable | Where | State |
|---|---|---|---|
| 1 | The skill | `skills/firmware-reverse-engineering/`: `SKILL.md` and six references, three of them new: static and dynamic analysis; tools and compatibility; qualification | Committed. Qualified only as far as item 2 says |
| 2 | Qualification harness | `evals/firmware-reverse-engineering/f00/` | **18 of 19 fixtures agree on every comparison**; one differs by a defect of the frozen side (D1) |
| 3 | Candidate register | [README.md](README.md), [sources.tsv](sources.tsv) | 18 families in three priorities; three proposals wait for the owner |
| 4 | First case study | [f01/case-study.md](f01/case-study.md) | **87 values: 62 inside limits frozen beforehand, 24 outside**, each attributed |
| 5 | Processor and tool compatibility matrix | `skills/firmware-reverse-engineering/references/tools.md` | Ghidra, Rizin, radare2, Capstone, binutils, SDCC, MAME and Binary Ninja against ten processor families. Every tool is listed and **assumed; none was run** |
| 6 | DSP opportunities | [dsp-opportunities.md](dsp-opportunities.md), and the proposal on the stacked branch | Five proposed and written; four recorded and not proposed; draft pull request #73 |
| 7 | This report | this file | |

## Verification

What was run, on which revision, with what result. Labels are the skill's: VERIFIED is reproduced by a program in this repository; INFERRED is argued from evidence; REPORTED is what a source says.

| Check | Revision | Result |
|---|---|---|
| F00 judge, `f00/qualify.py` | `c7d49d9` | VERIFIED. 18 of 19 fixtures agree: 4,528 output samples and 5,605 trace events equal, in about a second. `gain_raw` differs in the text of two control transfers (D1). Exit status 1 while D1 stands |
| F00 mutation campaign, `--mutate` | `c7d49d9` | VERIFIED. 8 of 8 deliberate defects of the analyst are noticed, each where a fixture can expose it; none that no comparison notices |
| F00 prediction check | `c7d49d9` | VERIFIED. 12 fixtures exact (6,192 samples in 79 stimuli), circular and echoff exact (704). `firsat` fails as registered: the model first differs at frame 24, by up to 16,895 |
| F01, `f01/experiments.py --check` | `c7d49d9` | VERIFIED. The table is the committed one: 87 values, 24 outside their limits |
| DSP harness, `evals/dsp/snippets.py` | `e086a1c` | VERIFIED. 90 blocks, 75 compile alone, 90 with a check, none outside a limit; `--check` equal to the table; `--strict` 0 not accepted. The new block: 19 of 19 values inside limits written beforehand, clean under the sanitizers |
| `scripts/security_check.py` | `c7d49d9` and `e086a1c` | 187 matches, 0 without a disposition, on both; none new |
| `scripts/validate_skills.py` | `e086a1c` | VERIFIED. ALL CHECKS PASSED: 23 skills, 2,112 relative links, 114 example records, 96 self-test runs. The revision that adds this report was validated after it was written; that result is in pull request #72 |
| Self-tests | `c7d49d9` | VERIFIED. Twelve scripts, each in a normal and an optimised interpreter: 24 runs, none failed. The seven `f00` programs, `machine.py`, `microcode.py`, `inspect_rom.py`, the DSP harness, `security_check.py` |

The F00 and F01 programs are unchanged since `c1c3613` (three saved run outputs were added under `f01/runs/` afterwards), so the first four rows hold for every revision from there on.

## What the evidence supports

**About the method (F00).** VERIFIED on one synthetic processor with a complete manual. An analyst given image bytes and nothing else reproduced every instruction boundary and text of fifteen decodable programmes, the reachability of every word, the arithmetic to the sample, the per-frame schedule, every memory access and the algorithm label of nineteen programmes. It refused three broken images and located an invalid opcode without running anything. A model written from its description alone reproduced fourteen of the fifteen runnable programmes sample for sample.

**About the Alesis MIDIverb architecture (F01).** INFERRED from one public secondary source and original microcode on a restated model. Delay length costs memory and never instructions. A loop with a half in it costs four instructions beyond the fixed slots. Decay comes on a grid of shift-built gains: 9.97 passes to −60 dB with a half, 24.01 with three quarters. An accumulator that wraps turns a constant overdrive into a cycle of 16310 and −27381. The rounding rule inside the loop decides whether a tail ends. Whether the hardware behaves as the model does is UNKNOWN.

**About freezing predictions.** Each of the three studies that froze expectations before running was corrected by them. The checks that had to agree before the freeze stopped the work six times; the judge found four defects in the analyst, one of them a listing that was wrong while every output was right; F01's first run missed 46 of 86 and found a misread instruction in seconds.

## Negative findings

- **No real decoder is qualified.** Eight tools are documented from their own lists and not run. macOS arm64 compatibility is assumed for every one of them. Binary Ninja has no processor module for any family of the register in its public API repository at the revision read.
- **24 of 87 F01 predictions were wrong.** Five were cost predictions inflated by a misread instruction, nine assumed an exact complement that the instruction set cannot store, seven were arithmetic slips, three did not expect a truncating loop to stall one step short of its fixed point. They stand in the results table.
- **One F00 fixture does not agree, and will not until D1 is amended.**
- **The analyst does not describe saturation.** It labels `firsat` a fir and reports a control task every eighth frame; a mode change is invisible to a trace that records no status-register write.
- **Four findings did not justify a change to the DSP skill**, and six DSP topics have no evidence either way ([dsp-opportunities.md](dsp-opportunities.md)).
- **No Nord Modular evidence** was found to rank it by.
- **Blind spots of the fixtures**, mapped and not closed: the three broken images and `control_only` give no output, so they cannot notice a short stimulus or a wrong product; the one-poles keep their state at one address, so wrapping is invisible on them.
- **One mutation of the DSP block was not noticed** by its check, of six tried: a signed remainder in place of an unsigned reduction gives the same numbers on this compiler.

## Limitations

- **Independence.** Programmes, frozen expectations and analyst were made in one session by one agent. The commit order shows that the analyst was written after the expectations existed; it cannot show that their author had forgotten the design. The same holds for the DSP proposal: limits, block, check and description from one hand. **The model (2026-12-18).** The owner has decided that this skill targets GLM 5.4 as its primary development and qualification model. This session ran on GLM 5.4, so the development model is the one decided; that does nothing for the independence of the analyst. No session has been run on any model, and Claude is not used for firmware reverse-engineering tasks.
- **One synthetic processor, one secondary source, one construction per structure.** Banked, packed or encrypted images, incomplete or wrong manuals and multi-branch structures were not exercised.
- **Nothing measured on hardware; no listening.** Every criterion is numerical.

## Problems uncovered in the repository's own tooling

None of these was changed; each is for the owner.

1. **A generator that regenerates frozen evidence when run at all.** `f00/freeze.py` takes no argument; run by mistake, it rewrote the frozen file (byte-identical, checked). It is read-only in this checkout, which a fresh checkout does not preserve. The judge verifies the file's identity and provenance on every run, and that is what protects it.
2. **The validator rejects what its own run leaves behind.** It runs the self-tests of the skills' scripts, which write `__pycache__` folders; after each of its two full runs this session two or three such folders were present under `scripts/` and two skills, and a folder of that kind had failed its check earlier. They were removed before each validation.
3. **The coordination guard takes one path per `--own`**, where its reference prints `--own PATH...`. One commit attempt was refused by argument parsing; nothing ran.

## Deviations

- `freeze.py` was run by mistake (above). The regenerated file is byte-identical and every generator digest inside it matches.
- **The freeze was committed before a full validator run had completed.** The validator then found that a `.json` under `evals/` is read as an operational record. The file was renamed to `frozen.json.txt` with its bytes unchanged (`b259e1b`).
- In F01, one instruction was misread: `LDHF` is a load of a half, and was taken for a store. Programmes were rebuilt against the frozen criteria, which were not moved.
- Hand-worked values were wrong three times before the freeze (the checks that had to agree stopped the work six times in all), once in the self-test of the prediction code, and in seven F01 criteria after it. Each is recorded where it happened.
- **Two items of the brief were found unaddressed only at the end**, when the delivered tool matrix was checked against the brief: Binary Ninja, which it names, and assemblers and simulators beyond MAME. Both were closed late from public pages (`c7d49d9`). The matrix should have been checked against the brief before it was written.
- In the DSP proposal, one mutation of the block (six were tried) was not noticed because it is equivalent on this compiler. It is reported as such, not as a pass.
- A scratch run of the DSP mutation check is not committed; case study 1b describes it so it can be repeated.

## Decisions for the owner

1. **Amendment D1**: correct two entries of the frozen listing of `gain_raw`, keeping the previous file and its digest. Until then 18 of 19 stand.
2. **A binary study, or none.** Three proposals wait in the [register](README.md): F01 MIDIverb microcode, F02 Eventide H3000, F04 Access Virus. Each needs a specific authorization; no archive member has been listed or opened.
3. **One decoder to qualify.** Installing one free tool (radare2, Rizin or Ghidra) would move a row of the matrix from assumed to verified. Not done: no approval to install.
4. **The DSP proposal**: review #73, and #72 under it.
5. **Housekeeping**: a scratch folder of 1.8 GB from a session of 2026-12-12 (`session-83bec3740724`) is not this session's and was not deleted; the private records of this session (24 MB: three manufacturer manuals and public source files, with digests in [sources.tsv](sources.tsv)) have no backup.
6. **Evaluation sessions on GLM 5.4.** Three independent sessions are prepared ([runbook](independent/RUNBOOK.md)). Each draws on the owner's plan, so they wait for a word. The operator checks the plan's terms first.
7. **`vintage-dsp-modeling`.** A [proposal](../vintage-dsp-modeling/proposal.md): what the evidence supports (little), its boundaries, how it would be qualified, and what it would and would not do for the Furman PQ-3 project.

## Recommended next steps

1. An **independent analyst session** for F00: given the manual, the images and nothing else, with the present analyst withheld. It is the one qualification this session cannot give. **Revised on 2026-12-18: it will be run in fresh, isolated sessions of GLM 5.4, the primary model the owner has decided on for this skill.** The package, the scorer and the runbook are in [independent/](independent/README.md); three sessions are prepared and none has been launched. [qualification.md](qualification.md) has the method.
2. **A real decoder on original vectors**, starting with the 68000 or the 8051, whose manuals are public: known-answer vectors written from the manual, then the tool's decode compared with them.
3. **F02 from documentation**: the H3000 service manual is in the private records; its processing elements are described there well enough to derive scheduling questions before any binary is considered.
4. **F01 follow-ups that need no firmware**: a multi-branch structure (several combs summed) on the restated model.
5. After a D1 amendment, a second fixture set with **status-register writes recorded**, which would let an analyst describe `firsat` fully.

## Resources used

Network: three manufacturer documents and the public pages listed in [sources.tsv](sources.tsv), about 24 MB in all, stored outside Git with digests; one read of pull request #72; the pushes of two branches. No paid or metered service, no additional inference session, no subagent, no tool installed, no device. Session scratch: under 30 MB, removed on close.
