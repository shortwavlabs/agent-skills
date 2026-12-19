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

## Five achievements, kept apart

The owner asked on 2026-12-19 that these be distinguished. None of them implies another, and a statement about a
model names the ones it rests on.

| Achievement | What it is | What exists on 2026-12-19 | What it does not imply |
|---|---|---|---|
| **Tool qualification** | A program is shown, on known answers worked out from a document, to do what it claims for one architecture | `libasm` on the TMS32010: 70 of 71 vectors hold against the datasheet's table, and against the User's Guide its five examples hold and, over 2,848 words, it accepts nothing the guide refuses. It loses 279 words the guide admits and does not reconstruct an image without loss. Nothing else was exercised | That the tool is right for another processor, or that anything built with it is right |
| **Numerical model qualification** | A model of a machine's arithmetic is shown, on vectors worked out by hand and frozen, to compute what a document says | The synthetic processor's 21 vectors; the MIDIverb model's frozen criteria, 24 of 86 unmet and each accounted for; Q-2's reference on the TMS32010 arithmetic, 11 vectors by hand, rebuilt byte for byte and matched by a second interpreter written from the User's Guide under both settings of the overflow mode | That a device does the same. Every model is a model of a document or of another model |
| **Agent qualification** | A fresh session of the named model, given a task and nothing else, reproduces the frozen answer | **Nothing run.** Q-1's three packages and Q-2's package are prepared; Q-3's predictions are frozen | That the skill is right: two sessions of one model family can share an error |
| **Hardware fidelity** | A model's output is compared with a measurement of a unit, within tolerances frozen beforehand | Nothing. No unit has been measured | Follows from none of the above |
| **Perceptual validation** | Listeners, under a written protocol, or a metric shown to agree with them, cannot tell a model from a unit, or can | Nothing | Follows from none of the above |

A phrase such as "the tool is qualified" is to end with "on the TMS32010, against the datasheet and the User's
Guide, within the limits stated". A model is EXACT, DERIVED or APPROXIMATED and is never a device's implementation.

## Status, 2026-12-19

| | |
|---|---|
| Development | Written in a session on GLM 5.4 |
| Qualification on a model | **Not begun.** No independent evaluation session has been run for this skill, and no step below has been run as one |
| Deterministic experiments | Q-2's were run on 2026-12-19: twenty-four experiments, each against a prediction made by hand before the run. Twenty-one held and three failed, each failure with its cause in the research record, `evals/vintage-dsp-modeling/q2/RESULTS.md` |
| Q-2 | The package and the frozen table in `evals/vintage-dsp-modeling/q2/`, run as the experiments above; not taken by a session |
| Q-3 | Deferred: the manual's pages read, the search made and seven predictions frozen, in `evals/vintage-dsp-modeling/q3/`; no model, no package |
| Route | Sessions run through the GLM desktop application, one after another, by the owner; the runbook is in the research record |

## The five steps

| Step | Task given | What proves it | Status |
|---|---|---|---|
| Q-1 | Given a programme's description and its arithmetic rules, write a model | Frozen outputs, sample for sample, on stimuli the model never saw | The task exists in the research record's independent package. Three copies are staged for the desktop application. Not run |
| Q-2 | Given a machine's arithmetic and programmes written for it, say which choices change the output, and by how much | A table of differences frozen beforehand; each confirmed or corrected with its cause | **Built and run as deterministic experiments; not run as a session.** The frozen table reproduces byte for byte. A second interpreter written from the User's Guide gives the frozen baseline under OVM reset and the frozen overflow under OVM set. Ten rates of a parameter's update, and rounding, were each run apart. The scorer fails four wrong readings. Three of twenty-four hand predictions failed: one a slip of the hand, two a missed consequence. The record is `evals/vintage-dsp-modeling/q2/RESULTS.md` |
| Q-3 | Given a service manual's description of a processing element, derive a model | Predictions written by hand and committed before any model runs | **Deferred.** The seven predictions are frozen and unchanged. One bounded search found the manual's missing pages and the User's Guide; it did not find which of two clocks an element runs at, nor how a programme or a parameter reaches it. Those questions are on the [research agenda](research-agenda.md). The record is `evals/vintage-dsp-modeling/q3/README.md` |
| Q-4 | Given recovered microcode, replace the restated model's assumptions with the programme's own | The restated model's behaviours confirmed or corrected | Waits on the MIDIverb binary study, which waits on authorization: the owner's restrictions on such a study are in the research record, and are not authorization |
| Q-5 | Given measurements of a real unit, grade a model EXACT, DERIVED or APPROXIMATED | Agreement within tolerances frozen before the model is fitted | Needs hardware and a unit. Neither is in hand |

## For every step

- The pass rule and the criteria are written and committed first.
- Sessions are repeated, each scored on its own.
- A model that fails its criterion is a finding. The criterion is not moved.
- Each session is fresh and isolated. It sees the task and its inputs, and nothing else: not the reference solution,
  not another session's output, not the development record. Where isolation cannot be enforced, as in the desktop
  application, that is disclosed in the runbook and the transcript is searched afterwards.
- Recorded for each session: the model and its version, the reasoning setting, the tools available, the tokens
  consumed, the duration, the result.
- The runbook for a session is in the research record, `evals/firmware-reverse-engineering/independent/RUNBOOK.md`.
  These sessions do not hold up deterministic work.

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
