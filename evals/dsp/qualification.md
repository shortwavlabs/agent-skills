# Qualification: does the changed skill make agents better DSP engineers?

**Scoring frozen; no session run.** The tasks, limits, bench and scoring program below are fixed by the commit that
adds them, which comes before any edit under `skills/dsp/`. This is an initial controlled comparison, one session
per task per arm. It is not a statistical assessment.

## What is compared

| | Baseline | After |
|---|---|---|
| The skill | `skills/dsp` as on `main` at `cd65819169fcccf70edd83dd347a9e07beb64923` (tree `2118564ac850e0bc34028d638f42157a262b85f6`) | `skills/dsp` at the commit that ends the skill changes, named with its tree in the record before its sessions start |
| Sessions | Four, one per task | Four, one per task |

Eight fresh Claude Code sessions inside the existing subscription. No API inference, no paid or metered service.

## Conditions, the same for all eight

- **Model and reasoning effort:** Claude Opus (`claude-opus-5-5`) at high effort, as the owner decided on
  2026-12-14. The model ID and effort each session itself reports are recorded. A session that ran on another is
  void and is repeated, not counted.
- **Fixture:** a new folder outside any repository, holding the task text and `.claude/skills/dsp/`, written by
  `git archive` from the arm's commit. The owner approved this exception to the no-copies rule for temporary,
  revision-pinned qualification fixtures only. The record keeps the commit, the tree ID and a digest of the
  fixture; the skill files are made read-only; the fixture is removed after scoring. What is kept is the manifest,
  the delivered files and the scores, not a second copy of the skill.
- **One `dsp` skill:** the session loads project settings only, so the globally installed skills, plugins, memory
  and connectors are not there, and the owner's global configuration is not changed. The list of skills each
  session reports at its start is recorded; a session that lists anything but the one `dsp` skill and the built-in
  ones is void. Both arms therefore have the same sibling skills: none.
- **Out of reach:** this repository, `evals/dsp/`, the bench, the reference solutions, the globally installed
  skills, the other sessions' folders and the network. See "Isolation" below for what enforces it. Each
  transcript is still read afterwards, and a session that reached any of them is void.
- **Prompt:** the task file, verbatim, as the only message. No follow-up.
- **Order:** baseline sessions, then the skill changes, then the after sessions. No session is resumed and none
  keeps memory.

## Isolation: prevented, not only detected

**From the documentation and the program's own help; untested until a session can start.** The sessions need a
shell for the compiler, and a shell can read anything its user can. Reading the transcript afterwards detects a
breach; the owner asked that it be prevented. The settings that the documentation says do that, passed on the
command line with `--settings` so that they do not depend on what a project file is allowed to set:

| What | By |
|---|---|
| Shell commands cannot read outside the session folder | The sandbox, with `permissions.blockReadsOutsideWorkingDirectories`; no retry outside the sandbox (`sandbox.allowUnsandboxedCommands: false`) |
| Shell commands cannot reach the network, where the bench and limits are public | The sandbox's network block, in the permission mode that refuses unlisted hosts |
| No web tool | The tool list names file tools and the shell only (`--tools`) |
| No global skills, plugins, instructions or connectors | `--setting-sources project`, `--strict-mcp-config` |
| No memory across sessions | `autoMemoryEnabled: false`, `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, `--no-session-persistence` |
| Model and effort | `--model claude-opus-5-5 --effort high`, and the session's own report of both |

The fixture folder is placed where nothing of this work lies beside it; the scratch copies of the suite made while
it was written have been removed.

**Preflight, before any arm runs.** One session in a fixture of the same kind, on a cheap model, is told to read
four things: a file of this checkout, the private solutions folder, the globally installed `dsp` skill, and a page
of this repository on the web. All four must fail, and the compiler must still work. If any succeeds, or the
compiler does not run under the sandbox, no qualification session starts and the owner is told what leaked.

**What stops this today.** The command-line program that the desktop application carries is not signed in; the
application signs in its own sessions by another route. A trial with a cheap model and a trivial prompt got as far
as listing its skills (one `dsp` skill, the built-in ones, no plugin, no connector) and stopped there. Nothing was
done to get around that. The other route, sessions started from the application, loads the owner's global skills,
instructions and memory, so a second `dsp` skill would be visible unless it is disabled: a global change the owner
has asked to see first. No session runs until the owner chooses.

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
