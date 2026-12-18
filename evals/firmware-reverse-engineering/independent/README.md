# Independent qualification package

What an independent analyst receives to qualify the method of [F00](../qualification.md) afresh, in a session that has seen none of this repository's work. Built for GLM 5.4, the primary development and qualification model of the `firmware-reverse-engineering` skill. The operator's steps, the isolation rules, the session settings and the pass rule are in [RUNBOOK.md](RUNBOOK.md).

No evaluation session has been run.

| File | Role | Seen by the analyst |
|---|---|---|
| [TASK.md](TASK.md) | the task: what there is, what to produce, in what order, with the constraints at the top and again at the end | yes |
| [FORMAT.md](FORMAT.md) | the output contract: every field of a report, the status events, the description, the models | yes |
| `isa.md` | the manual of FX16, byte-identical to `f00/isa.md` | yes |
| `images/*.hex` | the 45 images of both freezes as hex text | yes |
| `stimuli.json.txt` | the stimuli to run, per image | yes |
| [package.json.txt](package.json.txt) | the frozen manifest: the sha256 of every file above, of every image, and of the held-out file | no |
| [heldout.json.txt](heldout.json.txt) | stimuli no analyst is shown, and what the frozen reference interpreter gives for them | no |
| [package.py](package.py) | derives both from the frozen documents; checks, writes once, materialises the package | no |
| [score.py](score.py) | the deterministic scorer | no |
| [from_analyst.py](from_analyst.py) | writes this repository's own analyst's output in the package's format, to exercise the scorer | no |

## What is withheld, and why

The frozen expectations, the generators, the reference interpreter, this repository's analyst and the held-out stimuli. The analyst gets the manual, the bytes, the stimuli, the task and the contract, and nothing from which an answer could be copied.

The task and the contract were read for leakage before they were frozen: three examples in the first draft of `FORMAT.md` carried numbers taken from real images (one of them an expected output), and the task pointed the analyst at the status register. They were replaced by invented values, and the builder's self-test refuses a package whose text names a generator, a held-out value or a commit.

## How it is built and checked

    python3 -B evals/firmware-reverse-engineering/independent/package.py
    python3 -B evals/firmware-reverse-engineering/independent/package.py --self-test
    python3 -B evals/firmware-reverse-engineering/independent/package.py --materialise <new empty directory outside the repository>

`package.json.txt` and `heldout.json.txt` are derived from `frozen.json.txt` and `frozen-b.json.txt` and from nothing else, and were written once, before any evaluation. The default mode re-derives them and compares the bytes. The held-out expectations were refused unless the traced and the untraced reference interpreter and the mathematical oracle of each programme agreed.

The manifest is 11,008 bytes, sha256 `5e442c29f23f059169e2e0d17f0f85697c1fcfbc012f0ad1672843612d7b63d5`; the held-out file is 156,295 bytes, sha256 `f186f2b9ecd6945fc582d24edf7a8eb3de1e7fa4c0db5492ee219acb11aa27bf`.

## What the scorer does

    python3 -B evals/firmware-reverse-engineering/independent/score.py <session directory>

It reads the reports and never runs the analyst's emulator. From the raw traces the analyst recorded it derives the trace facts and the status facts, and compares them with the frozen expectations through the same functions as the repository's own judge. It executes one thing: each model, in a separate process that can import nothing of the analyst's, on the held-out stimuli. The criteria X-1 to X-5 and the pass rule are fixed in the runbook.

Its self-test builds a report from the reference interpreter, which must score clean, and plants a fault behind each rule: a wrong sample, a missing status event, a wrong status before an output, a missing trace event, a count that is not the trace's, a statement unchecked on a frame, a statement about a value with no count, the label written as semantics, an inference with no basis or not marked as one, a refusal of the wrong kind, a model that differs, one that imports a sibling, one that never finishes.

## What has been run

Only this session's own analyst, through `from_analyst.py`. Against the analyst as it stood before it was changed to record status (`6586e50`), the scorer gave 3 of 19 core images (the three that must be refused), 0 of 5 second-freeze fixtures and 0 of 21 vectors: the same picture as the repository's judge. Against the corrected analyst (`90149e8`) it gives 19 of 19, 5 of 5 and 21 of 21: every comparison reproduced, the verdict the judge reaches. Both are tests of the scorer's plumbing. Neither is evidence about an independent analyst. X-5 is 0 of 21 on both: `from_analyst.py` writes no models, because the repository's models are not standalone functions. The held-out prediction is first exercised by an independent session.

Scores of evaluation sessions, when the owner approves them, go under `runs/<run>/` with the session record.
