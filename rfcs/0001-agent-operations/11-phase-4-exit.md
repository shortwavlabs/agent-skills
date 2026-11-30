# Phase 4 exit: acceptance matrix and platforms

**In review with 4f** (2026-11-29). Reviewed revisions, merges and campaigns are in the [roadmap](07-roadmap.md#phase-4-integration); "now" is the PR that adds this page, whose validator and CI results are in that PR.
**Phase 4 complete does not mean ready for unattended adoption:** the tools are cooperative, see only what uses them, and were never used on a real project in this form.

## Open finding

**The scratch removal does not read release records.** Reproduced with an opened release candidate whose only bytes are in a run's scratch: the inventory calls that scratch class 3, `workspace candidates` calls it eligible, and it
is removed with the owner's words for that removal. Provenance, handoffs and workspaces are read. The gap is older than Phase 4. It is stated where it matters ([policy 3.5](../../skills/workspace-housekeeping/references/policy.md#3-preserved-binaries),
[storage](../../skills/resource-budgeting/references/storage.md#scratch-workspaces), `HOUSE-16`) and not corrected here: a change of the deletion path needs its own assignment and mutants.

## Acceptance criteria ([section 11](08-workspace-lifecycle.md#11-acceptance-criteria))

Mutants qualify the revision they ran on. Where code changed since, the self-tests pass now and the campaign does not transfer: 4c's inventory, for example, gained shared entries in 4e.

| # | Disposition | Implementation | Evidence | Limits |
|---|---|---|---|---|
| 1 One skill, no service, scheduler or deletion path | **PASS** | 22 skills before and after | `1f9f62a`, now | |
| 2 Deletion safeguards unchanged or stricter | **PASS** | `artifact_ops.py`, `budget.py` | 4b `e3ce02d`, 4e `98a4cb1`; earlier assertions unmodified | Open finding (older). Linux removal below |
| 3 Absent, wrong or unverifiable volumes | **PASS** | 5.5 | 33 mutants at `abc871d`, 25 at `f4ca5c7`; F1a, F3a: 5 at `98a4cb1` | Simulated only. Between two checks nothing is prevented; a mount that the preflight does not reach, or below a private root, is not seen |
| 4 No class from a name; classes 1 to 4 in no proposal | **PARTIAL** | `inventory.py`, `cleanup_blockers` | 17 at `4aa33b4`, 17 at `f47d44a`, 5 at `018efa1` | Open finding: a class 3 scratch is listed as eligible |
| 5 Static inventory | **PASS** | `inventory.py` | `018efa1` | Not a sandbox; changed since (above) |
| 6 Four quantities apart, limits on declared shared growth | **PASS** | 5.2 | 35 at `8bf153a` (33 assertions, 2 exceptions); 18 at `bf52143` (16, 2; the eighteenth attempt was not authorized); 5 at `98a4cb1` (5, 0) | Four rewritten assertions unverified against their mutants. Concurrent writers, double charging across projects; limits hold where declared, through `run`, polled |
| 7 Ecosystem statements sourced and dated | **PASS** | Eight references | 4d.1 `c98ee74`, 4d.2 `00ee9d4` | Pages of 2026-11-29; unverified ones are marked and not prescribed |
| 8 No personal path, product or account | **PASS** | Public files | Leak scan of the validator, now | Finds listed patterns |
| 9 Existing guidance preserved | **PASS** | [Traceability](09-phase-4a-traceability.md) | 4a `f7e22cd` | |
| 10 Self-tests on macOS and Linux, normally and `-O`; Windows declared; mutants by kind | **PASS** | Below | Validator and CI, now; notice added in 4f | The notice is tested by replacing the platform's name only |
| 11 Skill size, references, copies, growth | **PASS** | `SKILL.md` 152 lines; generated copies in sync | Validator, now | Growth passed its estimate in 4c and 4e; 4e's was amended by the owner |
| 12 Build trees (F4), canonical text only by its own proposal | **PASS** | Policy 2; [proposal](10-proposed-consultation-triggers.md), not applied | 4a, 4c | The limit of three trees is in force. The owner's later Advisor amendment is separate |
| 13 Records readable, optional fields, earlier tests unmodified | **PASS** | Formats | Two-direction runs with `8e8f901` at `8bf153a` and `bf52143`; now | Mixed versions not qualified: an older runtime keeps the fields and enforces none |
| 14 Nothing installed, migrated, scheduled, adopted | **PASS** | | All increments | Installed copies of the skills are older than this repository |

**NOT QUALIFIED** (not a criterion, section 10 A): removal of scratch on Linux. **Deferred:** Tier 2 (the JSON scenarios are records; their setups do not exist and none was run), a real external disk, a real project, the product gates of 10 B.

## Platforms: operational tooling

| | State | Evidence | Limits |
|---|---|---|---|
| macOS | **Qualified locally** | Every self-test and the cross-skill scenarios, normally and `-O`; removal of scratch with every process of the owner visible | Cooperative; mounts and disks simulated; allocated size is an upper bound on recovery; concurrent writers |
| Linux | **Self-tests qualified on a hosted runner** | The same, in CI | Processes are not all visible there: removal answers unknown and is refused. **Removal is not qualified** until it is tested on a suitable real machine |
| Windows | **Unsupported, untested** | Each command says so on standard error (4f); `release.py`, which needs a file lock, stops with that message instead of a traceback | Elsewhere the lock is missing without another word (`budget.py`, `provenance.py`, `handoff.py`); claims are unknown. No support was added |

**Products are another matter** (10 B): macOS AU and VST3, Windows VST3 and Linux VST3 are requirements. Nothing here says that a product passed its release gates.

## Cross-skill scenarios

`evals/demos/cross_skill.py` runs the real commands in synthetic checkouts, refusals with twins; the validator runs it.

| Interaction | Executed | Recorded |
|---|---|---|
| Discovery, reuse, isolation of the unknown | reuse | `HOUSE-04`, `HOUSE-14`, `HOUSE-17` (negative) |
| Shared location: registration, accounting, handoff, claims | shared | `BUDGET-15` |
| External volume lost, reservation unresolved | unit tests of 4b | `BUDGET-14`, `HOUSE-05` |
| Evidence protected | evidence | `HOUSE-08`, `PROV-09` |
| Candidates and published bytes protected | release (class 3); **not** in scratch | `HOUSE-07`, `HOUSE-16` |
| Scratch, its removal, eligible or authorized | scratch | `AUTH-03`, `AUTH-05`, `BUDGET-08` |
| Pinned runtime | two-direction runs (criterion 13) | `BUDGET-16` |
| Suspension | suspended | `BUDGET-11` |

Found and corrected in text: classes and their record (policy 4.7), what a handoff's Budget section holds, resource claims (by name, not by a path outside the checkout), stale README facts.
