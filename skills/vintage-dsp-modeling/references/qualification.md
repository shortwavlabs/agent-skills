# Qualification

What has and has not been tested of this skill, and of GLM 5.4 on it; and how a modelling task is scored.

## The decision

On 2026-12-18 the owner named GLM 5.4 as the primary development and qualification model of this skill and of
`firmware-reverse-engineering`:

- GLM-specific prompting, context management and tool workflows.
- Independent analyst evaluations in fresh, isolated GLM sessions.
- Tasks, reference solutions and scoring criteria frozen before evaluation.
- Deterministic verification preferred over subjective agent assessments.
- Model version, inference settings, tool availability, token consumption and execution time recorded.
- Claude is not used for firmware reverse-engineering tasks. The Claude-first strategy of unrelated skills is
  unchanged. No broader multi-model adaptation is begun.

## Status, 2026-12-19

| | |
|---|---|
| Development | Written in a session on GLM 5.4 |
| Qualification | **Not begun.** No independent evaluation session has been run for this skill, and no step below has been run |

## The five steps

| Step | Task given | What proves it | Status |
|---|---|---|---|
| Q-1 | Given a programme's description and its arithmetic rules, write a model | Frozen outputs, sample for sample, on stimuli the model never saw | The task exists in the research record's independent package. Not run |
| Q-2 | Given a machine's arithmetic and a programme written for it, say which rounding, overflow and control-rate choices change the output, and by how much | A table of differences frozen beforehand; each confirmed or corrected with its cause | Not built. The synthetic processor's 21 arithmetic vectors to build it on are committed |
| Q-3 | Given a service manual's description of a processing element, derive a model | Predictions written by hand and committed before any model runs | Not begun. The H3000 service manual is in the private record; documentation only, no binary |
| Q-4 | Given recovered microcode, replace the restated model's assumptions with the programme's own | The restated model's behaviours confirmed or corrected | Waits on the MIDIverb binary study, which waits on seven authorization points in the research record |
| Q-5 | Given measurements of a real unit, grade a model EXACT, DERIVED or APPROXIMATED | Agreement within tolerances frozen before the model is fitted | Needs hardware and a unit. Neither is in hand |

## For every step

- The pass rule and the criteria are written and committed first.
- Sessions are repeated, each scored on its own.
- A model that fails its criterion is a finding. The criterion is not moved.
- Each session is fresh and isolated. It sees the task and its inputs, and nothing else: not the reference solution,
  not another session's output, not the development record.
- Recorded for each session: the model and its version, the reasoning setting, the tools available, the tokens
  consumed, the duration, the result.
- The runbook for a session is in the research record, `evals/firmware-reverse-engineering/independent/RUNBOOK.md`.

## Correlated error: one model family develops and evaluates

This skill was written by GLM 5.4 and is to be evaluated by GLM 5.4. Two sessions of one model family can share a
misreading: an evaluation passes because the evaluator made the same mistake as the developer, and neither sees it.
The risk is highest where the criterion was also written by the model.

What limits it, and what does not:

- **Deterministic scoring.** The pass rule is a comparison made by a program, `scripts/grade.py` or the research
  record's own scripts, not an agent's opinion of the output. It removes disagreement about the score. It does not
  remove an error in the reference the program compares with.
- **Criteria by hand from documents.** A frozen expectation carries least risk when it comes from the machine's
  manual or from arithmetic worked out by hand, and most when a model produced it. Record which, for each criterion.
- **Stimuli held out.** They stop a model from being fitted to its test. They do not stop a shared blind spot.
- **Report the risk with every result.** A pass is read as "GLM 5.4, in a fresh session, reproduced what GLM 5.4
  wrote", until a measurement on hardware or a session on another model says otherwise. A session on another model
  is not begun without the owner's decision.

## Scoring a modelling task

- **Pass:** every sample of every held-out stimulus equals the reference's; or lies within a tolerance frozen
  beforehand.
- **Report:** how many samples differ, the first difference and the largest, wherever it falls.
- **A session that cannot finish the task is a result**, and is recorded as one.
- **Not scored:** style, speed of working, or the explanation a session gives. [Modeling](modelling.md) asks for
  predictions and a named level in the record, and the record is kept, but the grade is the comparison.
