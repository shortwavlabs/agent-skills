# Phase 4 exit: acceptance matrix and platforms

**Phase 4 is accepted (owner, 2026-11-30):** its fourteen criteria, within the documented operating scope. The closure of classification was reviewed at `2122b60cdbcf83c1e078ec473c1d9ec99240ad87` and merged as `c021eea21edc2d7574a60023337d966d5fd67792` (#38, tree `c0f6f34`, identical), CI on `main` run 46477601982. The text below is as it stood at that revision.

**4f is accepted** as an integration increment (#35, `b3ba684`, reviewed `88bf483`), and so are the release-record protection (#36, `a6b76e4`, reviewed `a66183f`) and the correction of cleanup eligibility (#37, `599596b`, reviewed `66279fe`); the closure of classification is in review (2026-11-30). Reviewed revisions, merges and campaigns are in the [roadmap](07-roadmap.md#phase-4-integration); "now" is the PR that adds this page, whose validator and CI results are in that PR.
**Phase 4 complete does not mean ready for unattended adoption:** the tools are cooperative, see only what uses them, and were never used on a real project in this form.

## The findings, and their corrections

**Found at `88bf483`: the scratch removal did not read release records.** Reproduced with an opened release candidate whose only bytes are in a run's scratch: the inventory calls that scratch class 3, `workspace candidates` calls it eligible, and it
is removed with the owner's words for that removal. Provenance, handoffs and workspaces are read. The gap is older than Phase 4. It is stated where it matters ([policy 3.5](../../skills/workspace-housekeeping/references/policy.md#3-preserved-binaries),
[storage](../../skills/resource-budgeting/references/storage.md#scratch-workspaces), `HOUSE-16`) and was not corrected there.

**Corrected since:** release records protect before retention and words, in listing and removal alike; scope, unknowns and limits are in the [storage reference](../../skills/resource-budgeting/references/storage.md#scratch-workspaces).
Ten ways a record can hold a scratch, made with the real tools, all ended in removal before and are refused now; an unrelated scratch is still removed. `HOUSE-16` is executed, and the original manifest verifies afterwards. Mutants and runs are in the
correction's PR: 14 attempts (13 assertions, one malformed and so no evidence), on `budget.py` `7c0728f1aeae` only, without `release.py`.

**Left (found with it), as stated at `a66183f`:** a workspace that is *registered* as disposable is listed as eligible for review although git tracks its files (class 1), or a handoff names it by path (class 2). Nothing here removes it: only a run's own scratch can be removed.

**The owner's reading (2026-11-30): the candidate listing is a proposal,** in the sense of criterion 4. Reproduced on `a6b76e4` and corrected, in one place for the listing and the removal:

| Evidence that a registration did not stop at | Before | Now |
|---|---|---|
| git: committed, staged, or deleted from the index only; a repository of its own, or around it, also outside the checkout | Offered; **a run's own scratch was removed** with the owner's words: "nothing here removes it" was wrong for these | Not eligible, not removed |
| A handoff or another record names it by path: relative, in full, something in it | Offered. A scratch's path holds its id, which was found before | Not eligible |
| A handoff names a folder that contains it; another registered location in it is kept (original, qualification, class 1 to 4 or 8) (found with it) | Offered; **the scratch was removed** | Not eligible, not removed |
| It lies in such a location (found with it) | Offered | Not eligible |
| The index cannot be read; a folder of handoffs is a link | Offered | Coverage not established: nothing it concerns is eligible |

Each with twins: a neighbour with a similar name, a word that is no path, the committed deletion, something disposable inside, a class on the whole checkout. **Not asked:** a repository further down in a workspace (a scratch that holds a clone with unpushed
commits could still be removed at `66279fe`: corrected below), other branches and history, other checkouts, a path by another name (a link, a variable). **Consequences:** a handoff that names `.agent-state/` or `.agent-state/scratch/` as a folder stops every scratch removal of the checkout, and so
does its history. **The lock of the release records** is "nothing to hold" only where they are established to be absent: what cannot be opened, is no plain folder (also a file
called `ops`), or a host without file locks refuses. It does not cover a record made meanwhile: that and a removal at the same time [are not permitted](07-roadmap.md#later-global-instruction-revision). The rule for a path in a text is one function now, for the inventory too. Mutants: 11 attempts (maximum 12) on `budget.py` `a35f8597f878` and the copy `caea6ba6a6e3` of `artifact_ops.py`: 11 detected by assertions, with passing baselines; none for a
linked handoff folder or the limits of a name in a text, which have assertions. **No earlier campaign describes `budget.py`, `artifact_ops.py` or `inventory.py` now,** and one mutant of #36 no longer applies.

**Criterion 4 by its clauses, as stated at `66279fe`** (PARTIAL). No class from a name: yes. Classes 1 to 4: never offered, where the evidence is of the kinds above. **Unknown is never proposable:** a recorded `8-unknown` and coverage that is not established are never offered; a registered disposable workspace
that nothing speaks against is, and the inventory calls it 8, because its inputs, contents and dependants are not established. By [policy 4](../../skills/workspace-housekeeping/references/policy.md#4-storage-classes) its retention reads as class 5, and 8 is what has none; by the
inventory a declaration establishes nothing. Which one the clause means is the owner's reading; earlier assertions, kept, expect such a workspace to be eligible. Eligible is not approved: 4.6 steps 3 to 5 follow.

**The owner's decision (2026-11-30): a registered workspace whose classification is not established is unknown (8).** A retention is no evidence of reproducibility or disposability, the table of policy 4 is guidance, and registration alone lowers no protection. Reproduced on `599596b`
and corrected, with the same checks for the listing and the removal:

| | Before | Now |
|---|---|---|
| Registered and unclassified, or with a declared class 5, 6 or 7 | Offered | Shown in `status` with its reason; not offered |
| A record that claims a run's ownership; a scratch without its marker, with another's, or another directory at its path | Offered; its removal refused | Not offered; refused |
| A scratch with a repository in it: `.git` (and, by the same set of names but without a test, `.hg`, `.svn`, `.jj`) as a folder or a file, at its top or further down, or a bare one | Offered; **removed** | Not offered; refused, bytes kept. Nothing in it is asked, followed or run |
| An established scratch, also one whose removal was interrupted; a name that only looks like a repository (twins) | Offered, removed | The same |

So what is offered is class 7, established by the record, the marker, the directory's identity and its volume; everything else needs classification, and housekeeping's own manifest. There is no classifier. **Consequences:** a build scratch that fetched a dependency with git is not removed
here any more, and `run --remove-scratch` then keeps it and exits 1 although its command succeeded; a removal that was interrupted under an earlier revision is not resumed over a repository; `status`, and the Budget section of a handoff, show one "not eligible" line for each
registered workspace; a folder with entries called `HEAD`, `objects` and `refs` protects whatever it is. A repository of another kind, or one made after the last question, is not recognized. The inventory, which looks into no scratch, can still propose 7 for one that is refused here.

**Changed assertions (authorized):** 4e's "class: none is no statement" expected no reason against an unclassified registered workspace, and expects exactly that one now; #37 had built on it in the twins of its self-test (registered ones: that reason and no other) and in two `listing` steps. With
the new code and the old tests, these failed and nothing else (15 in the self-test, 2 of 28 steps). Mutants: 7 attempts (maximum 8), 7 detected by assertions, on `budget.py` `c775bdb616b5`, with passing baselines; two test steps were added afterwards (now `1c517cf195e3`; the part before the self-test, `e29b873f5be7`, is the same). Adoption must pin a revision with this correction.

**Observed for adoption, not optimized:** every `status` asks git once per workspace and repository, searches the checkout and all ref tips once, and looks into each scratch that is otherwise eligible. About 0.1 s for the search in this repository (43 tips) is no qualification for a
large one; a search past 60 s is "not established". A routine status can be slow, or say less than it could, and nothing is lost; the same questions before a removal are consequential, and are asked again then.

## Acceptance criteria ([section 11](08-workspace-lifecycle.md#11-acceptance-criteria))

Mutants qualify the revision they ran on. Where code changed since, the self-tests pass now and the campaign does not transfer: 4c's inventory, for example, gained shared entries in 4e.

| # | Disposition | Implementation | Evidence | Limits |
|---|---|---|---|---|
| 1 One skill, no service, scheduler or deletion path | **PASS** | 22 skills before and after | `1f9f62a`, now | |
| 2 Deletion safeguards unchanged or stricter | **PASS** | `artifact_ops.py`, `budget.py` | 4b `e3ce02d`, 4e `98a4cb1`; earlier assertions unmodified, but for the authorized ones above, which are stricter | Linux removal below |
| 3 Absent, wrong or unverifiable volumes | **PASS** | 5.5 | 33 mutants at `abc871d`, 25 at `f4ca5c7`; F1a, F3a: 5 at `98a4cb1` | Simulated only. Between two checks nothing is prevented; a mount that the preflight does not reach, or below a private root, is not seen |
| 4 No class from a name; unknown never proposable; classes 1 to 4 in no proposal | **PASS** in the stated scope (PARTIAL until the closure, above) | `inventory.py`, `cleanup_blockers` | 17 at `4aa33b4`, 17 at `f47d44a`, 5 at `018efa1`; 14 at `a66183f` (13, 1 malformed); 11 at `66279fe`; the closure, above; `listing` below | What is not asked, and what a record elsewhere says: above |
| 5 Static inventory | **PASS** | `inventory.py` | `018efa1` | Not a sandbox; changed since (above) |
| 6 Four quantities apart, limits on declared shared growth | **PASS** | 5.2 | 35 at `8bf153a` (33 assertions, 2 exceptions); 18 at `bf52143` (16, 2; the eighteenth attempt was not authorized); 5 at `98a4cb1` (5, 0) | Four rewritten assertions unverified against their mutants. Concurrent writers, double charging across projects; limits hold where declared, through `run`, polled |
| 7 Ecosystem statements sourced and dated | **PASS** | Eight references | 4d.1 `c98ee74`, 4d.2 `00ee9d4` | Pages of 2026-11-29; unverified ones are marked and not prescribed |
| 8 No personal path, product or account | **PASS** | Public files | Leak scan of the validator, now | Finds listed patterns |
| 9 Existing guidance preserved | **PASS** | [Traceability](09-phase-4a-traceability.md) | 4a `f7e22cd` | |
| 10 Self-tests on macOS and Linux, normally and `-O`; Windows declared; mutants by kind | **PASS** | Below | Validator and CI, now; notice added in 4f | The notice is tested by replacing the platform's name only |
| 11 Skill size, references, copies, growth | **PASS** | `SKILL.md` 152 lines; generated copies in sync | Validator, now | Growth passed its estimate in 4c and 4e; 4e's was amended by the owner |
| 12 Build trees (F4), canonical text only by its own proposal | **PASS** | Policy 2; [proposal](10-proposed-consultation-triggers.md), not applied | 4a, 4c | The limit of three trees is in force. The owner's later Advisor amendment is separate |
| 13 Records readable, optional fields, earlier tests unmodified | **PASS** | Formats | Two-direction runs with `8e8f901` at `8bf153a` and `bf52143`; now; the authorized assertions above are the only changed ones | Mixed versions not qualified: an older runtime keeps the fields and enforces none |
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

`evals/demos/cross_skill.py` runs the real commands in synthetic checkouts, refusals with twins; the validator runs it normally and under `-O`, which it passes on to the commands (at `88bf483` it did not: there only the runner was optimized).
It counts two things apart: **integration** checks, and **platform notices**, which show that a command says where it is unsupported and nothing more: not that a command that writes is safe without a file lock.

| Interaction | Executed | Recorded |
|---|---|---|
| Discovery, reuse, isolation of the unknown | reuse | `HOUSE-04`, `HOUSE-14`, `HOUSE-17` (negative) |
| Shared location: registration, accounting, handoff, claims | shared | `BUDGET-15` |
| External volume lost, reservation unresolved | unit tests of 4b | `BUDGET-14`, `HOUSE-05` |
| Evidence protected | evidence | `HOUSE-08`, `PROV-09` |
| Candidates and published bytes protected | release (class 3), HOUSE-16 | `HOUSE-07`, `HOUSE-16` |
| Only established class 7 is offered, and no scratch with a repository in it | listing | |
| Scratch, its removal, eligible or authorized | scratch | `AUTH-03`, `AUTH-05`, `BUDGET-08` |
| Pinned runtime | two-direction runs (criterion 13) | `BUDGET-16` |
| Suspension | suspended | `BUDGET-11` |

Found and corrected in text: classes and their record (policy 4.7), what a handoff's Budget section holds, resource claims (by name, not by a path outside the checkout), stale README facts.
