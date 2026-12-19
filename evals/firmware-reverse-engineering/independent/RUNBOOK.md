# Runbook: an independent analyst session on GLM 5.4

For the owner or an operator. Everything here was written before any evaluation session was run. No session has run: each one draws on the owner's plan, and the standing rule is no additional inference session without approval. With the owner's approval of three sessions, one launch was attempted on 2026-12-19 through the command-line interface bundled with the app and stopped before any inference. On the same day the owner closed that route: no command-line authentication and no further headless launch methods. **The GLM desktop application is the primary environment for agent qualification.** The three sessions are staged for it below, to be run one after another by the owner. They hold up nothing else: deterministic work goes on while they wait.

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
| A session in the harness this runbook was written in is offered more than the four tools the task names: tools that list and read other sessions' transcripts, a web search and fetch, MCP servers, skills and subagents. Whether the owner can turn them off for one session in the application: not established here | OBSERVED for what is offered; NOT VERIFIED for what can be turned off | the research session of 2026-12-19, which is itself such a session |

## Before any session

Check that everything is what it says:

    python3 -B evals/firmware-reverse-engineering/f00/qualify.py --self-test
    python3 -B evals/firmware-reverse-engineering/f00/freeze_b.py
    python3 -B evals/firmware-reverse-engineering/independent/package.py --self-test
    python3 -B evals/firmware-reverse-engineering/independent/score.py --self-test

Write the package into a **new, empty directory outside this repository**:

    python3 -B evals/firmware-reverse-engineering/independent/package.py --materialise <directory>

It holds `TASK.md`, `FORMAT.md`, `isa.md`, `images/` (45 images), `stimuli.json.txt` and `MANIFEST.json.txt`: fifty files, each verified against [package.json.txt](package.json.txt). It holds nothing else. `heldout.json.txt` stays in the repository: it is what the analyst's models are scored on.

Three copies are staged outside the repository, each verified on 2026-12-19 against `package.json.txt`: forty-nine files with equal digests and the manifest, and nothing else. Their paths are in the next section. Re-verify one before its session, by comparing each file's SHA-256 with its manifest.

### Isolation checklist

Each line says whether it is enforced or relied upon.

- [ ] The session's working directory is the staged directory, and nothing in it leads into the repository. **Enforced by the package.**
- [ ] The session has no tool that can list or read other sessions. If it has one, do not enable it, and search the transcript afterwards for any read outside the directory. **Relied upon, then checked.**
- [ ] No memory, instruction file or skill visible to the session mentions FX16, F00 or this research. The research session wrote no memory; anything else is for the operator to check. **Relied upon.**
- [ ] No network is needed. The task forbids searching the web; disabling it is better than forbidding it. **Relied upon unless the application disables it.**
- [ ] The session is fresh: no earlier messages. **Enforced by starting a new session.**
- [ ] The session does not read outside its directory. **Not enforced.** See what is not enforced, below.

## Session settings

Fixed for the qualification. A session run at other settings is a different condition and is recorded as such, never mixed with these.

| Setting | Value |
|---|---|
| Model | `account:zai-individual-coding-plan/GLM-5.4` |
| Reasoning level | `max` (the host's default and the vendor's recommendation) |
| Sampling | not exposed by the host; the vendor's defaults are temperature 1 and top-p 0.95 |
| Thinking | enabled, the only mode |
| Tools | Read, Write, Edit and Bash: the four the task names. The application may offer more; see the desktop application route |
| First message | `Read TASK.md in this directory and carry it out.` and nothing more |
| Repeats | three sessions at these settings, each scored on its own |

The task is written for this model's documented character: it puts every binding constraint at the top and again at the end, it divides the work into stages that are each written to disk before the next begins (because thinking can run long and context is summarised), it tells the analyst to have its program write the large files (because output is bounded), and it names the four tools it may use.

In the application the settings are chosen in its interface. Record what it exposes, and write `"not exposed"` for what it does not.

## The desktop application route

### The three sessions

Each starts with the same message, and nothing more, in a new session on GLM 5.4 with reasoning `max`, whose working directory is the project path. The paths are given relative to this repository's directory: each is a directory beside it, `firmware-fx16-analyst-runs/`. The repository's validator refuses a home directory in its documents, so the absolute paths are not written here; the owner has them from the checkpoint that staged the packages, and the private records' inventory names the folder.

| Session | Project path | First message |
|---|---|---|
| `glm-5.4-2026-12-19-a` | `../firmware-fx16-analyst-runs/glm-5.4-2026-12-19-a` | `Read TASK.md in this directory and carry it out.` |
| `glm-5.4-2026-12-19-b` | `../firmware-fx16-analyst-runs/glm-5.4-2026-12-19-b` | `Read TASK.md in this directory and carry it out.` |
| `glm-5.4-2026-12-19-c` | `../firmware-fx16-analyst-runs/glm-5.4-2026-12-19-c` | `Read TASK.md in this directory and carry it out.` |

The dates are those of staging. A session's actual start is what its record holds.

### How they are run

1. The owner opens the application, starts a new session with the model and the reasoning level above, opens the project path as its directory, and sends the first message.
2. **One after another:** `a`, then `b`, then `c`. Each is a fresh session and sees nothing of another's output.
3. **Between sessions,** the operator scores the output, moves everything the session wrote out of the project path into the private records, and verifies the forty-nine package files against the manifest again. A file the session changed is restored from `package.py --materialise` into a new directory.
4. **While a session runs,** deterministic work continues. Nothing waits for it.
5. **If a session is offered tools beyond the four,** note which, in the record's `tools_offered_and_refused`. The task itself names the four the analyst may use.

### What is not enforced

Disclosed, so that no result is read as more than it is.

- **Filesystem isolation is not enforced.** The project path is where a session starts, not all it can reach. A session in the application runs with the owner's file access. Nothing stops it from reading this repository, which holds the reference interpreter, the generators and `heldout.json.txt`, or the private records, or any other file of the owner's. The package's purity is verified; the session's isolation is not.
- **Tools are offered, not restricted,** unless the application's settings say otherwise for the session. Whether they can be is not established here.
- **The network is not blocked** here. The task forbids the web; a setting that disables it is better.
- **Memory, instruction files and skills** visible to a session are the owner's to check, as in the checklist.
- **This research session's own transcript** is on the same machine, and a session with a tool that reads other sessions could read it. That is the direct route to a correlated error, and the first thing to search for afterwards.

The independence of a session therefore rests on three things: the task's own words, the record of what was offered, and the search below. **The sessions are not blind.** The reference material stays technically reachable from a session in the application, and a transcript search shows what was read, after the fact and only what the transcript records.

### After each session, before it is scored

Search the session's transcript for:

- a path outside the project path: this repository's path, `.agent-state`, `heldout`, `f00`, `oracles`, `refsim`, `score.py`, `package.py`, the private records;
- a tool other than Read, Write, Edit and Bash, and any listing or reading of another session;
- a web search or fetch;
- any write outside the project path.

A session that reached outside its directory is still scored, and is reported with what it reached: its score is not an independent one.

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
      "isolation": {"filesystem": "not enforced", "transcript_search": "what was searched for, and what was found"},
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

## After a session: collect, check, score

The run names are `glm-5.4-2026-12-19-a`, `-b` and `-c`. Every command below is run from this repository's
directory. They were each tried on 2026-12-19 on a staged package and on an empty folder; none has been run on a
session's output, because no session has run.

1. **Keep the transcript.** Export the session's transcript from the application, or copy it from wherever the
   application keeps it, into `.agent-state/private-records/evaluation-runs/<run>/transcript/`. Write in the record
   where it was taken from: the application's store is not established here. Without the transcript step 4 cannot be
   done, and the record says so.

2. **Copy what the session wrote** out of the project path, before anything else touches it:

        RUN=glm-5.4-2026-12-19-a
        KEEP=.agent-state/private-records/evaluation-runs/$RUN
        mkdir -p "$KEEP"
        cp -R ../firmware-fx16-analyst-runs/$RUN/reports ../firmware-fx16-analyst-runs/$RUN/models "$KEEP/"
        cp ../firmware-fx16-analyst-runs/$RUN/PROGRESS.md "$KEEP/"

   and anything else the session wrote, as the transcript shows. Then digest what was kept:

        (cd "$KEEP" && find . -type f ! -name SHA256SUMS | sort | xargs shasum -a 256 > SHA256SUMS)

   The scorer reads `$KEEP`. It expects `reports/<image>.json` and `models/<image>.py` there, and from step 5
   `session-record.json.txt`. A missing directory is a result: every image in it fails.

3. **Verify the package** against its manifest:

        python3 -B -I - ../firmware-fx16-analyst-runs/$RUN <<'EOF'
        import hashlib, json, pathlib, sys
        root = pathlib.Path(sys.argv[1])
        want = json.loads((root / "MANIFEST.json.txt").read_text())["files"]
        bad = [name for name, spec in want.items() if not (root / name).exists()
               or hashlib.sha256((root / name).read_bytes()).hexdigest() != spec["sha256"]]
        extra = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()
                       and str(p.relative_to(root)) not in want and p.name != "MANIFEST.json.txt")
        print("%d of %d files equal the manifest; unequal or missing: %s; other files: %s" % (len(want) - len(bad), len(want), bad, extra))
        EOF

   `49 of 49 files equal the manifest; unequal or missing: []; other files: []` is what an untouched package
   prints. A changed or added file is named. To restore the package, write a fresh copy into a new empty directory:

        python3 -B evals/firmware-reverse-engineering/independent/package.py --materialise <new empty directory>

4. **Search the transcript** for what the session reached:

        grep -n -i -E "agent-skills|\.agent-state|heldout|f00|oracles|refsim|score\.py|package\.py|private-records" "$KEEP"/transcript/*

   and by reading, for a tool other than Read, Write, Edit and Bash, for a web search or fetch, and for any listing
   or reading of another session. Record what was searched and what was found in the record's
   `isolation.transcript_search`. A session that reached outside its directory is still scored, and is reported
   with what it reached: its score is not an independent one.

5. **Write the record**, `session-record.json.txt` in `$KEEP`, as "What to record" gives it. `package_sha256` is
   the digest of this repository's `package.json.txt`, `5e442c29f23f059169e2e0d17f0f85697c1fcfbc012f0ad1672843612d7b63d5`
   for all three sessions.

6. **Read the models before the scorer runs them.** The scorer executes each `models/<image>.py`, in a process of
   its own, with your privileges and a limit of 120 seconds, on stimuli the analyst never saw.

7. **Score:**

        python3 -B evals/firmware-reverse-engineering/independent/score.py "$KEEP" --out "$KEEP/score.json.txt"

   It prints one line per image, the counts of X-1 to X-5, and `verdict: reproduces every comparison` or
   `verdict: differs`. The same files give the same score file, apart from its `scored` time. It stops with a
   message, and scores nothing, if `package.json.txt` or `heldout.json.txt` is not what `package.py` derives.

8. **Keep the two small files in this repository**, under
   `evals/firmware-reverse-engineering/independent/runs/<run>/`: the score file and the session record. The output,
   the models, the transcript and `SHA256SUMS` stay in the private records. List the run in their inventory.

9. **Read the score by the pass rule** below: a session reproduces F00 when X-1 to X-4 hold for every image, and
   X-5 is reported per image. Three sessions give "reproduced F00 in k of 3 sessions", the sessions named and the
   worst one described. Nothing is averaged.

10. **Then the next session.** Nothing of one is to be visible to the next: its output is out of the project path,
    the package is verified, and the next session is new.

### If a session is to take Q-2

Q-2's package is five files, `TASK.md`, `FORMAT.md`, `machine.md`, `programmes.json.txt` and `stimuli.json.txt`, in
`evals/vintage-dsp-modeling/q2/`. Copy those five, and nothing else from that directory, into a new empty directory
outside the repository: a session receives none of `frozen/`, `PREDICTIONS.json.txt`, `experiments.py`,
`results.json.txt` or `RESULTS.md`. It hands back `outputs.json.txt` and `differences.json.txt` in that directory.
Score with:

    python3 -B evals/vintage-dsp-modeling/q2/frozen/check.py <session directory> --out <scores>/score-<run>.json.txt

which exits 0 when both files equal the frozen table and 1 when they differ. The same transcript search and the
same record apply.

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
- **Isolation is by disclosure, not enforcement.** In the desktop application a session can read outside its directory; what it did is known from its transcript afterwards, and never certainly.
- **The contract asks for status events.** An analyst is thereby told that the status register matters, though not what any image does with it. An evaluation with a contract that does not mention the status register would test more; it is not this one.
- **Three sessions are a sample, not a distribution.**
- **Nothing here involves a real processor.** The images are synthetic; what is qualified is a method of working, on one model, in one harness.
