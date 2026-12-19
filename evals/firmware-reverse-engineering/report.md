# Report: vintage digital audio research initiative

2026-12-18 and 2026-12-19 (UTC). One research session on the mission brief of Shortwav Labs, in two checkpoints. Branch `research/firmware-reverse-engineering`, draft pull request #72. The proposed change to the DSP skill is on `research/dsp-integer-loops`, draft pull request #73, stacked on #72. **The second checkpoint answers the owner's review of the first and comes first. The first is kept below as it was written.**

**No firmware was downloaded, opened, decoded or executed. No third-party disassembler or emulator was installed or run. Nothing is merged or installed.** Every programme, microcode list and model in this repository is original. None of them is a device's implementation, and nothing here says what any product's firmware does.

## Second checkpoint: the owner's review answered

Written on 2026-12-19 (UTC) after the first checkpoint was accepted as a research checkpoint and not as a final qualification. The first checkpoint is kept below as it was written. Everything in this section was done on this branch after `6586e50`; the first checkpoint's negative results stand and are added to, not replaced.

### What was asked for and where it stands

| # | Asked for | Where | State |
|---|---|---|---|
| 1a | Correct D1, keeping the original listing and results | `f00/frozen.v1.json.txt` is the original, its bytes unchanged; `f00/frozen.json.txt` is the amended file; the judge re-derives the amendment from the original on every run and refuses to judge if anything else differs | done, `87c7343` |
| 1b | Why the analyst did not describe saturation or status-register effects | [qualification.md](qualification.md): the emulator wrote the status register without an event that a trace fact could see, and the fixtures held no status trace. A second defect was found on the way: the emulator set no flags on a write to any other special register | cause identified and corrected; a regression case for each |
| 1c | Tests of saturation, overflow, wraparound, rounding, accumulator width and arithmetic status | the second freeze, F00-B: five fixtures and 21 vectors, the status trace and the accumulator before every output, all frozen before the analyst was changed to record any of it; criteria B-1 to B-4 | done, `42b7478`, `040ab81` |
| 1d | Instruction semantics kept apart from inferred intent | the analyst's report has a semantics section marked *measured*, each statement checked on every frame it claims; the inferred label is a separate field; two mutations of the distinction are noticed by the judge | done, `92fcaec`, `90149e8` |
| 1e | The 87th F01 value | [f01/failure-analysis.md](f01/failure-analysis.md): `rebuild_mismatches`, added after the third run, with no limit. It can never fail and is not a prediction | accounted for, `e395ab0`. The criteria and the results table are unchanged |
| 1f | The causes of the 24 F01 misses | the same file, with `f01/failures.py`: 24 rules in integer arithmetic, none running the machine, each giving the measured value; every corrected value labelled as derived after the fact | done, `e395ab0` |
| 2 | Ghidra reviewed before any installation | [ghidra-review.md](ghidra-review.md) | done from public sources, `5d08ddc`. Nothing installed |
| 3 | An independent qualification exercise | [independent/](independent/README.md): task, output contract, manual, 45 images and stimuli for the analyst; frozen expectations, generators and the reference interpreter withheld; a deterministic scorer and a runbook | prepared before this checkpoint, `08dd6c3`. **No session has been launched** |
| 4 | The next MIDIverb research proposal | [f01/proposal.md](f01/proposal.md) | done, `29f1f88`. Nothing acquired |
| 5 | The tooling defects: three reported, a fourth found | two branches, each fix its own commit, each tested: see below | prepared; no pull request opened |
| 6 | Verification and the pull requests | this section; the bodies of #72 and #73 | done at the revision named in the pull requests |

### F00 before and after

| Check | At `6586e50`, before | Now |
|---|---|---|
| Fixtures agreeing on every comparison, both freezes | **3 of 24** | **24 of 24** |
| Arithmetic vectors agreeing | **0 of 21** | **21 of 21** |
| Fixtures meeting their prediction criterion | 6 outside | **all meet it**; `firsat` is exact on 5 stimuli and 224 samples |
| Deliberate defects of the analyst noticed | 8 of 8 | **11 of 11**, none that no comparison notices |
| Against the original frozen file | 18 of 19 | 18 of 19; `gain_raw` is the recorded difference (D1) |
| Independent scorer on this repository's analyst | 3 of 19, 0 of 5, 0 of 21 | 19 of 19, 5 of 5, 21 of 21; X-5 0 of 21, as it should be: no standalone models |

What changed is the analyst, not the criteria. The judge that produced the "before" column was committed before any change to the analyst. The analyst now records the status register and every write to it, the accumulator before each output, the setter of each flag; it describes each programme as expressions over inputs, parameters and earlier flags and checks them frame by frame; and it separates what it measured from what it infers the programme is for. The root cause of the original blind spot was that a mode change was invisible to a trace that recorded no status-register write. `firsat`, where saturation was first missed, is now described with its saturating store, and a model built from that description alone reproduces it.

### F01: the 87th value and the 24 misses

- **87 values: 86 with limits frozen beforehand, 62 inside and 24 outside; and one with no limit**, `rebuild_mismatches`, added in the results commit `44dbc5f` to test why the negated comb missed. It confirms an explanation and is counted with neither the 62 nor the 24. `experiments.py` now says so in its summary line; its table and `criteria.toml` are byte for byte as committed.
- **The 24 misses are accounted for, not repaired.** Five were a clear instruction and a cell that only the misread instruction needed. Nine assumed the negated comb keeps an exact complement, which the instruction set cannot store. Seven were arithmetic: the driver's halving rule applied to the loop but not to the input path, one echo too many in a sum, and three wrong numbers. Three did not expect a truncating loop to stop one step short of its fixed point. Each rule gives the measured value, and `failures.py --check` holds them to the committed table.
- **A limit of the F01 model, found while reading the rest of the driver for the proposal.** The model pairs an instruction's opcode with its own delta and applies the delta afterwards; the driver's loop executes at each slot the opcode of instruction i−2 and the delta of instruction i−1. Every F01 result is for the model. On real microcode the pairing decides what each instruction means; it is the first test of the proposal.

### Ghidra

Reviewed from the project's own files at tag `Ghidra_12.2_build`, its release record, package metadata and advisories; nothing installed or run. **It lists language definitions for the 8051, Z80 and 68000 kinds, which are the control processors of four first-priority devices, and for none of the signal processors or microprograms of the register.** A custom microinstruction format is not covered by any general capability: in Ghidra it exists only as a processor module written for it. Ghidra 12.2 needs JDK 25; its distribution is one 570 MB zip and at least 1 GB installed; on macOS arm64 the project supports the platform with native binaries built on the machine, and Homebrew lists a prebuilt bottle. The review proposes a qualification in five stages and asks for 3 GB of storage and 600 MB of downloads.

### The MIDIverb proposal

The device has two stores, and the proposal keeps them apart: the controller's firmware, 8,192 bytes of 8051 code in a 2764, which selects the DSP's programme on six port pins; and the DSP microcode, 16,384 bytes in use: 64 programmes of 128 two-byte instructions. The driver records a CRC-32 for each, so the members of an archive can be told apart from its directory with nothing extracted. The proposal lists ten questions the microcode would answer, four the controller would answer, three that neither store answers; the one image proposed; the authorization to be resolved before anything is acquired; and a budget of under 1 MB to download and 5 MB outside Git.

### Tooling

The three reported defects are confirmed, and a fourth was found while fixing one of them. Each fix is its own commit on one of two branches, each tested; no pull request has been opened and nothing is merged.

- **`freeze.py` regenerated its file whenever it ran.** Confirmed twice, once in each checkpoint. On `research/freeze-generator-writes-nothing`, stacked on this branch (`e24c7df`), the generator builds its document and compares it with the first freeze as committed: over what that freeze named, its evidence is built again byte for byte; the five fixture sources the second freeze added to the same directory, and the generator's own new digest, are reported as history. It writes nothing in any mode; any argument but `--self-test` is a usage error; and `--self-test` tests that comparison and the generator's two refusals on planted differences.
- **The judge's fallback to the freeze commit had never worked.** Found when the changed generator made the judge refuse. The judge accepts a generator or a source "as it is now, or as it was committed in the freeze commit"; the fallback read the commit from `evals/` instead of the repository, so it would have refused any generator changed on disk. No generator had changed, so it had never been exercised. Same branch (`8d54207`): corrected, with a case in the self-test that fails when the old path or a dead fallback is planted. With both fixes the judge gives the same verdicts as on this branch.
- **The validator left bytecode behind and then read it as a leak.** Confirmed: two scripts run as the validator runs them, `guitar-gear-qa`'s `light_compare.py` and `evals/graphics/qualify.py`, write `__pycache__` beside a skill, and the next run's leak check reports the absolute source path inside the `.pyc`: six reports on this tree. On `fix/validator-bytecode-and-guard-own`, from `main` (`612c73a`): every self-test the validator starts runs with `PYTHONDONTWRITEBYTECODE`; a bytecode folder is reported, as left by the run or as found before it; the leak check does not read a compiled file as source. Its self-test refuses four planted faults. A full run on that branch passed and left nothing behind.
- **The guard's reference printed `--own PATH...`.** Confirmed: the parser takes one path per flag. Same branch, its own commit (`c22d2e2`): the skill, the activity-check reference, the tool's usage text, the message it gives when `--commit` has no path, and its `--help` now say so. The guard's own self-test passes.

### Verification of this checkpoint

| Check | Revision | Result |
|---|---|---|
| F00 judge, `f00/qualify.py` | `a2b3260`, and again on the tree of this checkpoint with the same result | VERIFIED. 24 of 24 fixtures agree on every comparison; 21 of 21 vectors; every fixture meets its prediction criterion; against the original file 18 of 19, `gain_raw` the recorded difference |
| F00 mutation campaign, `--mutate` | `90149e8`, and again on the tree of this checkpoint with the same result | VERIFIED. 11 of 11 deliberate defects noticed, each where a fixture can expose them; none that no comparison notices |
| Independent scorer on this repository's analyst | `90149e8`, and again on the tree of this checkpoint with the same result | VERIFIED. 19 of 19, 5 of 5, 21 of 21; X-5 0 of 21 |
| F01, `f01/experiments.py --check` and `f01/failures.py --check` | `e395ab0` | VERIFIED. The table is the committed one: 62 inside, 24 outside, 1 with no limit; 24 of 24 misses accounted for |
| Tooling fixes | the two branches | VERIFIED. Generator: self-test on both interpreters and under `-O`; five planted faults refused; no file written in any mode. Judge: self-test on both interpreters; two planted faults refused; 24 of 24 and 21 of 21, as on this branch. Validator: self-test on both interpreters; four planted faults refused; a full run ALL CHECKS PASSED (22 skills, 2,071 links, 114 example records, 94 self-test runs) and no bytecode left behind. Guard: its self-test passes |
| Self-tests | the tree of this checkpoint | VERIFIED. 19 scripts of F00, F01 and the independent package, each on Python 3.15.2 and 3.9.6, normally and under `-O`: 76 runs, none failed; the skill's `inspect_rom.py` passes |
| `scripts/security_check.py` | the tree of this checkpoint | 866 files, 187 matches, 0 without a disposition (104 false positive, 72 intended, 11 open); none new against `main`. One match was fixed rather than dispositioned: a word in the Ghidra review that the check reads as a privilege escalation, where the text said it is not needed |
| `scripts/validate_skills.py` | final revision | run on the committed revision after this report was written; the result is in pull request #72 |

### Negative results of this checkpoint

- **The 24 wrong F01 predictions stand.** They are explained by rules written after the fact; no limit was moved.
- **The F01 model is not the driver's machine** in how opcode and delta are paired, and it is qualified for its own pairing only.
- **Ghidra decodes nothing that this initiative's audio questions are about.** Its value here is control firmware.
- **The first checkpoint's negatives stand:** no real decoder qualified; nothing measured on hardware; no independent analyst has run; no Nord Modular evidence.
- **Against the original frozen file one fixture still differs**, by design of D1.

### Deviations of this checkpoint

- **`freeze.py` was run by mistake a second time**, between the checkpoints, on 2026-12-18 with `--self-test`, which it ignored. The stray `frozen.json` was not byte-identical to the first freeze: it was 427 bytes longer, and what differs is stated by the generator's check on the fix branch. The three committed frozen files were verified unchanged by digest and the stray file was removed. The first checkpoint recorded only the first of the two runs; this records the second, and it is the reason the generator's fix is written.
- **A second defect of the emulator**, present since the first freeze and invisible to the first freeze's comparisons: a write to a special register other than the status register set no flags. The second freeze found it; it is corrected, with a case in the self-tests.
- **A note on the frozen side:** the second freeze's status reference carries decorative `words` that do not encode their text. It is recorded in [qualification.md](qualification.md) and was not changed.
- **Twelve hand values in new self-tests were wrong** before any code was wrong with them; each is recorded where it happened.
- **A fourth tooling defect**, in the judge's own provenance rule, was found only when the generator's fix made the judge refuse.
- **The F01 model's pairing** was found late, by reading a source already on record in full. The case study should have read its source to the end before it restated the machine.

### Decisions for the owner

1. **Launch the three GLM 5.4 evaluation sessions?** Prepared, not launched; each draws on the owner's plan.
2. **Ghidra:** whether to install it, by which route, with 3 GB of storage and 600 MB of downloads.
3. **The MIDIverb binary study:** the seven points of authorization in [the proposal](f01/proposal.md). Until they are resolved nothing is acquired.
4. **The tooling fixes:** review the two branches and open pull requests for them, or ask for changes. Nothing is merged.
5. **#73**, the DSP proposal, is stacked on a base that has moved since its evidence was taken. It was not rebased and its evidence was not re-run.
6. **Housekeeping:** the scratch of a session of 2026-12-12 is still 1.8 GB and is not this session's; the private records (25 MB) have no backup.
7. **`vintage-dsp-modeling`:** the [proposal](../vintage-dsp-modeling/proposal.md) stands as written.

### Resources of this checkpoint

Network: Ghidra's own documents at a pinned tag, its release record and advisories, two Homebrew formula records and Adoptium's JDK record, under half a megabyte in all, stored outside Git with digests ([S14](sources.tsv)); the pushes of three branches; the edits of two pull request bodies. No paid or metered service, no additional inference session, no subagent, no tool installed, no firmware acquired. Session scratch: under 30 MB, removed on close.

## First checkpoint

As accepted on 2026-12-18. Kept as written, with its headings demoted one level and three notes in italics that say where the second checkpoint has moved on.

### What was delivered

| # | Deliverable | Where | State |
|---|---|---|---|
| 1 | The skill | `skills/firmware-reverse-engineering/`: `SKILL.md` and six references, three of them new: static and dynamic analysis; tools and compatibility; qualification | Committed. Qualified only as far as item 2 says |
| 2 | Qualification harness | `evals/firmware-reverse-engineering/f00/` | **18 of 19 fixtures agree on every comparison**; one differs by a defect of the frozen side (D1) |
| 3 | Candidate register | [README.md](README.md), [sources.tsv](sources.tsv) | 18 families in three priorities; three proposals wait for the owner |
| 4 | First case study | [f01/case-study.md](f01/case-study.md) | **87 values: 62 inside limits frozen beforehand, 24 outside**, each attributed |
| 5 | Processor and tool compatibility matrix | `skills/firmware-reverse-engineering/references/tools.md` | Ghidra, Rizin, radare2, Capstone, binutils, SDCC, MAME and Binary Ninja against ten processor families. Every tool is listed and **assumed; none was run** |
| 6 | DSP opportunities | [dsp-opportunities.md](dsp-opportunities.md), and the proposal on the stacked branch | Five proposed and written; four recorded and not proposed; draft pull request #73 |
| 7 | This report | this file | |

### Verification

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

### What the evidence supports

**About the method (F00).** VERIFIED on one synthetic processor with a complete manual. An analyst given image bytes and nothing else reproduced every instruction boundary and text of fifteen decodable programmes, the reachability of every word, the arithmetic to the sample, the per-frame schedule, every memory access and the algorithm label of nineteen programmes. It refused three broken images and located an invalid opcode without running anything. A model written from its description alone reproduced fourteen of the fifteen runnable programmes sample for sample.

**About the Alesis MIDIverb architecture (F01).** INFERRED from one public secondary source and original microcode on a restated model. Delay length costs memory and never instructions. A loop with a half in it costs four instructions beyond the fixed slots. Decay comes on a grid of shift-built gains: 9.97 passes to −60 dB with a half, 24.01 with three quarters. An accumulator that wraps turns a constant overdrive into a cycle of 16310 and −27381. The rounding rule inside the loop decides whether a tail ends. Whether the hardware behaves as the model does is UNKNOWN.

**About freezing predictions.** Each of the three studies that froze expectations before running was corrected by them. The checks that had to agree before the freeze stopped the work six times; the judge found four defects in the analyst, one of them a listing that was wrong while every output was right; F01's first run missed 46 of 86 and found a misread instruction in seconds.

### Negative findings

- **No real decoder is qualified.** Eight tools are documented from their own lists and not run. macOS arm64 compatibility is assumed for every one of them. Binary Ninja has no processor module for any family of the register in its public API repository at the revision read.
- **24 of 87 F01 predictions were wrong.** Five were cost predictions inflated by a misread instruction, nine assumed an exact complement that the instruction set cannot store, seven were arithmetic slips, three did not expect a truncating loop to stall one step short of its fixed point. They stand in the results table.
- **One F00 fixture does not agree, and will not until D1 is amended.**
- **The analyst does not describe saturation.** It labels `firsat` a fir and reports a control task every eighth frame; a mode change is invisible to a trace that records no status-register write.
- **Four findings did not justify a change to the DSP skill**, and six DSP topics have no evidence either way ([dsp-opportunities.md](dsp-opportunities.md)).
- **No Nord Modular evidence** was found to rank it by.
- **Blind spots of the fixtures**, mapped and not closed: the three broken images and `control_only` give no output, so they cannot notice a short stimulus or a wrong product; the one-poles keep their state at one address, so wrapping is invisible on them.
- **One mutation of the DSP block was not noticed** by its check, of six tried: a signed remainder in place of an unsigned reduction gives the same numbers on this compiler.

### Limitations

- **Independence.** Programmes, frozen expectations and analyst were made in one session by one agent. The commit order shows that the analyst was written after the expectations existed; it cannot show that their author had forgotten the design. The same holds for the DSP proposal: limits, block, check and description from one hand. **The model (2026-12-18).** The owner has decided that this skill targets GLM 5.4 as its primary development and qualification model. This session ran on GLM 5.4, so the development model is the one decided; that does nothing for the independence of the analyst. No session has been run on any model, and Claude is not used for firmware reverse-engineering tasks.
- **One synthetic processor, one secondary source, one construction per structure.** Banked, packed or encrypted images, incomplete or wrong manuals and multi-branch structures were not exercised.
- **Nothing measured on hardware; no listening.** Every criterion is numerical.

### Problems uncovered in the repository's own tooling

None of these was changed at the first checkpoint; each is for the owner. *Second checkpoint: all three are confirmed and fixed, each on its own branch with its test, and none is merged (above).*

1. **A generator that regenerates frozen evidence when run at all.** `f00/freeze.py` takes no argument; run by mistake, it rewrote the frozen file (byte-identical, checked). It is read-only in this checkout, which a fresh checkout does not preserve. The judge verifies the file's identity and provenance on every run, and that is what protects it.
2. **The validator rejects what its own run leaves behind.** It runs the self-tests of the skills' scripts, which write `__pycache__` folders; after each of its two full runs this session two or three such folders were present under `scripts/` and two skills, and a folder of that kind had failed its check earlier. They were removed before each validation.
3. **The coordination guard takes one path per `--own`**, where its reference prints `--own PATH...`. One commit attempt was refused by argument parsing; nothing ran.

### Deviations

- `freeze.py` was run by mistake (above). The regenerated file is byte-identical and every generator digest inside it matches.
- **The freeze was committed before a full validator run had completed.** The validator then found that a `.json` under `evals/` is read as an operational record. The file was renamed to `frozen.json.txt` with its bytes unchanged (`b259e1b`).
- In F01, one instruction was misread: `LDHF` is a load of a half, and was taken for a store. Programmes were rebuilt against the frozen criteria, which were not moved.
- Hand-worked values were wrong three times before the freeze (the checks that had to agree stopped the work six times in all), once in the self-test of the prediction code, and in seven F01 criteria after it. Each is recorded where it happened.
- **Two items of the brief were found unaddressed only at the end**, when the delivered tool matrix was checked against the brief: Binary Ninja, which it names, and assemblers and simulators beyond MAME. Both were closed late from public pages (`c7d49d9`). The matrix should have been checked against the brief before it was written.
- In the DSP proposal, one mutation of the block (six were tried) was not noticed because it is equivalent on this compiler. It is reported as such, not as a pass.
- A scratch run of the DSP mutation check is not committed; case study 1b describes it so it can be repeated.

### Decisions for the owner

*Second checkpoint: superseded by the decisions above; kept for the record.*

1. **Amendment D1**: correct two entries of the frozen listing of `gain_raw`, keeping the previous file and its digest. Until then 18 of 19 stand.
2. **A binary study, or none.** Three proposals wait in the [register](README.md): F01 MIDIverb microcode, F02 Eventide H3000, F04 Access Virus. Each needs a specific authorization; no archive member has been listed or opened.
3. **One decoder to qualify.** Installing one free tool (radare2, Rizin or Ghidra) would move a row of the matrix from assumed to verified. Not done: no approval to install.
4. **The DSP proposal**: review #73, and #72 under it.
5. **Housekeeping**: a scratch folder of 1.8 GB from a session of 2026-12-12 (`session-83bec3740724`) is not this session's and was not deleted; the private records of this session (24 MB: three manufacturer manuals and public source files, with digests in [sources.tsv](sources.tsv)) have no backup.
6. **Evaluation sessions on GLM 5.4.** Three independent sessions are prepared ([runbook](independent/RUNBOOK.md)). Each draws on the owner's plan, so they wait for a word. The operator checks the plan's terms first.
7. **`vintage-dsp-modeling`.** A [proposal](../vintage-dsp-modeling/proposal.md): what the evidence supports (little), its boundaries, how it would be qualified, and what it would and would not do for the Furman PQ-3 project.

### Recommended next steps

*Second checkpoint: step 5 is done, by the second freeze; step 1 is prepared and waits for the owner's word; step 2 is begun by the Ghidra review, from public sources; step 4 gains the driver's pipeline, in the MIDIverb proposal.*

1. An **independent analyst session** for F00: given the manual, the images and nothing else, with the present analyst withheld. It is the one qualification this session cannot give. **Revised on 2026-12-18: it will be run in fresh, isolated sessions of GLM 5.4, the primary model the owner has decided on for this skill.** The package, the scorer and the runbook are in [independent/](independent/README.md); three sessions are prepared and none has been launched. [qualification.md](qualification.md) has the method.
2. **A real decoder on original vectors**, starting with the 68000 or the 8051, whose manuals are public: known-answer vectors written from the manual, then the tool's decode compared with them.
3. **F02 from documentation**: the H3000 service manual is in the private records; its processing elements are described there well enough to derive scheduling questions before any binary is considered.
4. **F01 follow-ups that need no firmware**: a multi-branch structure (several combs summed) on the restated model.
5. After a D1 amendment, a second fixture set with **status-register writes recorded**, which would let an analyst describe `firsat` fully.

### Resources used

Network: three manufacturer documents and the public pages listed in [sources.tsv](sources.tsv), about 24 MB in all, stored outside Git with digests; one read of pull request #72; the pushes of two branches. No paid or metered service, no additional inference session, no subagent, no tool installed, no device. Session scratch: under 30 MB, removed on close.
