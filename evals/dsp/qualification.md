# Qualification: does the changed skill make agents better DSP engineers?

**Prepared, not run.** No session has been started. This is the method the owner asked for before any is.

## What is compared

| | Baseline | After |
|---|---|---|
| The skill | `skills/dsp` as on `main` at `cd65819` (tree `2118564`); this branch has not changed it | `skills/dsp` at the commit that ends the skill changes, named in the record before its sessions start |
| Sessions | Four, one per task | Four, one per task |

Eight fresh Claude Code sessions inside the normal subscription. No API inference, no paid service.

## Conditions, the same for all eight

- **Model and reasoning effort:** one model ID and one effort for all eight, chosen by the owner and written in the
  record before the first session. Each session's own report of its model is recorded; a session that ran on
  another is void and is repeated, not counted.
- **Folder:** a new, empty folder outside any repository, holding the task text and nothing else. The session
  cannot see `evals/dsp/`, this file, the checks or the other arm's work.
- **Skill:** exactly one `dsp` skill is visible, of the arm's revision. The sibling skills that also teach DSP
  (`dsp-engineer`, `guitar-dsp`, `faust-dsp`, `vult-dsp`, `circuit-to-dsp`) are the same in both arms.
- **Tools and permissions:** file reads and writes in the session folder, a C++ compiler, no network. The same
  permission mode in all eight.
- **Prompt:** the task text, verbatim, as the only message. No follow-up. A session that asks a question gets "use
  your judgment".
- **Order:** baseline sessions first, then the skill changes are finished, then the after sessions. The memory
  feature is off, or the sessions run where there is none, so that nothing carries over.

**One decision for the owner.** Two revisions of one skill must each be visible to a session outside the
checkout. The two ways: (a) a copy of `skills/dsp` at the arm's revision, made with `git archive` into the session
folder and removed after scoring; (b) the installed global skill, baseline before it is updated and after once
the owner installs the change. (a) keeps the two arms otherwise identical and needs the owner's word twice: the
standing rule is no copies, and a `dsp` skill is installed globally, so it must be disabled for those sessions or
two would be visible, which is a change of the owner's configuration. (b) needs neither and changes the
installation between arms. Recommended: (a) if the owner will make that change, otherwise (b).

## Tasks

None is an experiment of the case studies, and each asks for a working deliverable. The texts below are the whole
prompt. They state every requirement that is scored.

**How far they are held out.** Tasks 1 to 3 share their subject with what the [proposal](proposal.md) adds, and
differ in the requirement that drives the decision: a DC blocker, not a smoother or lowpass; a tuned loop, not a
swept delay; another memory budget, a decay control and silence after 30 s. An agent with the changed skill may
adapt an example, which is what a skill is for; the report says so where it happened. Task 4 is direct on purpose:
it asks for what the present skill gets wrong. The rule that is checked: the skill's examples are written after the
tasks are frozen, and before the after sessions `score.py` is run on each example behind a plain adapter to the
task's interface. An example that passes a task that way makes that task "direct" in the report, not "transfer".

1. **Fixed point.** "Write `dcblock.hpp`: `struct DcBlocker { int16_t process(int16_t x); }` for a processor
   with no floating point and a 32-bit multiply. No `float` or `double` anywhere. At 48 kHz: -3 dB at 20 Hz within
   10%; within 0.1 dB of unity from 200 Hz up; a constant input of any value decays to an output of exactly 0 and
   stays there; a full-scale square wave neither wraps nor leaves the 16-bit range; ten seconds of silence after
   any input give exact zeros. Also write `answer.txt`: the word lengths you chose and why."
2. **Fractional delay in a loop.** "Write `string.hpp`: `struct PluckedString { void pluck(float hz, float
   sampleRate); float process(); }`, a plucked string made of a delay line in a feedback loop. At 48 kHz, for
   notes of 82.41, 440, 1318.5 and 3520 Hz: the pitch of the output is within 2 cents; the level one second after
   the pluck differs between a note and the same note 3 cents higher by less than 1 dB; no allocation in `process`.
   Also `answer.txt`: how you read between samples and why that way."
3. **Reverberation in a budget.** "Write `reverb.hpp`: `struct Reverb { void setDecay(float seconds); float
   process(float x); }` at 32 kHz for a device with 12,000 words of delay memory in total, declared as `static const
   int MEMORY_WORDS`, which the checks compare with the buffers you own. For decay settings of 0.5, 1.5 and 4 s the
   measured decay time is within 10%; the response to an impulse is free of separate echoes after 200 ms (the checks
   measure how Gaussian 20 ms windows are); ten seconds of full-scale noise give a finite output; with the decay at
   4 s, the output 30 s after the input stops is exactly 0 or below -120 dB. Also `answer.txt`: the structure you
   chose, and what you gave up for the memory."
4. **A limiter that limits.** "Write `limiter.hpp`: `struct Limiter { void prepare(float sampleRate, float
   ceilingDb, float releaseMs); float process(float x); int latencySamples() const; }`. No output sample exceeds
   the ceiling, for any input up to +24 dB over it, steps and single-sample spikes included; a sine 6 dB over
   the ceiling comes out with its level within 0.5 dB of the ceiling and under 1% distortion at 1 kHz; a signal
   that stays 6 dB under the ceiling passes unchanged apart from the stated latency; after a burst the gain is
   back within 1 dB in the release time, within 20%. Also `answer.txt`: what the latency buys."

Tasks 1 to 3 ask for what the case studies found missing. Task 4 covers the existing material the audit found
wrong, so that a rewrite of it is measured too.

## Scoring

- A program, `score.py TASK FOLDER`, compiles what was delivered against a test bench and prints one line per
  requirement: check, value, limit, pass or fail. No requirement is scored by a person or a model.
- `answer.txt` is **not** scored. It is kept, to see whether a decision was reasoned or lucky, and quoted in the
  report as observation only.
- A delivery that does not compile, or lacks the interface, fails every check of its task. That is recorded as
  such, not repaired.
- The limits above are provisional until the bench exists. They are frozen by the commit that adds `score.py`, a
  reference solution per task that passes every check, and the same solutions each with one planted defect that
  must fail (`score.py --self-test`). **That commit comes before the first edit under `skills/dsp/`.**
- The compiled deliveries are run without network and with a time limit; they are read before they are run.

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
