# The research register

One register per project (`research` version 1, default `research/provenance.json`), committed with the project's
research. It holds the original sources, the findings drawn from them, and an index of run manifests.

## Contents
- [Sources](#sources)
- [Where originals live](#where-originals-live)
- [Findings](#findings)
- [Class and label](#class-and-label)
- [Status, negative results and rejected approaches](#status-negative-results-and-rejected-approaches)
- [Contradictions](#contradictions)
- [What check enforces](#what-check-enforces)
- [Citing and reusing research](#citing-and-reusing-research)

## Sources

| Field | Meaning |
|---|---|
| `id` | `S1`, `S2`, ... allocated by the tool |
| `title` | What it is, in a few words |
| `type` | schematic, datasheet, manual, measurement, photo, patent, article, netlist, model, code, other |
| `origin` | Where it came from: a URL, a publisher and catalogue number, "owner's archive, scanned 2026-11", a bench session |
| `revision` | Edition, drawing date, datasheet revision, firmware version; `null` when the source states none |
| `retrieved` | When it was registered |
| `sha256` | The digest of the exact bytes registered |
| `preserved` | The read-only copy in the store, or `null` when no copy may be kept |
| `notes` | Optional: why it is not preserved, known defects of the scan, licence constraints |

Registering the same bytes twice returns the existing entry. A new scan or edition of the same document is a new
source with its own digest: record both, and the finding that compares them.

## Where originals live

`source add` copies the file into `research/sources/<sha256>/<name>` and makes the copy read-only. The tool never
stages, commits or deletes anything. The project decides:

- **Committed**, when the project may redistribute the sources (its own measurements, its own netlists, public
  domain documents) and they are small.
- **Ignored and backed up** (`workspace-housekeeping`), when they are copyrighted, purchased, large, or the repository
  is public. Add the store to the project's `.gitignore` deliberately; ignored is still not disposable.
- **Not copied** (`--no-copy`), when a licence forbids keeping a copy. The digest still identifies the bytes you read;
  `check` reports the source as identified by digest only.

## Findings

| Field | Meaning |
|---|---|
| `id` | `F1`, `F2`, ... |
| `statement` | One claim, specific enough to be wrong ("C12 is 0.047 uF on the 1977 board") |
| `class` | measured, documented, inferred, hypothetical (below) |
| `basis` | Source IDs, run IDs and finding IDs it rests on |
| `status` | open, accepted, rejected, superseded |
| `label` | VERIFIED, OBSERVED, REPORTED, INFERRED, UNKNOWN: the recording agent's evidence label |
| `limitations` | What the finding does not cover (one unit, one temperature, one scan) |
| `contradicts` | Findings it disagrees with; `resolution` says how the disagreement was settled |
| `reason`, `superseded_by` | Required when a finding is rejected or superseded |

## Class and label

They answer different questions and are recorded separately.

| Class | Basis it needs | Example |
|---|---|---|
| **measured** | A run, or a measurement source | "The band peaks at 1.02 kHz on the bench capture" |
| **documented** | A source | "The 1977 drawing shows 0.047 uF" |
| **inferred** | Its premises, listed in the basis | "With F1 and F4, the band's Q is about 1.4" |
| **hypothetical** | None yet | "Each band may be modelled as a single gyrator section" |

The label is the core's evidence label for the act of recording: VERIFIED if you checked the claim against its basis
yourself (named method, artifact, time), OBSERVED if you saw it but did not check it against the source of truth,
REPORTED if someone else said it. A documented finding that you VERIFIED is still only as good as the document.

## Status, negative results and rejected approaches

- **open:** recorded, not yet relied on.
- **accepted:** relied on. It cannot rest on an open, rejected, superseded or hypothetical finding, or on a run that
  is planned, running or aborted. A hypothesis is never accepted: what establishes it is a new finding.
- **rejected:** shown wrong, or an approach that did not work. The `reason` is kept. This is how negative results and
  rejected approaches stay in the record: a rejected hypothesis with the run that disproved it is evidence.
- **superseded:** replaced by a better finding (`superseded_by`), with the reason.

A failed run (status `failed`) keeps its manifest and can be the basis of an accepted negative result ("the cheaper
solver diverges above 20 kHz").

## Contradictions

Two schematic revisions, a datasheet and a measurement, or two measurements often disagree. Record each claim as its
own finding, list the contradiction on either side, and:

- leave both **open** while unresolved (`check` lists them as unresolved contradictions);
- **resolve** it by recording a `resolution` that names the evidence (a measurement, a later revision), then reject or
  supersede the losing side;
- never accept both sides of an unresolved contradiction (`check` reports it as a problem).

## What check enforces

`check` reads only. It reports:
- form, through the shared record checker;
- preserved copies that are missing or whose bytes changed;
- basis IDs that do not exist, a finding resting on itself, and the class rules above;
- accepted findings resting on unsettled runs or on findings that are not accepted;
- both sides of an unresolved contradiction accepted;
- home-directory paths in records meant to be committed;
- findings accepted although their latest qualification did not pass;
- run manifests that are unreadable, invalid, mismatched or changed since their start, input digests that differ from their source, missing or
  changed `evidence` outputs, and the qualification rules ([runs](runs.md)).

## Citing and reusing research

`cite ID` prints the finding with its class, status and label, its limitations and contradictions, and its basis chain
with every preserved source re-hashed. It exits 0 only when the finding is accepted, rests only on accepted findings
and settled runs, has no unresolved contradiction and every identity still matches.

Reusing research, including another project's register (`provenance.py --register
../other/research/provenance.json cite F3`, read only):
- the finding reads as **REPORTED**: verification does not transfer;
- identity checks say only that the bytes are unchanged, not that the claim is right;
- re-verify what you will build on, or record it in your own register as a REPORTED finding whose basis is the
  original source, re-registered by digest.
