# Report: vintage digital audio research initiative

2026-12-18 and 2026-12-19 (UTC). One research session on the mission brief of Shortwav Labs, in three checkpoints. Branch `research/firmware-reverse-engineering`, draft pull request #72; above it, in order: #75, #77, #73, #76, and the branch of the third checkpoint's report. The tooling fixes are on #74. **The third checkpoint answers the owner's ten-point brief and comes first. The second and the first are kept below as they were written.**

**No firmware was downloaded, opened, decoded or executed. No third-party disassembler or emulator was installed or run. Nothing is merged or installed.** Every programme, microcode list and model in this repository is original. None of them is a device's implementation, and nothing here says what any product's firmware does.

## Third checkpoint: the ten-point brief

Written on 2026-12-19 (UTC) after the owner's ten-point brief on the second checkpoint. The second checkpoint is kept below as it was written. Everything in this section was done on the stack above `research/firmware-reverse-engineering`: #75, `research/freeze-generator-writes-nothing`; #77, `research/f01-execution-models`; #73, `research/dsp-integer-loops`, rebased onto #77; #76, `skills/vintage-dsp-modeling`; and the branch of this report, above #76. The tooling fixes are on #74, from `main`. **Nothing is merged, installed or acquired. No third-party firmware was downloaded, opened, decoded or executed.** Every programme, microcode list and model in this repository is original, and none of them is a device's implementation.

### Where each point stands

| # | Asked for | Where | State |
|---|---|---|---|
| 1 | Independent qualification in three isolated GLM 5.4 sessions | [independent/RUNBOOK.md](independent/RUNBOOK.md); below | **Blocked on an owner action.** Prepared and staged; one launch stopped before any inference. The correlated-error risk is written below and in the skill |
| 2 | The F01 execution discrepancy | [f01/execution-models.md](f01/execution-models.md), [f01/pipeline-criteria.toml](f01/pipeline-criteria.toml), #77 | Done as far as documents and original programmes allow. The two accounts are one machine under an exact re-encoding; which one the hardware has is REPORTED, not verified |
| 3 | The `vintage-dsp-modeling` skill | `skills/vintage-dsp-modeling`, #76, its [evidence map](../vintage-dsp-modeling/evidence-map.md) | Written, in a session on GLM 5.4. Not qualified |
| 4 | PR #73 reassessed | #73 | Rebased onto #77, re-verified, retargeted; each addition classified in its body. Nothing moved out of it |
| 5 | Practical applicability | the skill's references on embedded assessment and qualification | A procedure for assessing an emulation on a target, and what EPROM can prepare. No hardware figure |
| 6 | Tool qualification | [tool-qualification.md](tool-qualification.md) | Done from package metadata and decoder sources. Nothing installed, built or run; a proposal is before the owner |
| 7 | The MIDIverb research | [f01/proposal.md](f01/proposal.md), section 9 | Seven authorization points set out for individual decision. Documentation and original-fixture work continued; nothing acquired |
| 8 | Repository infrastructure | #74, #75 | Two draft pull requests opened. The corrected generator and judge are under every research branch |
| 9 | Housekeeping | below | Digest manifests and the inventory brought up to date. An independent backup needs the owner: no destination exists on this machine. The 1.8 GB scratch is untouched |
| 10 | The final report | this section | Written. Its verification is below |

### Independent qualification: prepared, blocked, not run

**What is ready.** The package, the fixed settings and the scorer are as at the second checkpoint. Three copies of the package are staged beside this repository, one per session, each in its own directory and holding fifty files and nothing else. An operator's launch script starts a session in one of them with the first message of the runbook and every other tool disabled, by a list of 128 names.

**What was tried, on 2026-12-19.**

- **The command-line interface bundled with the app** (zcode 0.18.4) cannot be pointed at the coding plan's GLM 5.4 for a run without the app. Four attempts, each refused before any inference: "Select a model before sending a message". An earlier attempt through the package manager's command had been routed to another provider's model and refused there.
- **Session A was launched once**, at 02:39 UTC, by the operator's script. It stopped on the same refusal with an empty output. Nothing ran and no quota was consumed. Sessions B and C were not launched.
- **The app's own route** can choose the model, but only inside a project that exists, and it cannot restrict the tools. This repository, beside the staged packages, holds the withheld expectations and the earlier analyst's outputs. A session there would not be prevented from reading them.

**What the plan's terms say** ([S17](sources.tsv), read 2026-12-19; the owner's reading of them governs). Concurrency is tied to the plan's tier: Lite is recommended for one project at a time, Pro for one or two, Max for two or more. Subscription benefits are exclusive to the subscriber. The plan may be used only within officially supported tools and products, and use in unsupported tools may restrict the benefits; violations may bring rate limiting or account freezing. Which tier the owner's plan is, and whether this app and its command-line interface are among the supported tools, were not established here.

**What unblocks it. The owner's action; either route, and the first is recommended.**

1. **Sign the command-line interface in to the coding plan on this machine** (`zcode login zai`). Each staged directory can then be run as the runbook has it, one session at a time or all three, with the four tools only. This is expected to work. It has not been verified, because signing in is the owner's to do.
2. **Open each staged directory as a project in the app** and start a session there on GLM 5.4. The model can be chosen. The tools cannot be restricted, so the withheld material is not placed in view but is not made unreachable: the isolation then rests on the runbook's search of the transcript for any read outside the directory. That is less than the brief's "prevent access".

**Correlated error: the developer and the evaluator are of one model family.** The analyst that F00 qualified, the package, its reference interpreter, its frozen expectations and its scorer were all written in sessions of GLM 5.4. So will be the analyst of each evaluation session. A pass will therefore mean: *GLM 5.4, in a fresh session with nothing but the package, reproduced what GLM 5.4 wrote in another session.* Two sessions of one family can share a misreading: of the synthetic processor's manual, of an instruction, of a convention, and neither session will see it. The runbook already names the weakest point: the task-giver is not independent.

What limits it, and what does not:

- **Deterministic scoring** removes any disagreement about the score. It does not remove an error in the reference the scorer compares with.
- **Criteria frozen before the run** stop a criterion being moved to meet a result. They do not stop a criterion from having been wrong when it was frozen. Each criterion carries its origin: worked out by hand, or produced by a model. A criterion of the second kind is where the risk sits.
- **Stimuli held out** stop an analyst being fitted to its test. They do not stop a shared blind spot.
- **A model that fails is a finding**, and the worst of three sessions is reported, not the average.

What would test the family against another view: a session of another model on the same package, or an expectation checked by a person who did not write it. Neither is begun: the owner's directive is no wider multi-model adaptation, and no person has checked the expectations. Until one of the two, a pass on this package qualifies the *procedure* on GLM 5.4 and says nothing about whether the procedure is right.

### The F01 execution discrepancy: what was found

The model of the case study and the emulator's loop differ in which word's delta is in force when an opcode acts. The study is [f01/execution-models.md](f01/execution-models.md); its predictions were committed in `22fc20f`, before any code of the study existed, and the criteria file is unchanged since.

- **Five models, two parameters.** A model is a latency and an order. At slot *s* the opcode in force is word *s − latency*'s, and the delta added at the end of the slot is that word's own or the next word's. The F01 model is (0, after). The emulator's loop is (2, before). The loop's comment read literally is (1, after).
- **The two are one machine under an exact re-encoding.** With ρ(W)[j] = (opcode of W[j+2], delta of W[j+1]), the emulator's machine running ρ(W) gives what the F01 machine gives W, sample for sample, with the same memory, accumulator and register: 27 of 27 cases, and the inverse in 27 of 27. The numbers of the F01 case study stand as properties of the original programmes. What no output can say is which bytes of a real ROM pair an opcode with which delta.
- **Six original programmes separate the five models.** All 45 frozen predictions held.
- **A result about predictions.** Of 36 further frozen predictions about what a page says under each convention, 13 missed, for three recorded causes. One corrects an expectation: a comb encoded for the F01 model and read by the emulator's machine is not silent. It gives one echo of half, six samples late. `pipeline_failures.py --check` derives each of the 13 from its cause without running the machine.
- **The seven aspects the owner named.** Instruction fetch, opcode execution, address update, pipeline initialization, program wraparound, accumulator behaviour and delay-memory access ordering are each stated for both accounts in the study's table, and are VERIFIED of the two restatements. The whole difference of the machine is in one line: under the emulator's loop a word's opcode acts at the address its own delta has reached, under the F01 model at the address before. The latency moves only which words are in force at the three converter slots. Initialization is from the same zero state, the first sample of the emulator's loop beginning with words 126 and 127. The pipeline crosses the end of the programme. The accumulator behaves identically. **Of the hardware, none of the seven is verified.**
- **What documentation says.** The driver's author writes that in the hardware "instructions in the ROM don't match the instructions being executed, and neither do their addresses", and that the address is "just an adder that overflows and wraps around". That favours the emulator's pairing for the hardware. It is REPORTED. The latencies themselves, two slots for the opcode and one for the delta, come from the loop alone. The driver has not been run against any microcode, the two videos it is based on were not viewed, and nothing was measured.
- **The F01 results are preserved as results of the original model.** The case study's limit says so. They are not characterized as verified hardware behaviour.
- **The decoder is qualified on original bytes.** [f01/rom_image.py](f01/rom_image.py) lays out a microcode ROM as the emulator reads it: a programme of 128 two-byte words, 64 programmes to a 16 KB image, a 32 KB ROM read from its upper half. It decodes a programme under either convention, lists an archive's directory and names the three documented ROMs by name, size and CRC-32. It extracts nothing and runs nothing. Every image it was tested on was built here from original programmes.

What would settle the pairing: the device's own microcode, a measurement of a unit, or its manual. None is in hand. The microcode waits on the seven points below.

### The `vintage-dsp-modeling` skill

`skills/vintage-dsp-modeling`, #76, from `main` through the research stack. A model of digital processing as a vintage machine implemented it, with a provenance level for every part of a model: EXACT from a recovered programme, DERIVED from a document, APPROXIMATED from measurement. A model is named by its lowest level, and an approximation is never presented as a device's implementation.

- **Responsibilities.** `firmware-reverse-engineering` identifies the processor, reads authorized binaries and hands over a description with its evidence. The new skill turns a description or a document into a model, grades it and assesses it on a target. `dsp` keeps the general rules: fixed-point arithmetic, integer loops, fractional delay, reverberator design, resource budgets. The new skill points to them by name; there is no link from one skill into another.
- **What it says, and on what evidence.** [evidence-map.md](../vintage-dsp-modeling/evidence-map.md) takes the fifteen topics the owner named, one row each: the evidence, its label and where the skill says it. No topic carries speculative material. A topic with REPORTED evidence is stated as reported: converter codes, internal sample rates, the asynchronous write of one converter for pitch shifting. A topic with none is on the research agenda and in no model: perceptual validation, the cost of an emulation on any target, the arithmetic of the TMS32010 and of the DSP56300 beyond three facts read from an excerpt, the ES5510.
- **Nothing duplicated.** The arithmetic of the two models is stated with its machine and its label and the general rule is left where it is.
- **No hardware claim.** The Daisy Seed is named as a future qualification platform. No specification of it is stated and no figure is given for it.
- **A comparison script.** `scripts/grade.py` compares two sample files, PCM WAV or text, sample for sample or within a tolerance fixed beforehand, and reports every difference.

### PR #73, reassessed

- **Rebased and re-verified.** #73 was stacked on a base that had moved. It is now three commits on #77: the integer-loops section of the DSP skill's fixed-point reference (`4b4e916`), the check of that block (`bfe6b91`), and study 1b's record of its rebase (`a9ecf6e`). The harness passes: 90 blocks, every one with a check, none with a value outside its limit. The study's numbers are unchanged: the re-encoding makes the F01 model's results hold for the original programmes.
- **Each addition classified.** Nothing was moved out of #73.

| Addition in #73 | Class | Where it stays |
|---|---|---|
| The findings of the integer-loops section: a tail ends one step from silence and the gain decides when; overflow inside a loop is a limit cycle; a limit before rounding wraps | General-purpose DSP knowledge | `dsp`, fixed-point arithmetic |
| The C++ block, its check and the scope paragraph | General-purpose DSP knowledge | `dsp` |
| "Three quarters made of two halvings"; "a 40-bit accumulator with 16 fraction bits" | General as stated. The vintage framing, why a gain is built of shifts, what a step of the decay grid costs in instructions and memory, and the accumulator widths of two documented machines | `dsp` for the statement; the framing in `vintage-dsp-modeling`, machine arithmetic |
| The provenance sentences: where the numbers come from, "fifteen programmes of one synthetic processor" | Firmware-analysis methodology | The research record; cited by `dsp` |
| The checks, the snippet, the results table and study 1b under `evals/dsp` | General DSP evidence, with its research provenance | `evals/dsp`, in #73 |

- **Evidence and criteria preserved.** The frozen files of F00 and F01 are unchanged in every branch of the stack.

### Tool qualification

[tool-qualification.md](tool-qualification.md), #77. Ghidra's installation stays deferred by the owner. No lightweight package covers the set of the register's processors. Two processor-specific projects cover most of it and both ship tests: `libasm`, Apache-2.0, with decoders for the 8051, the Z80 family, the 68000 family and the TMS32010 family; and a DSP56300 toolkit in Rust, MIT, whose disassembler was checked against Motorola's assembler over the whole encoding space. The ES5510 has one public decoder, the emulator's, recent and corrected once. **Nothing was installed, built or run.** Every size is a compressed package read from a registry's headers; coverage was read from decoder sources at pinned revisions. A listed decoder is a claim until it has been run on vectors worked out from the processor's manual.

The proposal, not executed: build `libasm` at a pinned commit into a private directory outside Git, under 100 MB, and qualify it on original vectors; the DSP56300 toolkit only when a DSP56300 study is approved; nothing for the ES5510 until a document exists.

### The MIDIverb study: seven points for individual decision

Nothing has been acquired. The proposal's section 9 sets out each point with what is asked, an answer that lets the study start and an answer that stops or narrows it: [f01/proposal.md](f01/proposal.md). The method and the decoder are ready; what is not done needs an image.

Meanwhile the work that needs no image went on: the execution-model study, the decoder, and the tool qualification.

### Repository infrastructure

- **#74**, from `main`: the validator's self-test runs write no bytecode, and a compiled file is not read as source (`612c73a`); the coordination guard takes one path per `--own`, as its texts now say (`c22d2e2`).
- **#75**, on `research/firmware-reverse-engineering`: the first freeze's generator writes nothing in any mode (`12d95d6`); the judge's fallback reads the freeze commit from the right directory (`9c28aef`).
- **Every research branch is above #75.** #77, #73, #76 and this report are stacked on it, so all further qualification runs on the corrected generator and judge.
- **Nothing is merged.**

### Housekeeping

- **Private records.** The digest manifests are current: `firmware-research-sources` declares 105 files and 105 are intact (46 were added since the second checkpoint); `vintage-dsp-sources` has a manifest for the first time, 21 of 21. The private records' `INVENTORY.md`, outside Git, now lists the four research folders, which had not been entered since 2026-12-14. They hold 46.1 MB in all.
- **No independent backup exists, and none can be made from here.** The approved process is the owner's: a private backup repository, or Restic on an external disk. On this machine there is one disk, no Time Machine destination, no other volume mounted, no Restic, and the only git remote is the public repository, which must not receive them.
- **The 1.8 GB scratch of 2026-12-12 is untouched.** It is not this session's.
- **Outside the repository:** the three staged packages and the operator's files, 912 KB in all. The packages are copies of what is committed; the operator's three files exist only there.

### Verification of this checkpoint

Every check below ran on the tree of #76 as it was first pushed (`8198014`), which contains every branch of the stack. Logs are in the private record, `run-logs-third-checkpoint`. #76 has one commit more since, `606c004`: one line of its evidence map, and nothing else. This branch takes that commit by a merge, without rewriting what was pushed, and the validator's checks of links, leaks, cross-skill links, operational records, frontmatter and agent files were run again on the tip of this branch: no problem.

| Check | Result |
|---|---|
| Self-tests | 25 scripts of F00, F01, the independent package and the two skills, each on Python 3.15.2 and 3.9.6, normally and under `-O`: 100 runs, none failed |
| F00 judge, `f00/qualify.py` | 24 of 24 fixtures agree on every comparison; 21 of 21 vectors; every fixture meets its prediction criterion; against the original frozen file 18 of 19, `gain_raw` the recorded difference |
| F00 mutation campaign, `--mutate` | 11 of 11 deliberate defects noticed; none that no comparison notices |
| Independent scorer on this repository's own analyst | 19 of 19, 5 of 5, 21 of 21; X-5 0 of 21, as it should be: no standalone models. Not independent: one session wrote both |
| F01, `experiments.py --check` and `failures.py --check` | The committed table: 62 inside, 24 outside, 1 with no limit; 24 of 24 misses accounted for |
| F01 execution models | `pipeline_experiment.py` exits 1 as recorded: 15 of 15, 30 of 30, 3 of 3, and the image test 23 of 36 with 13 misses. `--check-notices` exits 0: one planted alteration of each comparison kind is reported. `pipeline_failures.py --check` exits 0: all 13 accounted for by their causes |
| DSP harness, `evals/dsp/snippets.py` | 90 blocks; 90 have a check; 0 with a value outside its limit or a check that could not run |
| `grade.py` on the research model's outputs | The F01 model of a programme against the emulator's machine of its re-encoding: 10 of 10 pass; against the unencoded programme, 10 of 10 differ |
| `scripts/security_check.py` | 886 files, 187 matches, 0 without a disposition (104 false positive, 72 intended, 11 open) |
| `scripts/validate_skills.py` | At `8198014`: ALL CHECKS PASSED, 24 skills, 2,249 relative links, 114 example records, 98 self-test runs. On the revision of this report its link, leak, frontmatter, agent and cross-skill checks were run again |

**The validator.** The run at `8198014` used the validator as it is on this stack, which is before #74's fix. It left bytecode folders under two skills' `scripts/` directories, as the second checkpoint recorded; they were removed and none is committed. The checks that a Markdown change can affect were run again on the revision of this report: no problem. With the validator as #74 fixes it, the full run at `c22d2e2` is recorded in that pull request.

### Negative results of this checkpoint

- **No independent analyst session has run.** Not for `firmware-reverse-engineering`, not for the new skill. Neither is qualified on GLM 5.4 or on any model.
- **The MIDIverb's pipeline is not settled for the hardware.** Documents favour the emulator's pairing; nothing verified it.
- **No lightweight tool is qualified.** None was installed or run.
- **No model was compared with a device.** No hardware was measured; no listening test was run.
- **Nothing verified on hardware.** The second checkpoint's negatives stand: no real decoder qualified, no firmware examined.
- **A pass on the evaluation package will be a statement about one model family**, as above.

### Deviations of this checkpoint

- **The skill was written before Q-2**, the first step of its own proposal's order, by the owner's decision of 2026-12-19. The proposal keeps its text and carries a dated status note.
- **Two defects of `grade.py` were found by its own self-test** while it was being written: a logarithm of zero when only the lengths differ, and 8-bit PCM read as signed. Both are fixed and held by a case. Three hand expectations in that self-test were wrong before any code was: a column taken for a row, three times.
- **Session A was launched once** and stopped before any inference. The brief approved the sessions; the record says the launch was attempted.
- **Four attempts to configure the headless interface** were made before the route was called blocked. One left an empty session record in the interface's own state, which was removed, with its temporary directory.
- **Two draft pull requests were opened beyond those the brief named**: #77, so that the execution-model work has a link of its own, and the one for this report.
- **The digest manifests had not been kept up** with this checkpoint's additions, and the inventory had no entry for four folders; both are brought up to date above.
- **The runbook said the plan's terms had not been read.** They have been now (S17), and the runbook says so.
- **The skill's evidence map named the wrong reference for one topic.** Its row for reverberation pointed at the modelling reference, which does not state it. Corrected in `606c004`, after #76 was first pushed; the skill's own files are unchanged. This report's branch was not rebased onto it, because a published branch is not rewritten without the owner's approval of that operation; it takes the commit by a merge.
- **Five branch operations were made without the coordination guard's disruptive check**: four switches between the branches of the stack and the merge above, all after the skill was committed. The exclusive claim on the checkout was held throughout and the guard's verdict was idle at every commit check around them, so no other session's work was touched; the convention asks for the check before each of them, and it was not run.
- **The DSP harness rewrites its results table** with a new timing value at each run. The table was restored after the run; the timing was not committed.

### Decisions for the owner

1. **The evaluation sessions.** Sign the command-line interface in (recommended), or accept the app's route knowing that it does not prevent access. And whether the three run at once or one after another.
2. **The MIDIverb study.** The seven points of [the proposal](f01/proposal.md), section 9, each on its own: rights; the source; the scope; publication; the private record; redistribution and use; the model's terms. Points 1 to 3 decide whether anything is acquired.
3. **Tool qualification.** Whether to build `libasm` at its pinned commit into a private directory and qualify it on original vectors; the DSP56300 toolkit only with a DSP56300 study.
4. **The pull requests.** #72, #73, #74, #75, #76, #77 and this report's. Nothing is merged.
5. **The skill's qualification.** Q-2 can be built on committed vectors and needs nothing acquired. Q-3 needs documentation only. Q-4 and Q-5 need decisions 2 and a unit. Which to begin.
6. **The private records.** An independent copy of 46.1 MB: the private backup repository, or Restic on an external disk.
7. **The staged packages** outside the repository: keep until the sessions run, or have them removed.

### Resources of this checkpoint

Network: the Homebrew registry's headers and the GitHub API for the tool qualification, under 1 MB stored outside Git with digests ([S16](sources.tsv)); the MAME pull-request discussion and three earlier revisions of the driver ([S15](sources.tsv)); the Z.AI usage policy page ([S17](sources.tsv)); the pushes of the branches of the stack; the edits of pull request bodies. No paid or metered service. No evaluation session ran: the one launch consumed nothing. No subagent. No tool installed or built. No firmware acquired. Storage: the private records, 46.1 MB on one disk; the staged packages, 0.9 MB outside the repository; this session's scratch.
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
