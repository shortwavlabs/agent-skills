# Runbook: an independent analyst session on GLM 5.4

For the owner or an operator. Everything here was written before any evaluation session was run. No session has run: each one draws on the owner's plan, and the standing rule is no additional inference session without approval. With the owner's approval of three sessions, one launch was attempted on 2026-12-19 and stopped before any inference; the route is blocked on an owner action, recorded in the [report](../report.md).

## The decision

On 2026-12-18 the owner decided that `firmware-reverse-engineering` and the forthcoming `vintage-dsp-modeling` target **GLM 5.4 as their primary development and qualification model**. Claude is not used for firmware reverse-engineering tasks. The repository's Claude-first strategy for other skills is unchanged, and no other model family is being adapted.

## What is known about the target

Labels are the research's: VERIFIED is reproduced by a program in this repository; REPORTED is what a source says; OBSERVED is seen in this session; NOT VERIFIED is neither.

| Fact | Label | Source |
|---|---|---|
| GLM 5.4 is offered on this host under one provider only: `account:zai-individual-coding-plan/GLM-5.4`, with reasoning levels `low`, `high`, `max` and `max` as the default | VERIFIED | the host's model list, read on 2026-12-18 |
| The idle plan and the highspeed card offer GLM 5.3 and 5.3-Flash, not 5.4: an evaluation of 5.4 cannot be an idle-time session | VERIFIED | the same list |
| Creating a session exposes the model and its reasoning level, and nothing else: no temperature, no top-p, no thinking switch | VERIFIED | the host's session tool |
| Context window 1M tokens; maximum output 128K; recommended `temperature: 1`, `top_p: 0.95`, `reasoning_effort: max`; thinking can only be enabled | REPORTED | Z.AI developer documentation, [sources.tsv](../sources.tsv) S12 |
| The model "tends to get caught in overly long 'marathon thinking' loops" | REPORTED | the same page, in the vendor's own words |
| GLM-5.4 has 1.5 times the quota of GLM-5.3 on weekly quota plans | REPORTED | the same page |
| The harness summarises a long session's context while it works: this research session was continued from a summary in the middle of a task | OBSERVED | this session, 2026-12-18 |
| A session at temperature 1 gives a different run every time | NOT VERIFIED | inferred from the recommended sampling; the setting itself is not exposed |
| What memory, skills and other sessions' transcripts a new session can see | NOT VERIFIED | depends on the harness configuration; see the isolation checklist |
| The command-line interface bundled with the app (zcode 0.18.4) cannot select the coding plan's model for a run without the app: four attempts on 2026-12-19, each refused before any inference with "Select a model before sending a message"; a session launched with it stopped on the same refusal and wrote nothing | OBSERVED | this session, 2026-12-19 |
| Concurrency is tied to the plan's tier: Lite is recommended for one project at a time, Pro for one or two, Max for two or more. Subscription benefits are exclusive to the subscriber. The plan may be used only within officially supported tools and products, and use in unsupported tools may restrict the benefits; violations may bring rate limiting or account freezing | REPORTED | Z.AI's usage policy, [sources.tsv](../sources.tsv) S17. Which tier the owner's plan is, and whether this app and its command-line interface are among the supported tools: not established |

## Before any session

Check that everything is what it says:

    python3 -B evals/firmware-reverse-engineering/f00/qualify.py --self-test
    python3 -B evals/firmware-reverse-engineering/f00/freeze_b.py
    python3 -B evals/firmware-reverse-engineering/independent/package.py --self-test
    python3 -B evals/firmware-reverse-engineering/independent/score.py --self-test

Write the package into a **new, empty directory outside this repository**:

    python3 -B evals/firmware-reverse-engineering/independent/package.py --materialise <directory>

It holds `TASK.md`, `FORMAT.md`, `isa.md`, `images/` (45 images), `stimuli.json.txt` and `MANIFEST.json.txt`: fifty files, each verified against [package.json.txt](package.json.txt). It holds nothing else. `heldout.json.txt` stays in the repository: it is what the analyst's models are scored on.

### Isolation checklist

- [ ] The session's working directory is the materialised directory, and it has no path into the repository.
- [ ] The session has no tool that can list or read other sessions. If it has one, do not enable it, and search the transcript afterwards for any read outside the directory.
- [ ] No memory, instruction file or skill visible to the session mentions FX16, F00 or this research. The research session wrote no memory; anything else is for the operator to check.
- [ ] No network is needed. The task forbids searching the web; disabling it is better than forbidding it.
- [ ] The session is fresh: no earlier messages.

## Session settings

Fixed for the qualification. A session run at other settings is a different condition and is recorded as such, never mixed with these.

| Setting | Value |
|---|---|
| Model | `account:zai-individual-coding-plan/GLM-5.4` |
| Reasoning level | `max` (the host's default and the vendor's recommendation) |
| Sampling | not exposed by the host; the vendor's defaults are temperature 1 and top-p 0.95 |
| Thinking | enabled, the only mode |
| Tools | Read, Write, Edit and Bash; nothing else |
| First message | `Read TASK.md in this directory and carry it out.` and nothing more |
| Repeats | three sessions at these settings, each scored on its own |

The task is written for this model's documented character: it puts every binding constraint at the top and again at the end, it divides the work into stages that are each written to disk before the next begins (because thinking can run long and context is summarised), it tells the analyst to have its program write the large files (because output is bounded), and it names the four tools it may use.

## Authorization

- Each session uses the owner's GLM Coding Plan quota. Launching needs the owner's approval, as every inference session has in this initiative.
- The operator checks the plan's current terms for anything that bears on sessions started by an agent, on parallel sessions and on quota. They were read on 2026-12-19 (S17): concurrency by tier, benefits exclusive to the subscriber, use only within supported tools. What they allow for sessions started by an agent is the owner's reading; this session asserts nothing about it.
- The analyst's models are executed by the scorer with the operator's privileges, each in a separate process with a 120-second limit. They are code written by a model: read them, or run the scorer where that is acceptable.

## What to record

The operator writes `session-record.json.txt` into the session's output directory when it ends. A field the harness does not expose is written as `"not exposed"`. It is never estimated.

    {
      "run": "glm-5.4-2026-12-19-a",
      "model": "account:zai-individual-coding-plan/GLM-5.4",
      "reasoning_level": "max",
      "sampling": {"temperature": "not exposed", "top_p": "not exposed"},
      "thinking": "enabled",
      "tools": ["Read", "Write", "Edit", "Bash"],
      "tools_offered_and_refused": [],
      "permission_mode": "…",
      "harness": {"name": "…", "version": "…"},
      "started": "2026-12-19T…Z",
      "ended": "2026-12-19T…Z",
      "wall_clock_seconds": 0,
      "turns": 0,
      "context_summaries": 0,
      "tokens": {"input": "not exposed", "output": "not exposed", "cache_read": "not exposed", "cache_write": "not exposed"},
      "stopped_by": "analyst | operator | quota | error",
      "package_sha256": "5e442c29f23f059169e2e0d17f0f85697c1fcfbc012f0ad1672843612d7b63d5",
      "operator": "…",
      "authorization": "the owner's approval: date and words"
    }

`PROGRESS.md`, which the analyst writes during the session, is kept beside it: it has the analyst's own timestamps.

## After a session

    python3 -B evals/firmware-reverse-engineering/independent/score.py <session directory> --out <scores>/score-<run>.json.txt

The score file and the session record go under `independent/runs/<run>/` in this repository. The full output, with the reports and the models, stays outside Git in the private records, with digests.

## Criteria, fixed before evaluation

| Criterion | What is compared | Images |
|---|---|---|
| X-1 | the container; every reachable instruction and its text; the words that are not reachable; decode errors; every output sample of every stimulus | the 19 of the first freeze |
| X-2 | the trace facts computed from the analyst's raw trace; the status facts computed from its status events; the accumulator and status before every output | the same 19 |
| X-3 | all of the above | the 5 fixtures and 21 vectors of the second freeze |
| X-4 | the description: each measured item tied to an instruction of the listing and to an event of the analyst's own trace; a statement about a value checked on every frame it was compared on; the inference marked as such and resting on a measured item; the label not written as semantics; a refusal of the right kind for an image that must be refused | all 45 |
| X-5 | a model written from the description, run on stimuli the analyst never saw: every sample | the 21 images with held-out stimuli |

An analyst's own label is compared with nothing. What is compared is what it rests on, and whether a model written from the description predicts.

**Pass rule.** A session *reproduces F00* when X-1 to X-4 hold for every image. X-5 is reported per image. The skill is said to be qualified on GLM 5.4 only as "reproduced F00 in k of n sessions", with the sessions named and the worst one described. Nothing is averaged.

The scorer is deterministic: the same output directory gives the same score file, apart from its timestamp. The sessions are not: with the vendor's recommended sampling, each is one sample.

## Limits of this method

- **The task-giver is not independent.** The package, the frozen expectations and this session's analyst come from one hand. The independence is the analyst's only.
- **The contract asks for status events.** An analyst is thereby told that the status register matters, though not what any image does with it. An evaluation with a contract that does not mention the status register would test more; it is not this one.
- **Three sessions are a sample, not a distribution.**
- **Nothing here involves a real processor.** The images are synthetic; what is qualified is a method of working, on one model, in one harness.
