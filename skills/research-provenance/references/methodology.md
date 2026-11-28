# Resource-efficient research

General guidance for simulation, numerical modelling, rendering and testing. Domain skills own the scientific methods
and the acceptance criteria.

## Contents
- [What to keep](#what-to-keep)
- [Measure while generating](#measure-while-generating)
- [Reuse](#reuse)
- [Progressive verification](#progressive-verification)
- [Qualify the grader first](#qualify-the-grader-first)
- [Retiring an artifact](#retiring-an-artifact)

## What to keep

| Class (`--retention`) | What it is | Treatment |
|---|---|---|
| `original` | Original sources, unique measurements | Preserve and verify; never retired here |
| `qualification` | Criteria, manifests, results, negative results, essential supporting data | Preserve; retired only against a verified backup |
| `reference` | Reproducible reference artifacts | Keep by declared policy and regeneration cost |
| `diagnostic` | Temporary traces, instrumented output | Keep selectively |
| `disposable` | Redundant execution artifacts | Eligible for authorized cleanup |

Without `--retention`, a run's class decides: evidence is `qualification`, expensive-reproducible is `reference`,
disposable-cache is `disposable`. A failed run keeps its manifest, result and reason; keeping the negative result does
not mean keeping every sample it produced. A digest does not replace irreplaceable evidence.

## Measure while generating

Compute error metrics and statistics while data is produced where you can, and keep full-resolution data when the
science needs it, not because a tool can write it: independent reference waveforms, representative cases, relevant
failures, short diagnostic windows. Validate a streaming or reduced method against full data before qualifying with
it: chunk boundaries, discontinuities, nonlocal metrics, precision. Prefer lossless binary formats to text dumps, and
state precision and format. Lossy reduction never replaces evidence that must reproduce exactly. A small compression
trial says nothing about gigabytes.

## Reuse

Reuse a result only when source, model inputs, configuration, tool version, numerical settings and criteria all match.
Cached development data does not become held-out evidence by being cached: `check` compares digests through the whole
lineage, including what earlier runs produced.

## Progressive verification

Targeted checks during development; complete verification at stated milestones, with a purpose and an estimate. Do not
regenerate unchanged evidence to demonstrate procedure.

## Qualify the grader first

Before an expensive matrix, show with small independent controls that the criteria accept a known-correct result, reject
known-incorrect ones, measure an identifiable quantity, and have enough reference precision. If a known-correct solution
fails, investigate the grader: do not launch the matrix, and do not adjust the criteria after seeing its results. Failed
registrations and verdicts stay. Changed criteria need a committed amendment record citing the owner's approval
(`--amendment`); `run start` refuses otherwise.

## Retiring an artifact

`retire` records that an output is no longer kept, and why that is safe. It deletes nothing.

| Basis | Needs |
|---|---|
| `demonstrated` | another completed run whose output has the same digest |
| `backup` | where the verified backup is and how its restoration was shown (an independent failure domain) |
| `accepted-loss` | the owner's acceptance; refused while an accepted finding rests on it |
| `disposable` | a diagnostic or disposable output that nothing rests on |

Five different things: a documented regeneration procedure, a demonstrated one, a verified backup, a demonstrated
restoration, and equivalent numerical content. A generating program that still exists is only the first. Where runtime
metadata changes a file's digest, a separately defined content digest can show equivalence; it is not exact-byte
restoration. `check` and `cite` report a retired output as not locally present. Historical manifests are never changed.
