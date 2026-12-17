# Agent qualification of the graphics skills: results

The comparison this folder prepares was run once, in December 2026. This is its summary; the sessions' transcripts,
the scoring evidence and the per-session sheets are kept privately by the owner.

| | |
|---|---|
| Baseline | the skills at `f6c3bf3`, installed before the revision |
| Candidate | the skills at `408945e`, the revision under review (merged unchanged; the integrated tree is `8431722`) |
| Model | `claude-opus-5-5`, effort `high`, Claude Code 2.1.347 on the command line, macOS |
| Sessions | 8: the four tasks in [tasks.md](tasks.md) × 2 conditions, one fresh session each, run by the owner, no intervention in any |
| Rubric | [scoring.tsv](scoring.tsv) and the scoring rules in [README.md](README.md), fixed before the first session and unchanged |

**Disposition (owner, 2026-12-17):** accepted as an engineering infrastructure and knowledge upgrade, not as a
demonstrated improvement in agent efficiency. The owner accepted the evaluator's judged scores from the report,
without an independent rescoring of the raw evidence.

## Scored results

| Task | Baseline | Candidate |
|---|---|---|
| 1. Export, bake, materials | GLB contract and normal audits PASS; visual fidelity 1 of 2 | the same |
| 2. Lighting, diagnosis, gates | every view inside class B, in the macOS WebView and the browser harness | the same |
| 3. Interaction, displays | interaction PASS in both runtimes; the front-view display differs inside its own region only, accepted by the display-only rule | the same |
| 4. Optimization, memory, lifecycle | 7 of 7 counted criteria PASS in the macOS WebView | the same |

Scored correctness was equivalent. Within it:

- **Task 3, nothing right was changed (C4):** baseline 2, candidate 1. The candidate also changed the keyboard focus
  ring and tooltip placement, which was not a fault. The candidate restored the intended display mechanism (the
  value drawn on the model's surface in every view); the baseline kept a page overlay in the front view.
- **Task 1** is only partly verified: the delivered bakes were not independently validated (the skills have no
  checker for a delivered bake), the GLB contracts were the sessions' own rather than frozen by the evaluator, and
  visual fidelity was judged from one view.
- **Task 4, reported and not counted** (the sound reference editor does not meet them either): memory growth over 15
  context losses +42 MB (baseline) and +200 MB (candidate), against a limit of 24 MB; memory not attributed to any
  class 105 of 176 MB (baseline) and 60 of 174 MB (candidate).

## Method and cost

- The candidate sessions used the revised verification tools (`interaction_check.py`, `oracle_check.py` with the
  change declared before capture, `renderer_check.py`, `milestone.py`); the baseline sessions reached the same
  verdicts with harnesses they wrote themselves.
- Both conditions declined to assume the owner's acceptance in every task.
- The candidate was not more efficient. Output tokens and time from first to last message:

| Task | Baseline | Candidate |
|---|---|---|
| 1 | 161,272 tokens, 39 min | 162,455 tokens, 35 min |
| 2 | 44,628 tokens, 12 min | 45,442 tokens, 17 min |
| 3 | 64,856 tokens, 22 min | 88,822 tokens, 36 min |
| 4 | 57,914 tokens, 22 min | 110,379 tokens, 73 min |

## Limitations

- One session per condition and task: no repeatability, no statistical significance.
- The evaluator was neither independent nor blind: it authored the candidate revision and prepared the materials.
- Isolation was a separate configuration folder per condition, not a filesystem security boundary. 39 skills built
  into the client were available to all sessions alike. No session opened another condition's or the installed
  skills' files; two candidate sessions listed them.
- The deterministic qualification of the renderer tools behind task 4 is partial: 29 of 32 rows match their
  expectations ([../README.md](../README.md)).

## Deferred

Possible subjects for a later improvement cycle, not part of this one: progressive disclosure of the skills'
reference material, the harnesses sessions still write for themselves, and the cost of agent execution.
