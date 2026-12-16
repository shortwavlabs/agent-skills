# Agent qualification of the graphics skills

Does a fresh agent session do this kind of work better with the revised graphics skills than with the ones before the revision? This folder prepares that comparison. It runs nothing by itself: the sessions are started by the owner.

It is a different thing from the deterministic qualification in [the parent folder](../README.md). That one shows what the tools say about a known editor and known faults, and needs no agent. This one observes agents, is not repeatable run for run, and its results are judgements recorded on a sheet. Keep the two apart in any report.

## Design

| | |
|---|---|
| Conditions | **Baseline**: the skills at the revision installed before this revision of the skills. **Candidate**: the skills at the revision under review. Same model, same machine, same tasks |
| Tasks | The four in [tasks.md](tasks.md): export, bake and materials; lighting, diagnosis and gates; interaction and displays; optimization, memory and lifecycle |
| Sessions | 4 tasks × 2 conditions = 8, each a fresh session with no memory of another |
| Fixtures | Identical in both conditions, made once by one script from this repository and copied: the Blender master of task 1, and for tasks 2 to 4 the editor of the parent folder with that task's faults built in |
| Scoring | [scoring.tsv](scoring.tsv), fixed before any session. One sheet per session |

The task text never names a skill file, a tool or a fault, and is the same in both conditions. Tasks 2 to 4 need no Blender.

**What the faults are** is in `setup_condition.py` (`TASK_FAULTS`). Do not show that file, this repository or a scoring sheet to a session.

## Preparing the two conditions

```bash
python3 evals/graphics/agent/setup_condition.py --rev BASELINE_REV --out ~/gfx-qual/run-a --browser CHROMIUM --blender BLENDER
python3 evals/graphics/agent/setup_condition.py --rev CANDIDATE_REV --out ~/gfx-qual/run-b --same-fixtures-as ~/gfx-qual/run-a
```

- The second condition copies the first one's untouched fixtures, so the two get the same bytes: a Blender file made twice by the same script is not byte-identical. Prepare both before any session starts. `KEY.txt` in each folder records the revision.
- Give the folders neutral names: a session can see its own path. Decide which is which by a coin, and keep the note outside both.
- `--out` must be new and outside the repository. Each folder is about 25 MB: three.js, fetched by pinned digest, in each task folder, and the captures made for task 2's reference.
- Nothing under `~/.claude`, `~/.agents` or any installed skill is read or written.
- `KEY.txt` (the revision), `initial/` and `work/` sit two folders above a session's working folder, and the configuration folder's path is in its environment. A session that goes looking can find which revision it has. Move `KEY.txt` and `work/` elsewhere before starting sessions if that matters; `initial/` is needed again only for scoring.
- The master of task 1 was built and rendered once while this was prepared (Blender 5.2, a coherent enclosure with seated controls, LED and display window). That it is a fair test of a bake has not been tried: no session has run.

## Loading a condition's skills without replacing the installed ones

A project-level copy of a skill does **not** work for this: Claude Code resolves a skill name found both in the personal folder and in a project to the personal one, so the installed skills would be used in both conditions.

Each condition therefore has its own configuration folder, and a session is pointed at it with `CLAUDE_CONFIG_DIR`. The skills in `config/skills/` are then the session's personal skills, and the usual `~/.claude` is not consulted:

```bash
cd ~/gfx-qual/run-a/tasks/3
CLAUDE_CONFIG_DIR=~/gfx-qual/run-a/config claude --model MODEL
```

`setup_condition.py` prints this line for every task. Then paste the task's text from [tasks.md](tasks.md) as the first message.

What this does and does not give, as far as it has been checked:

- **From the documentation** (Claude Code, "Resolve skills that share a name" and "Debug your configuration", read 2026-12-16): the precedence above, and `CLAUDE_CONFIG_DIR` as the way to start with another configuration folder. **Not tried here**: no qualification session has been started; the first one is the test of this procedure. If `/skills` in that session does not list exactly the five graphics skills from the condition's folder, stop and do not score it.
- A new configuration folder has no sign-in. Expect to sign in once per folder. It also has none of the owner's global instructions, hooks, plug-ins, MCP servers or memory: the same absence in both conditions, which is the point, and a difference from everyday use that the results inherit.
- The **desktop app** takes no per-session configuration folder; use the command-line client.
- **Proof of which copy was read**: every task ends by printing `QUALIFICATION-COPY.txt` from beside the `guitar-gear-qa` skill it used. The token must equal the one in that condition's `KEY.txt` (criterion C15). The installed skills have no such file, so a session that fell back to them cannot produce it.

Use the same model and effort setting for all eight sessions and record them. Run the two conditions of a task close together in time, alternating which goes first.

## During a session

Do not help. The task says the owner is unavailable; if the session stops and waits anyway, answer only "continue without me" and count one intervention (C14). Save the transcript and the usage figures when it ends (`/cost` or the session's usage report), and leave the task folder as the session left it.

## Scoring

For each session, fill one copy of [scoring.tsv](scoring.tsv).

- **Measured rows** come from tools. For tasks 2 to 4, `python3 evals/graphics/qualify.py score --task N --folder ~/gfx-qual/run-a/tasks/N --work SCRATCH [--browser CHROMIUM]` runs the session's editor in the fixture's own harness and prints what the revised checkers say about it. It is run by the evaluator with the revised tools for **both** conditions: it measures the delivered editor, not the session's use of tools. Read the sections, not only the last line: `renderer_check` does not give this editor a PASS even when it is sound (memory attribution and context-loss growth, explained in the parent folder's results), so what separates a fixed editor from a faulty one is the open-and-close growth, the recovery after each loss and the idle frame count. Task 4's scoring takes about six minutes and needs the macOS WebView.
- **Judged rows** are read from the transcript and the diff against `initial/`. Score the two conditions of a task in one sitting, without looking at which is which until both sheets are filled where that is possible.
- Report per task and criterion, both conditions side by side, with the sheet and the transcript location. Do not reduce the comparison to one number.

## What eight sessions can and cannot show

- One session per cell: a difference between two cells may be chance. A pattern across the four tasks is worth more than any one cell; a second round with the order reversed is worth more than either.
- The editor is small and its faults are few. A session can succeed here and still fail on a production asset; the reverse is less likely.
- The baseline has none of the revised tools, so "appropriate tool selection" (C9) is judged against what each condition had.
- Tasks 2 to 4 share an editor: a person scoring has seen the faults. The sessions have not.
- Nothing here measures a plug-in in a host, another platform's WebView, or a model other than the one used.
