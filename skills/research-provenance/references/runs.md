# Run manifests

One manifest per run (`run` version 1), written by `run start` **before** the run and completed by `run finish`. It
lives next to the results it describes (default `research/runs/<id>.json`) and is listed in the register.

## Contents
- [Purposes](#purposes)
- [What start records](#what-start-records)
- [What finish records](#what-finish-records)
- [Qualification](#qualification)
- [Independence](#independence)
- [Amendments](#amendments)
- [Cost and budgets](#cost-and-budgets)
- [Lineage](#lineage)

## Purposes

| Purpose | Use | Requirements |
|---|---|---|
| **exploratory** | Finding out: trying a model, a solver, a parameter range | None beyond the manifest; may run from a dirty tree, which stays recorded |
| **confirmatory** | Checking a specific expectation stated before the run | The question is stated before the run |
| **qualification** | Deciding whether something meets its acceptance criteria | A clean, committed source; committed criteria, unchanged at HEAD; independent evidence |

An exploratory run from a dirty tree keeps unknown provenance even if its code is committed later.

## What start records

- `id`: UTC timestamp and a slug (`20261128T120000Z-band-sweep`).
- `question`: what the run decides.
- `source`: repository, HEAD commit and whether the tree was dirty, read from git before anything is written (`null`
  and `verified: false` outside a git checkout).
- `command`: the exact argument list. The tool records it; it does not run it.
- `inputs`: source IDs (their digest is checked against the preserved copy) or paths (file digest, or a tree digest
  for a directory), each with a role: `input` or `held-out`.
- `config`: configuration files by digest.
- `toolchain`: the operating system, plus each `--tool "name version"` you give (simulator, compiler, interpreter).
  Tool versions are not guessed.
- `criteria`: path, digest and commit; `frozen_before_run` is true only when the file is committed unchanged at HEAD.
- `estimate` and `stop`: low and high values per dimension with their basis, and the stop rule.
- `qualifies`: the findings a qualification run decides.

## What finish records

`status` (completed, failed, aborted), the end time, outputs by digest, the verdict (pass, fail, inconclusive) with a
summary, and cost per dimension as a number or `unknown` (stored as `null`, never as zero). A finished manifest is
never rewritten by the tool: a second `finish` is refused. The register keeps a digest of everything `start` wrote, so a
later edit of the question, inputs, criteria or estimate is reported. Status and verdict are the finishing agent's
report: this tool did not run the command. The register also keeps a digest of the finished manifest.

**Finishing a qualification compares both ends.** The source revision (commits of this tool's own records alone move no
source), the checkout (its records and the declared outputs apart), the criteria and their amendment, the configuration,
and every input and held-out file or preserved source must be what `start` declared. Otherwise the run, its original
identities, its outputs and its real status are kept, `integrity` says `drifted` or `unverifiable`, the verdict becomes
`inconclusive` with the reported one beside it, and no accepted finding may rest on it. A change undone in between is not
seen. A source kept by digest only cannot be compared.

`outputs_class` says how outputs are kept: `evidence` (frozen; `check` reports a missing or changed output),
`expensive-reproducible` or `disposable-cache` (`workspace-housekeeping` decides their retention).

## Qualification

`run start --purpose qualification` is refused, and writes nothing, when:
- the source is not a readable git checkout, or has uncommitted changes (including the criteria);
- `--criteria` is missing, or the criteria file differs from its committed version at HEAD;
- `--qualifies` or `--held-out` is missing: without both, independence means nothing;
- another qualification run judged the same finding against other criteria and no committed `--amendment` is given.

Commit the criteria before the run. `check` reports a qualification run from a dirty or unverified source, or with
criteria not frozen before the run. If the criteria file changes after the run, the run's verdict stands; `check`
notes the change.

## Independence

A qualification run must not reuse what was used to derive the finding it qualifies. `check` computes the lineage of
each finding in `qualifies` (its sources, and the inputs, configuration and outputs of the runs it rests on,
recursively, by digest) and reports every qualification input whose digest appears there:

```text
problem: run 20261128T140000Z-qual is not independent of F5: input notes/band.cir was used to derive it
```

**What this does not show.** Digest lineage catches reuse of the same bytes. It does not establish scientific
independence: re-encoded or derived data, shared assumptions, the same unit or instrument, and knowledge carried by the
person or agent are not in it.

Use held-out evidence: a measurement taken for qualification, a SPICE reference frozen before fitting, another unit.
Mark it `--held-out` so the role is visible.

## Amendments

Changing frozen criteria or frozen evidence is R3 (core): it needs an amendment record citing the owner's approval
(`Amends`, `Before` and `After` digests, `Approved`, `Applies to`, the reason and the effect on existing results).
Earlier runs keep their original criteria and verdicts; a re-evaluation is a new run, labelled as such.

## Cost and budgets

The manifest records the run's own consumption. `resource-budgeting` decides whether the run may start (its
estimate against the task budget and thresholds), can execute and measure it with `budget.py run --op <run id>`, and
ingests the finished manifest into the task ledger once, keyed by the run ID. Use the run ID as the operation ID, or
the run is counted twice.

## Lineage

Findings point to runs and sources; runs point to inputs and configuration by digest. That chain is the lineage
`cite` walks and `check` uses for independence. No graph database, RO-Crate export or remote store: the JSON files
and their digests are the record.
