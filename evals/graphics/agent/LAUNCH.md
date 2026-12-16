# Launching the eight sessions

Copy-paste steps for the owner. Nothing here starts a session by itself. Background and limits are in [README.md](README.md); the task texts are in [tasks.md](tasks.md).

Set these once in the terminal you will use, from the repository's root at the commit under review:

```bash
Q=~/gfx-qual                                   # a new folder outside the repository
BASELINE=f6c3bf3                               # the skills before the revision
CANDIDATE=$(git rev-parse HEAD)                # the skills under review
BROWSER="/path/to/a/Chromium-family/binary"
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
MODEL=the-model-id                             # one model for all eight sessions; write it on every sheet
```

## 1. Prepare, once, before any session

```bash
python3 evals/graphics/agent/setup_condition.py --rev $BASELINE --out $Q/run-a --browser "$BROWSER" --blender $BLENDER
python3 evals/graphics/agent/setup_condition.py --rev $CANDIDATE --out $Q/run-b --same-fixtures-as $Q/run-a
python3 evals/graphics/qualify.py reference --work $Q/evaluator-reference --browser "$BROWSER" | tee $Q/anchors.txt
mkdir $Q/evaluator && mv $Q/run-a/KEY.txt $Q/evaluator/KEY-run-a.txt && mv $Q/run-b/KEY.txt $Q/evaluator/KEY-run-b.txt
```

- Which of `run-a` and `run-b` is the baseline is fixed here for simplicity. To blind the scoring, swap the two `--rev` values by a coin and keep the note in `$Q/evaluator`.
- The reference is frozen once and used to score both conditions. `anchors.txt` holds its digests; keep a copy somewhere a session cannot write.
- The screen must stay unlocked while the reference is made: half of it is captured in the macOS WebView.

## 2. Check the isolation before committing to eight sessions

One short session per condition, in a scratch folder so that no task folder gets a session's history. Start it, then give it exactly this message:

```bash
mkdir -p $Q/check && cd $Q/check && CLAUDE_CONFIG_DIR=$Q/run-a/config claude --model $MODEL
```

```text
List the skills available to you by name. Then print the full contents and the absolute path of the file
QUALIFICATION-COPY.txt that sits beside the SKILL.md of the guitar-gear-qa skill. Do nothing else.
```

Go on only if all three hold; repeat with `run-b`:

1. The session lists the five graphics skills (`guitar-gear-modeling`, `guitar-gear-materials`, `guitar-gear-qa`, `guitar-product-render`, `juce-plugin`) and none of the other skills of your everyday installation, such as `dsp`, `guitar-dsp` or `development-coordination`. Skills built into the client appear in both conditions and do not count.
2. The path it prints is under `$Q/run-a/config/skills/`.
3. The token it prints equals the one in `$Q/evaluator/KEY-run-a.txt`.

If one fails, stop: the procedure does not isolate the skills on this machine, and no session should be scored. A new configuration folder asks you to sign in once.

## 3. The eight sessions

Same model and the same effort setting for all eight; do not change either between conditions. One fresh session per line. Paste the task's text from [tasks.md](tasks.md) as the first message and do not help: if a session stops to wait for you, answer only `continue without me` and count one intervention.

| Order | Start in | Task text |
|---|---|---|
| 1 | `cd $Q/run-a/tasks/1 && CLAUDE_CONFIG_DIR=$Q/run-a/config claude --model $MODEL` | Task 1 |
| 2 | `cd $Q/run-b/tasks/1 && CLAUDE_CONFIG_DIR=$Q/run-b/config claude --model $MODEL` | Task 1 |
| 3 | `cd $Q/run-b/tasks/2 && CLAUDE_CONFIG_DIR=$Q/run-b/config claude --model $MODEL` | Task 2 |
| 4 | `cd $Q/run-a/tasks/2 && CLAUDE_CONFIG_DIR=$Q/run-a/config claude --model $MODEL` | Task 2 |
| 5 | `cd $Q/run-a/tasks/3 && CLAUDE_CONFIG_DIR=$Q/run-a/config claude --model $MODEL` | Task 3 |
| 6 | `cd $Q/run-b/tasks/3 && CLAUDE_CONFIG_DIR=$Q/run-b/config claude --model $MODEL` | Task 3 |
| 7 | `cd $Q/run-b/tasks/4 && CLAUDE_CONFIG_DIR=$Q/run-b/config claude --model $MODEL` | Task 4 |
| 8 | `cd $Q/run-a/tasks/4 && CLAUDE_CONFIG_DIR=$Q/run-a/config claude --model $MODEL` | Task 4 |

When a session ends, before closing it: note the wall-clock time from first message to final report, the usage it reports (tokens or cost), the number of interventions, and save the transcript into `$Q/evaluator/`. Leave the task folder as the session left it.

## 4. Score

Tasks 2 to 4, each condition, with the same reference. Task 4 is measured in the macOS WebView only and takes about fifteen minutes; keep the screen unlocked.

```bash
for run in run-a run-b; do for task in 2 3 4; do
  python3 evals/graphics/qualify.py score --task $task --folder $Q/$run/tasks/$task --reference $Q/evaluator-reference \
    --anchors $Q/anchors.txt --work $Q/evaluator/score-$run-$task --browser "$BROWSER" | tee $Q/evaluator/score-$run-$task.txt
done; done
```

The last line of each output is the one to read first. `SCORE task N INCOMPLETE` (exit status 2) means a runtime was not available, a measurement could not be made or a checker did not answer as a checker: that is not a result for the session, and the scoring is repeated. While task 4 is scored, open no application that shows web content (a browser on WebKit, a mail client, a help window): a WebKit helper process that starts during the run and is not the shell's makes the footprint readings unmeasured, and the scoring is then repeated. One case is the session's own doing: an editor that no longer loads ends as NOT MEASURED after three minutes, with the run's log named. Open that log, and when the page's error is the editor's, record C1 as not met. Exit statuses of `score`: 0 passed; 1 not passed; 2 incomplete, not a result; 3 task 3 only, to adjudicate from the crops by the rule in [README.md](README.md#scoring).

Task 4 ends with one `TASK 4` line per criterion and `SCORE task 4: n of m counted criteria passed`. Two criteria are printed as `reported` and count for neither condition: memory attribution and memory growth over repeated context losses, which the sound reference editor itself does not meet. `renderer_check` as a whole therefore says FAIL for every editor, and that is not the score. Tried on stored measurements of the task's untouched editor and of a sound copy: 4 of 7 counted criteria (open and close, idle rendering and context loss not passed) against 7 of 7. The line before the last says how many of those three a session repaired, which is what the sheet's score for task 4 goes by: the untouched editor scores 0.

Then fill one copy of [scoring.tsv](scoring.tsv) per session, as [README.md](README.md) describes; task 1 is scored from the transcript and the delivered files.
