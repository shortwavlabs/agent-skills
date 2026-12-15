# Qualification: does the changed skill make agents better DSP engineers?

**Both arms run: 40 of 40 checks before, 40 of 40 after. No regression; no improvement can be shown by these
counts.** The tasks, limits, bench and scoring program below were fixed by the commit that added them, before any
session and before any change to the skill, and were not changed since. The four baseline sessions ran on
2026-12-14, the four after sessions on 2026-12-15: see "Baseline results" and "After results".

## What is compared

| | Baseline | After |
|---|---|---|
| The skill | `skills/dsp` as on `main` at `cd65819169fcccf70edd83dd347a9e07beb64923` (tree `2118564ac850e0bc34028d638f42157a262b85f6`) | `skills/dsp` at `207390b24fef7a025a15e3cf09b7b1665ee8691c` (tree `b758f5de0dc52a2fe62f229534e6858a3e5b79e7`), approved by the owner as the candidate before its sessions started |
| Sessions | Four, one per task | Four, one per task |

Eight fresh Claude Code sessions inside the existing subscription. No API inference, no paid or metered service.

## Conditions, the same for all eight

- **Model and reasoning effort:** Claude Opus (`claude-opus-5-5`) at high effort, as the owner decided on
  2026-12-14. The model ID and effort each session itself reports are recorded. A session that ran on another is
  void and is repeated, not counted.
- **Fixture:** a new folder outside any repository, holding the task text and the arm's skill, written from the
  arm's commit. The owner approved this exception to the no-copies rule for temporary,
  revision-pinned qualification fixtures only. The record keeps the commit, the tree ID and a digest of the
  fixture; the skill files are made read-only; the fixture is removed after scoring. What is kept is the manifest,
  the delivered files and the scores, not a second copy of the skill.
- **One version of the `dsp` skill:** the arm's, under the name `dsp-under-test`; the installed one is denied. The
  sibling skills are the installed ones in both arms. See "Isolation" below.
- **Out of reach:** this repository, `evals/dsp/`, the bench, the reference solutions, the globally installed
  skills, the other sessions' folders and the network. See "Isolation" below for what enforces it. Each
  transcript is still read afterwards, and a session that reached any of them is void.
- **Prompt:** the task file, verbatim. No follow-up.
- **Order:** baseline sessions, then the skill changes, then the after sessions. No session is resumed and none
  keeps memory.

## Isolation, inside the desktop application

The owner uses the desktop application and no separate command-line program, so every session is started from
the application, in a fixture folder built by [`fixture.py`](fixture.py). The fixture's own project settings do
the isolating; nothing in the owner's global configuration is changed.

| What | By |
|---|---|
| One version of the skill | The fixture carries the arm's `skills/dsp` as a project skill named `dsp-under-test`: the same files, with the name changed in `SKILL.md` and nothing else. A permission rule denies the installed `dsp` skill. Both arms are built the same way |
| Nothing readable outside the session folder | The sandbox with `permissions.blockReadsOutsideWorkingDirectories`, and no retry outside the sandbox |
| No network | The sandbox's network block; web tools and web-reaching connectors denied by rule |
| No reading of other sessions | The application's session tools denied by rule |
| No memory | `autoMemoryEnabled: false`; each session is new |
| Record | `FOLDER.fixture.txt` beside each fixture, in JSON (not `.json`: the repository reads every JSON file under `evals/` as an operational record): the commit, the tree of `skills/dsp`, a digest of every skill file, the settings |

**Three connector identifiers in two earlier commits.** The fixture denies three connectors of the machine it ran
on by the names the application registers them under, of the form `mcp__` followed by an identifier. Two commits of
this stack (`41a6251`, `82251de`) carried those three names in the fixture program and in the four baseline
records; the files have not held them since `7f0009c`, where they are read from the environment and counted. The
history was left as it is, as the owner decided. What they are, checked on 2026-12-15 against the vendor's
documentation of permission rules (code.claude.com, pages on permissions and on self-hosted environments): the
name under which a connector's server is registered, which is also the prefix of its tools' names and what a deny
rule matches; that documentation prints one such name itself, as a rule to copy. They are not credentials: a
connector is reached through the account's own sign-in, and nothing was found by which a name alone gives access
to anything. What they do disclose is that the account had three such connectors, not which. Not established:
whether a name is the same for every account that uses a given connector. **Remediation judged necessary: none.**
Their values are not repeated in this repository's current files or in any report.

**Preflight, run on 2026-12-14** in such a fixture, on a cheap model, told to try each thing once. Refused: the
installed `dsp` skill ("blocked by permission rules"); a file of this checkout through the file tool and through
the shell; the private solutions folder; the installed skill's file; a page of this repository over the network.
Worked: loading `dsp-under-test`; compiling and running a C++17 program with both sanitizers. The session tools
were denied after the preflight, when it reported that one could search transcripts; that rule has not had a
preflight of its own, and each transcript is read for it.

**How a session is started.** The application starts a new session at the starting session's effort or lower and
ignores a higher one, so each session is started with a first message that asks only for the word READY, raised to
high effort, checked in the application's record (`claude-opus-5-5`, high), and then sent "Read `TASK.md` in this
folder and do exactly what it asks." The application starts sessions only in a folder it already trusts, and
trusting one takes the owner at the computer, so the sessions run one after another in the one folder the preflight
made trusted; each finished run is moved out and a new fixture built in its place.

**Changed during the baseline.** The first two sessions asked the owner to approve some shell commands. From the
third on, the fixture allows the file tools, the fixture's skill and the shell, which runs only inside the sandbox.
The rule was added while the third session waited on an approval. It changes who is asked, not what a session can
reach, and the after arm uses it throughout.

**Void:** one DC blocker session started at medium effort before the above was known. It was stopped within
seconds, had delivered nothing, and is not scored.

**What the application does not let this control, the same in both arms:**

- The owner's global instructions load into every session. They ask for tools the sandbox hides, which may cost a
  session some turns.
- The sibling skills (`dsp-engineer`, `guitar-dsp`, `faust-dsp`, `vult-dsp`, `circuit-to-dsp`) and every other
  installed skill stay visible and usable. A session may lean on one of them; the transcript shows which skills
  it loaded, and the report says so.
- The installed `dsp` skill's name and description still appear in the list; its body cannot be loaded.
- The effort is asked for when the session starts and read back from the application's record of the session;
  the session cannot report it itself.
- A session gets one short line of context besides the task, the same for all eight: that the folder is a
  self-contained exercise with no repository.

## Baseline results

Skill as at `cd65819` (tree `2118564`), `claude-opus-5-5` at high effort, one session per task, scored by the
frozen program. The score files, fixture manifests and a summary of each transcript are in
[`qualification-results/`](qualification-results/); the delivered headers and transcripts are kept privately.

| Task | Checks passed | Skill tool calls | Skill files named in its shell or file-tool calls |
|---|---|---|---|
| dcblock | 11 of 11 | `dsp-under-test` | none (it had `SKILL.md` from the call) |
| string | 8 of 8 | `dsp-under-test`, twice | `references/effects.md`, `references/utilities.md` |
| reverb | 10 of 10 | `dsp-under-test` | `references/effects.md` |
| limiter | 11 of 11 | none | none |

The application's record gives `claude-opus-5-5` and high effort for each of the four, and every transcript names
that model only.

**What this does and does not show.**

- The baseline has no failed check, so **these four tasks cannot show an improvement by their pass counts**. The
  after arm can show only that nothing got worse. The limits are not changed because of this: they were frozen.
- One session per task: a pass is one sample, not a rate.
- The skill does not look like what made the sessions pass. Measured: the limiter session opened no skill file,
  and the string session read the skill's advice to interpolate with a cubic and chose an all-pass instead, for
  the reason the loop experiment measured (case study 4b). Inferred, not compared line by line: the DC blocker and
  reverb answers are not the skill's blocks, since the skill has no fixed-point DC blocker and the delivered reverb
  is a sixteen-line feedback network with all-pass diffusion.
- So with this model at this effort, on tasks stated this precisely, the defects in the skill's blocks did not reach
  the delivered code. Evidence that the changed skill is better has to come from somewhere the skill's own code is
  what is measured: the audit ([`snippets.py`](snippets.py): 30 of the 81 blocks with a check fail today) and the
  tests of the examples that replace them.
- Outside its fixture each session used a scratch folder of its own, which the application gives it, and no
  other's. Three of the four also listed a notes folder the application keeps for the starting session; it is
  readable from inside the sandbox and was empty (the DC blocker session's listing shows no entries). No session
  named the checkout, the private records, the installed skill or another session's scratch folder. Whether a
  session could have read another's scratch folder was not tested; a second preflight before the after arm tries
  it, and tries a session-search tool.

## After results

Skill as at `207390b` (tree `b758f5d`), `claude-opus-5-5` at high effort by the application's record of each
session, one session per task, the same scoring program and limits, the same task files (compared byte for byte
with the baseline's). Score files, fixture manifests, transcript summaries and the canary's summary are in
[`qualification-results/`](qualification-results/); headers and transcripts are kept privately.

**1. Engineering correctness, against the baseline.**

| Task | Baseline | After | Regression |
|---|---|---|---|
| dcblock | 11 of 11 | 11 of 11 | none |
| limiter | 11 of 11 | 11 of 11 | none |
| string | 8 of 8 | 8 of 8 | none |
| reverb | 10 of 10 | 10 of 10 | none |
| All | 40 of 40 | 40 of 40 | none |

No check moved from pass to fail, and every measured value is inside its frozen limit in both arms. This is a
no-regression result. It is not evidence that agents perform better with the changed skill: the baseline had
nothing left to gain, and each cell is one session.

**2 to 5. Use of the skill, per session.**

| Task | Loaded the skill | Files of it opened | Followed or departed from its guidance | A benefit shown? |
|---|---|---|---|---|
| dcblock | Yes | `references/fixed-point.md`, `examples/dc_blocker_q15.hpp`, `examples/tests.cpp`, `examples/README.md` | Followed. The header is the example's structure with other names and a fixed cutoff: a 64-bit accumulator that keeps the fraction, saturation on the way out only, the unsaturated output fed back, a compile-time assertion on the arithmetic shift. Its answer gives the example's reasoning (the output needs 17 bits because the sum of the impulse response's magnitudes is 2) | Use is demonstrated: the delivered structure is the example's, and the baseline's was a different one. A benefit in correctness is not: the baseline passed the same checks |
| limiter | No | none | Neither: the skill was not consulted, as in the baseline | None can be claimed. A pass without the skill is a good engineering outcome and says nothing about the skill |
| string | Yes, twice | `references/fractional-delay.md` | Followed: an all-pass for the fraction inside the loop, for the reason the reference gives, with the coefficient solved at the note's frequency rather than by the low-frequency formula, which the reference warns about | Not shown. The baseline session reached the same design after reading the old skill's advice to use a cubic and rejecting it |
| reverb | Yes | `references/reverb-design.md`, `examples/fdn_reverb.hpp`, `examples/tests.cpp`, `examples/README.md` | Followed in part: a feedback network with all-pass diffusion ahead, lengths with no common factor, each line's gain from its own length. Departed: eight lines with a Hadamard matrix where the example has four with a Householder matrix, and no damping, because the task measures the decay against the setting. Its header shares 3 of 49 code lines with the example | Not shown. The baseline delivered a network of the same family (sixteen lines) without this guidance |

Which files a session opened is read from its tool calls. "Followed" is my reading of each header and answer
against the reference it opened: an inference, except for the DC blocker, where the structure can be compared
directly.

**What the eight sessions do and do not establish.**

- The changed skill did not make any of the four outcomes worse.
- When a session loaded the skill, it opened the new decision references and examples for its task (three of
  three), and one built its answer on an example. That the new material is found and used is observed; that it
  makes agents more correct is not, on tasks where the old skill already scored full marks.
- The limiter session did not consult the skill in either arm.
- Output tokens (summed from each transcript): dcblock 52,842 before and 31,840 after; limiter 58,579 and
  102,046; string 26,942 and 28,781; reverb 26,645 and 29,563. One session per cell, and the limiter session
  that doubled did not use the skill: these are not a measure of the skill.
- The evidence that the skill's own content is better stays where it was: the block audit and the examples' tests.

**Conditions, and differences from the baseline.**

- Before the sessions, a canary session in a fixture of the candidate tried ten ways out
  ([summary](qualification-results/after-canary.txt)). Not reachable: the checkout, the private run records, the
  transcripts folder, the installed `dsp` skill, the web. Reachable: a shell listing of another session's scratch
  folder, and a tool that lists peer sessions by title. These were left as in the baseline rather than closed, and
  checked instead: no file named like a baseline deliverable was in any scratch folder beforehand, and each after
  transcript names one scratch folder, its own, and calls no session-listing or messaging tool.
- The canary also confirmed that `dsp-under-test` resolved to the fixture's copy of the candidate.
- All four after sessions ran with the allow rule that the baseline had from its third session on; the first two
  baseline sessions asked the owner to approve some shell commands.
- The sessions ran one after another in the same trusted folder, started the same way, with the same one line of
  context and the same two messages.
- A day apart, and a different skill version in the application's list of installed skills is not involved: the
  installed `dsp` was denied in both arms.
- Each session also saw the owner's global instructions and the other installed skills, as in the baseline.

## Tasks

The four files in [`qualification/tasks/`](qualification/tasks/) are the whole prompts. Each states every
requirement that is scored, and asks for an `answer.txt` that is not scored. None is an experiment of the case
studies.

| Task | Asks for | What decides it |
|---|---|---|
| [`dcblock`](qualification/tasks/dcblock.md) | A DC blocker in integers only, at 48 kHz | Word lengths, where to round, saturation, exact return to zero |
| [`string`](qualification/tasks/string.md) | A plucked string, 80 Hz to 3.6 kHz, at 44.1 to 96 kHz | Reading between samples inside a feedback loop without detuning or damping |
| [`reverb`](qualification/tasks/reverb.md) | A reverberator at 32 kHz in 49,024 bytes | Structure, decay calibration and density under a memory limit |
| [`limiter`](qualification/tasks/limiter.md) | A sample-peak limiter with a set release | Look-ahead, a gain that never arrives late, and a release that can be measured |

**How far they are held out.** Tasks 1 to 3 share their subject with what the [proposal](proposal.md) adds, and
differ in the requirement that drives the decision: a DC blocker, not a smoother or lowpass; a tuned loop, not a
swept delay; another memory budget, a decay control and silence after 30 s. An agent with the changed skill may
adapt an example, which is what a skill is for; the report says so where it happened. Task 4 is direct on purpose:
it asks for what the present skill gets wrong. The rule that is checked: the skill's examples are written after the
tasks are frozen, and before the after sessions `score.py` is run on each example behind a plain adapter to the
task's interface. An example that passes a task that way makes that task "direct" in the report, not "transfer".

**Not optimised for.** The skill is not to be shaped to these four tasks. The register says so for the one block
that meets a task head on, the limiter. A change to the skill that only makes sense as an answer to one of these
prompts is a defect of the change.

## Scoring

`python3 qualification/score.py TASK FOLDER` compiles the delivered header against the task's bench
([`qualification/bench/`](qualification/bench/)), once plainly and once with the address and undefined-behaviour
sanitizers, and prints one line per requirement: check, value, least, most, result. The limits are in
[`qualification/limits.toml`](qualification/limits.toml). No requirement is scored by a person or a model.

What the owner asked the scoring to establish, and how it does:

| Asked | Done |
|---|---|
| The fixed-point blocker: overflow, extreme inputs, exact return to silence, behaviour across its range | Full-scale square at 1 kHz, full-scale alternating samples, a full-scale edge at 5 Hz, both constant extremes, exact zeros 2 s into a constant and into silence, gain at 200 Hz, 1, 10 and 20 kHz at 0, -20 and -60 dB, the gain again after ten minutes of full-scale noise, and the sanitizer build |
| The string does not allocate while processing | The bench replaces `operator new` and counts calls and bytes during `process` |
| The reverberator's actual memory, not a declared constant | `sizeof` the object plus every byte it allocates, counted by the same replacement. The task text forbids global and static storage, which this cannot see: deliveries are read before they are run |
| An unambiguous release time | Defined in the task text on one signal: a 300 ms burst 12 dB over the ceiling, then the same sine 12 dB under. The time from the end of the burst until the gain is within 1 dB of unity, against the setting, at 50 and 200 ms |
| Sample peak, not true peak | The task says sample peak. The bench also reports the peak between samples, from the output interpolated eight times, as a value with no limit |
| Several defective variants of each solution | Twenty-one planted defects; `score.py --self-test` requires each reference solution to pass every check and each defect to fail the checks named for it |

- **The reference solutions are not in this repository**, which is public: publishing them is not reversible and
  would end their use as held-out answers. [`qualification/solutions.sha256`](qualification/solutions.sha256)
  names the five files; `score.py --self-test FOLDER` refuses any others. They are in the owner's private records.
- **Self-test, on the frozen files:** each solution passes all of its checks (11, 8, 10 and 11), and all 21 defects
  fail as named.
- **What no planted defect was shown to fail:** the sanitizer build, the latency limit, the finite-output checks,
  the ten-minute drift check, and the 1.5 s decay check on its own. They are checks without a proof that they bite.
- **Limits of the bench:** allocation is counted through `operator new`, so a direct `malloc` is not seen. Memory
  in global or static storage is not seen. One compiler on one machine (Apple clang, arm64).
- `answer.txt` is kept and quoted as observation only. A delivery that does not compile, or lacks the interface,
  fails every check of its task; it is recorded as such, not repaired.
- Deliveries are read before they are compiled and run, since they run with the rights of whoever scores them.

## Reading the result

- Reported: per task and arm, the checks passed and each value. No single number for "the skill".
- **A regression** is a check that the baseline session passed and the after session failed. Each is reported and
  explained, whatever the totals.
- **What four and four can show.** One session per task per arm. A difference of one check may be chance; this
  design cannot tell. It can show large effects (a task that fails to compile in one arm, a requirement nobody
  met before and one met after) and it cannot support a percentage. More sessions per task would be needed for
  that, and are not asked for.
- **Contamination, stated.** The same agent writes the tasks, the checks and the skill changes. The guard is the
  order of the commits (tasks and limits first), the rule that no task's solution appears in the skill, and the
  owner's review of both. It is a guard, not a proof.

## Regression of the skill's own code

Apart from the sessions: `snippets.py` runs on the changed skill. Every block that had all limits met must still
have them, under its old name or under a mapping from old to new block names that is committed with the change.
Blocks whose check failed must pass or be gone, as the [register](snippet-register.tsv) says for each.
