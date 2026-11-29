# Phase 4a: traceability of housekeeping rules

| | |
|---|---|
| **Status** | Phase 4a accepted (2026-11-29): `f7e22cd`, merged as `a052be4` (#29). Rows changed since are marked. Design: [08](08-workspace-lifecycle.md) |
| **From** | `workspace-housekeeping` at `6e8e3cf`: `SKILL.md`, policy revision 4, procedures |
| **To** | `SKILL.md`, policy revision 5, procedures, `macos-audio.md`, generated operational core |

Documentation only: `path_in_use.py` and `artifact_ops.py` are byte-identical, and no tool behaves differently. **Kept** means the rule is there with the
same requirement, possibly reworded for projects other than audio. **Stricter** adds a requirement. **Narrowed** happens once, by an earlier owner decision.

## Contents
- [Policy revision 4](#policy-revision-4)
- [SKILL.md](#skillmd)
- [Procedures](#procedures)
- [Contradictions C1 to C10](#contradictions-c1-to-c10)
- [New text](#new-text)

## Policy revision 4

| Old | Rule | Now | Change |
|---|---|---|---|
| Preamble | "Restates the owner's global agent instructions" | Preamble | Removed: the policy restates none; they apply beside it |
| Precedence | Stricter project rules win | Precedence | Kept; also between skills |
| 0.1, 0.4, 0.6, 0.8, 0.9 | Never publish unreviewed work; project rules first; no worktrees or duplicates; archive is not reproducibility; retrospective commits | 0.1, 0.4, 0.6, 0.8, 0.9 | Kept |
| 0.2 | Backups, verified, before deletion; disposable defined | 0.2 | Stricter: downloadable is not disposable |
| 0.3 | Whole-tree preservation | 0.3 | Kept, for any bundle |
| 0.5 | Nothing deleted, moved or rewritten except through a manifest | 0.5, 6.1 | **Narrowed to D11** (owner decision of 2026-11-27): deliberate cleanup, destructive operations, evidence-sensitive deletion; not routine edits, fixture teardown or task-owned temporary files. Moving and rewriting stay covered |
| 0.7 | Do not block development | 0.7 | Kept; points to `development-coordination`, and "ask" without it |
| 0.10 | Reclaimed space per tree | 0.10, 6.8 | Kept; the volume's change may stand beside it, named (C5) |
| 1.1, 1.2, 1.5 | Checkouts, worktrees, before removing one | 1.1, 1.2, 1.4 | Kept |
| 1.3, 1.4 | Stacked branches; preserve uncommitted work | 1.3 | Branching points to the owner's instructions; preserving uncommitted work kept, plus "never over someone else's" |
| 2.1 | At most three persistent build directories | 2.3 | **Kept in force** until the canonical text changes |
| 2.2 | Recorded exceptions | 2.4 | Kept |
| 2.3 | One-off experiment directories | 2.5, macos-audio | Kept |
| 2.4 | Shared pinned dependencies; no building against another project | 2.6, macos-audio | Kept; JUCE, eurorack and Rack examples moved |
| 3.1 to 3.4 | Preserved binaries, manifest entry, cited hashes, external inputs | 3.1 to 3.4, macos-audio | Kept; audio folder and JUCE facts moved; an `artifact-manifest` is accepted when it covers the entry |
| 4.1 | Committed source for qualification | 5.1 | Kept; recording is `research-provenance`'s; "unknown stays unknown" kept |
| 4.2 | Classes in different locations | 5.2, 4 | Locations kept as the project's choice; they no longer decide the class (C2) |
| 4.3 to 4.6 | Frozen evidence and amendments; frozen caches; failed experiments; sealed data | 5.3 to 5.6 | Kept; amendments described by `research-provenance`, and no amendment means no change |
| 4.7, 4.8 | Retention classes; scratch is inventory | 5.7, 5.8 | Kept |
| 5.1 to 5.3, 5.5, 5.6 | Independent backups, private only, verification, lossless conversion, content-addressed inputs | 7.1 to 7.3, 7.5, 7.6, macos-audio | Kept; Restic stays the approved mechanism, its commands moved |
| 5.4 | Never below 20 % free | 7.4 | Phase 4a kept the stricter of 20 % and the declared minimum; **since 4b, by the accepted design (C4):** a declared minimum governs, 20 % is archive guidance where none is declared. No configured limit is reduced |
| 6.1 | Manifest fields | 6.1 | Stricter: class evidence, dependants |
| 6.2 | Never in a manifest | 6.2 | Stricter: unknown, published, rollback targets, unexported state, another project's infrastructure |
| 6.3, 6.4, 6.6, 6.7, 6.8 | Backup or twin first; recovery measured; failures propagate; run-owned scratch; reconcile counts | 6.3, 6.4, 6.6, 6.7, 6.8 | Kept |
| 6.5 | Literal paths, the project's own tool | 6.5 | Stricter: only if the tool's scope is inside the approval (C8) |
| 7.1 to 7.3 | Reporting | 8.1 to 8.3 | Kept; environments and local state added |

## SKILL.md

| Old | Now | Change |
|---|---|---|
| Principles 1 to 9 | Principles 1, 3, 5 to 9, 11 | Kept; 2, 4 and 10 are new (evidence over names; three kinds; build trees) |
| Workflow 1 to 7 | Workflow 1 to 7 | Kept; five classes become eight, mapped in policy 4 |
| Twelve pitfalls | Pitfalls table | Kept (two merged); "preservation pushes publish" is principle 1 |
| Description: audio plug-ins, APFS, at most three build directories | Description: any workspace | Generalized; the limit is in policy 2.3, APFS in macos-audio |

## Procedures

| Old section | Now |
|---|---|
| Snapshot work in progress; private bundles and remote verification; whole-tree digest; restore verification; removing a worktree or checkout; pre-deletion revalidation | `procedures.md`, unchanged, except that the archive example leaves the macOS option to `macos-audio.md` |
| Restic backups of bulk data | `macos-audio.md`, unchanged |
| APFS clones and recoverable space | `macos-audio.md`, unchanged |

## Contradictions C1 to C10

| # | In 4a |
|---|---|
| C1 | Policy 4.1 maps the eight classes onto the existing words; no value renamed, no field added (U3 is 4e) |
| C2 | Policy 4, 5.2: names are hints |
| C3 | Policy 0.2, 4.4: re-obtainable apart from reproducible |
| C4 | Policy 7.4: the design's resolution since 4b, by the owner's decision (4a kept the stricter of the two) |
| C5 | Policy 0.10, 6.8: two changes, named apart |
| C6 | Policy 2.1 to 2.3: the accepted direction beside the limit in force; the canonical block is unchanged |
| C7 | Policy 0.5, 6.1: D11 |
| C8 | Policy 6.5, SKILL workflow 6 |
| C9 | Not corrected in 4a (described as a limitation); corrected in 4b |
| C10 | Unchanged; documented in the design |

## New text

The operational core (generated copy, revision 4, unchanged); composition with the other skills; "accepted, not implemented" (policy 9); no blanket
cleaning (policy 6.9); dependants (policy 4.5); scenarios and triggers. No new deletion path, no scheduled or automatic cleanup.
