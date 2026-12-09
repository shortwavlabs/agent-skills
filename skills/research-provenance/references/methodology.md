# Resource-efficient research

General guidance for simulation, numerical modelling, rendering and testing. Domain skills own the scientific methods
and the acceptance criteria.

## Contents
- [Five kinds of material](#five-kinds-of-material)
- [Work in memory, keep numbers](#work-in-memory-keep-numbers)
- [Listening](#listening)
- [What to keep](#what-to-keep)
- [Measure while generating](#measure-while-generating)
- [Reuse](#reuse)
- [Progressive verification](#progressive-verification)
- [Qualify the grader first](#qualify-the-grader-first)
- [Retiring an artifact](#retiring-an-artifact)

## Five kinds of material

Reproducible does not mean kept. Decide which kind something is when it is made, not when the disk is full.

| Kind | Examples | Kept |
|---|---|---|
| 1. Source and research intellectual property | Code, netlists, models, derivations, findings, decisions, negative results | Always: committed |
| 2. Irreplaceable inputs and authoritative references | Original measurements and recordings, schematics, sealed held-out data, a frozen reference | Always: backed up independently |
| 3. Accepted product candidates | Approved and released builds, with their evidence | While published, cited or a rollback target |
| 4. Reproducible intermediate results | Reference renders, sweep tables, fixtures | By an explicit criterion (below); otherwise their manifest, digest and command |
| 5. Disposable experiments and failed hypotheses | Diagnostic traces, abandoned variants, per-case working folders | Until the question is answered. The answer is kept: a finding, or a negative result, in a few lines |

A reference dataset of kind 4 is retained only when one of these holds, written beside it: regenerating it costs
more than keeping it for the time it will be needed; a frozen criterion or a release names it by digest; or the tool
that made it may not be available again. Each retained set has an owner and an end condition. "It might be useful"
is not a criterion.

## Work in memory, keep numbers

The default for audio and circuit work is that large data never reaches the disk.

- **Process and compare audio in memory.** Render, measure and compare in one process; write a file only when
  someone will listen to it or a test must load it.
- **Analyse while streaming.** Accumulate error metrics, spectra and statistics block by block. Validate the streaming
  method once against full data (chunk boundaries, discontinuities, nonlocal metrics, precision) before relying on it.
- **Take measurements from SPICE, not waveforms.** Ask the simulator for the quantities (`.meas`, or a reduction
  script run on the raw file), save only the nodes that are compared, and let the raw file live in the session's
  scratch until it is reduced. A full waveform per case, kept indefinitely, is how a research cache reached hundreds
  of gigabytes (REPORTED by the owner).
- **Keep compact numerical evidence:** tables of measurements with their tolerance, and a manifest with digests of
  the inputs, the tool version, the command, the seeds and the pinned dependencies. That is what makes a result
  checkable; the bytes it was computed from are not.
- **Make it deterministic:** fixed seeds, pinned tools, no timestamps or host paths in hashed content. Then a result
  can be regenerated when it matters, and need not be stored in case it does.
- **Representative traces only,** where the science needs them: an independent reference waveform, a boundary case,
  a failure that a finding cites, a short window around an event. Say beside each why it is there.
- **Retire diagnostics at once.** A trace made to answer one question is removed when the question is answered, in
  the same session: write it into the session's scratch and delete it when it has been reduced. Cleanup never removes a recording or a netlist for you.

None of this lowers a criterion. Accuracy, real-time safety and the acceptance gates are unchanged; what changes is
that evidence is a number with its provenance, not a folder of everything that was computed.

## Listening

Some claims are musical: that a model feels like the instrument, that a control is playable, that an artifact is
audible. For those, listening by the owner is the acceptance method, and a metric is support. Render a short,
labelled set of examples from the candidate, have it auditioned, and record who listened, to which build (by digest),
on what, and the decision. Keep the auditioned examples with the candidate while it is one. Do not stand in for the
listener with a number, and do not run another numerical campaign to avoid asking.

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

Retiring a whole project, keeping its technical value without its experimental history, is `workspace-housekeeping`'s
retirement procedure; this section is about one output.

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
