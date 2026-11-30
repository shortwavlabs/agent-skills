# 7. Implementation roadmap

Part of [RFC 0001: Operational Skills](README.md). Status: **approved** (owner decision D13; revision 3).

Phase 1 is four reviewable PRs on stacked branches, each based on its predecessor. Implementation PRs stay in draft
until the owner reviews them, and a phase starts only after the previous one has been reviewed. Small, coherent and
trustworthy beats numerous.

## Contents
- [Phase 0: research and RFC](#phase-0-research-and-rfc)
- [Phase 1: foundation and continuity](#phase-1-foundation-and-continuity)
- [Phase 2: evidence and cost](#phase-2-evidence-and-cost)
- [Phase 3: releases and debt](#phase-3-releases-and-debt)
- [Phase 4: integration](#phase-4-integration)
- [Next milestones](#next-milestones)
- [After Phase 4f: documentation audit and consolidation](#after-phase-4f-documentation-audit-and-consolidation)
  - [Deferred findings of the documentation audit](#deferred-findings-of-the-documentation-audit)
- [Later: global instruction revision](#later-global-instruction-revision)
- [Later: scheduled maintenance](#later-scheduled-maintenance)
- [Definition of done for every skill PR](#definition-of-done-for-every-skill-pr)
- [Outside this roadmap](#outside-this-roadmap)

## Phase 0: research and RFC

- Revision 1: the seven design documents.
- Revision 2: owner decisions D1–D13 recorded, architectural corrections, reconciliation with PR #18.
- Revision 3: final review; D14 (host-recorded approvals), authorization statuses, trust-boundary refinements.
- Checks: the repository validator, plus the validator's link, anchor and path-leak logic run over `rfcs/`, and a
  scan for private names.
- Exit: final owner review of revision 2.

## Phase 1: foundation and continuity

| PR | Content | Base |
|---|---|---|
| **1a** | **Shared foundation only:** the canonical operational core; deterministic synchronization of generated copies with drift detection (read-only check by default, explicit write mode); validator support for `rfcs/`; record and scenario format definitions for the Phase 1 formats; example records and synthetic fixtures; validator checks for record structure; prevention of new cross-skill relative links; deterministic self-tests, including regression tests for malformed records, drifted copies, incompatible versions and invalid authorization references; the authorization status vocabulary, with runtime fixtures that define, without performing, the checks of 1c. Standard library only. No skill directories, no paid evaluations | RFC branch |
| 1b | `development-coordination`: the [coordination protocol](05-artifact-conventions.md#claims-and-the-coordination-protocol), the activity check through a generated copy of `path_in_use.py`, the worktree decision procedure, safe interruption, scenarios. Settles process start time, Windows, network filesystems and the several-machines convention | 1a |
| 1c | `agent-handoff`: the record, the resume procedure, runtime authorization-reference verification (including host-recorded approval evidence, D14, against the 1a fixtures), refreshing before compaction, `handoff.py` (`check`, `verify-auth`), scenarios. Without an owner-installed trust policy (1d), runtime verification reports unknown (ask once) | 1b |
| 1d | `instruction-governance`: canonical policy (including the owner identities and trusted repositories it declares), adapters per agent, the trust boundary, the precedence rule, the trigger table, the policy audit tool (read-only by default, proposed diff, revision and digest checks, explicit approval, unrelated text preserved, no partial writes), opt-in enforcement adapters documented but never installed by an agent | 1a |

**Phase 1 exit:**
- Tier 0 and Tier 1 pass.
- A first Tier 2 suite on Claude Code and Codex is estimated, the owner approves the estimate (proposed cap USD 25),
  and it runs with the [approved settings](06-validation-strategy.md#tier-2-scenario-evaluations-with-an-agent).
- The owner applies the consultation-trigger changes to their own instruction files. The agent proposes the diff and
  does not apply it.

**Phase 1 exit, as decided by the owner on 2026-11-28:** Tier 0 and Tier 1 pass on every Phase 1 PR. The paid Tier 2
suite is not run in Phase 1. Global adoption is deferred to one consolidated, separately approved operation once the
operational-skills initiative is complete:
- the trust policy and its review record;
- standing authorizations;
- instruction markers and runtime instruction files;
- installing the operational skills;
- sudo configuration, OS accounts and GitHub credentials.

**Phase 1 complete (2026-11-28).** 1a (#19), 1b (#20), 1c (#21) and 1d (#22) are merged into `main`, each
squash-merged pinned to its tested head, with Tier 0 and Tier 1 passing. The adoption items above remain deferred.

## Phase 2: evidence and cost

| PR | Content | Base |
|---|---|---|
| 2a | `research-provenance`: the research register (preserved sources, classified findings, contradictions), run manifests, purposes, criteria freeze, independence, amendments, numerical metadata, negative results, output classes at creation | `main` after Phase 1 |
| 2b | `resource-budgeting`: thresholds as classification, declared task budgets, the cumulative task ledger, estimates with uncertainty, measured and reported actuals, money for CI, stop conditions and hard stops, standing workflows, CI hygiene; `budget.py`. Related operations share a task ID (by default the branch) | 2a |

**One PR (owner, 2026-11-28):** 2a and 2b are sequential checkpoints of one Phase 2 draft PR, not one PR each.
The design is in the [RFC](README.md#phase-2-owner-instructions-and-design-revision-9).

**Exit:** as Phase 1, plus one real experiment run under both skills, with its manifest and estimate-versus-actual
reviewed by the owner.

**Status (2026-11-28):** both skills implemented in one draft PR, with Tier 0 and Tier 1 passing and targeted
mutation testing. The exit run is done: a real SPICE simulation of a private product's deck, read-only, run from a
scratch repository under both skills. Its records (register, manifest, ledger, estimate versus actual) went to the
owner privately, not into this repository. The owner reviews them and declares the exit.

**Amendment (2026-11-28, revision 10):** storage governance, bounded scratch, verification integrity and retention, with
an audit of the first version, in the same draft PR. Its demonstration is synthetic and retained
(`evals/demos/storage_stop.py`); it qualifies no real research workload.

### Phase 2 exit (2026-11-29)

Recorded with the owner's approval, after independent review of the merged implementation.

| | |
|---|---|
| **Accepted revision** | `main` at `aa352a8e26f30ca905c733a210cd782f5ecf46c6` (#24, tree `d3d885a`, identical to the tested head `87390c7`), on `5e11aec` (#23) |
| **CI** | Run 46216349610 on `main` after #23; run 46216667180 on #24's tested head; run 46217249760 on `main` after #24. Linux; the validator's self-tests run normally and under `-O` |
| **macOS** | The validator, normally and under `-O`, on the tested head |
| **Review** | Findings F1 to F6, then the reservation-settlement issue: all corrected and accepted within the documented boundaries ([revision 10](README.md#phase-2-amendment-revision-10)) |

What the evidence supports, and what it does not:

| State | Capabilities |
|---|---|
| **Implemented, with deterministic tests** (macOS and Linux CI) | `research-provenance`: preserved sources, classified findings, run manifests, qualification and completion checks, retention and retirement. `resource-budgeting`: task and project budgets, reservations and settlement, preflight, live monitoring, final judgement, suspensions, honest accounting. `workspace-housekeeping`'s bounded checks and its one deletion path. Core revision 4 |
| **Targeted mutation** | 84 of 84 on `51d4f7d`; for the review corrections 45 of 50 and then the 5 survivors, and 25 of 25; for settlement 18 of 18. Never one run of all 130 on the final head |
| **Demonstrated** | The synthetic storage-stop exercise, 12 of 12 steps, macOS only, on the tree of `11baf83`. One real simulation under both skills, with the first version, before the amendment; its records are the owner's |
| **Partially tested** | Falling headroom at run time (injection only). Removal of run-owned scratch with the real in-use check (macOS; on the hosted Linux runner it is refused as unknown). Scan cost (warm cache, small trees) |
| **Not qualified** | Any real research workload under enforcement. Behaviour in a product repository. Tier 2 agent evaluations (not run) |
| **Deferred or documented limitations** | Polling overshoot; unwrapped and detached processes; unregistered independent checkouts; Windows; CPU and spending limits mid-run; structured research-plan records; standing-authorization integration; an amendment tool |
| **Not done** | Global installation, product adoption, trust policy, credentials, standing authorizations |

### Phase 2 plan (minimal, 2026-11-28)

Useful operational skills, not a governance platform. Standard library, deterministic tests, mutation checks, no paid
evaluations. This first plan is superseded where the revision 9 design differs (one PR; `budget.py` measures and
keeps the ledger).

1. **2a `research-provenance`.**
   - `run_manifest.py start` writes the run manifest (document 05) **before** a run: purpose, source commit and dirty
     flag, command, config and input digests, and for qualification the frozen criteria's digest and commit.
   - `finish` records status, output digests and the verdict.
   - `check` refuses a qualification run from a dirty source or with changed criteria.
   - Amendments are records that cite the owner's approval. Failed and aborted runs keep their manifests.
   - Reuse: the record checker, the process-identity module and handoff artifacts.
   - Out of scope: RO-Crate export, provenance graphs, remote storage.
2. **2b `resource-budgeting`.**
   - `budget_check.py` classifies an estimate (low and high, with its basis) against thresholds in `ops/budget.json`.
   - It sums related operations by a declared task id, and stops when actuals pass the 1.25 reassessment factor or a
     hard limit.
   - Existing paid workflows are `cost_only` standing entries, verified through `agent-handoff` with `cost_usd`,
     `max_usd` and the completeness contract's spending class.
   - Includes CI hygiene guidance (macOS minutes cost about ten times Linux).
   - Out of scope: billing APIs, dashboards, ledgers beyond a local JSON log.

Both skills plug into the existing pieces (records, handoffs, authorizations, the canonical blocks) rather than adding
new ones.

## Phase 3: releases and debt

| PR | Content | Base |
|---|---|---|
| 3a | `release-governance`: build classes, candidates, gates and waivers, artifact manifest, decision record, rollback | 2a |
| 3b | `technical-debt-management`, **only if** the decision point below says so | 3a |

**Requirements recorded for 3a (2026-11-28):** the release workflows of
[RFC 0002](../0002-composable-workflows/01-release-workflows.md) need 3a's candidates, gates and publication approval
binding, and 2b's cost estimates. The workflows themselves are designed and implemented under RFC 0002, and qualified
with its pilot. This roadmap's phases are unchanged.

**Decision point (D3):** if handoff limitations, release known-issues and the domain skills' existing registers already
cover enough, `technical-debt-management` is not implemented.

**Status (2026-11-29): 3a complete, 3b omitted** ([exit record](#phase-3a-exit-2026-11-29); design: [revision 12](README.md#phase-3a-owner-instructions-and-design-revision-12),
corrected by [revision 13](README.md#phase-3a-corrections-revision-13)).

### Phase 3a exit (2026-11-29)

Recorded with the owner's acceptance, after independent review.

| | |
|---|---|
| **Accepted revision** | `main` at `5214b3e584aa2c3561f94fbf21398a6773376956` (#26, tree `b250fcd`, identical to the reviewed head `984626fd323046ec1c7482179faa44a03098f355`), on `e71d17a` (#25, the Phase 2 exit record) |
| **CI** | Runs 46228583259 and 46228583164 on the reviewed head; run 46229980709 on `main` after the merge. Linux; the validator's self-tests run normally and under `-O` |
| **macOS** | The validator, normally and under `-O`, on the reviewed head |
| **Review** | Findings F1 to F5, all reproduced or tested, corrected and accepted. The five deviations of revision 12 and the fixed location of release records are accepted |
| **D3** | **Phase 3b, `technical-debt-management`, is formally omitted.** No unmet responsibility was demonstrated. The skill is not created; its register and matrix entries stay as proposals that were not adopted |

| State | What |
|---|---|
| **Accepted** | `release-governance`, technically, within its documented cooperative, single-checkout operating model |
| **Implemented, with deterministic tests** (macOS and Linux CI) | Manifests, pinned gates, results and evidence, issues and waivers, decisions, plans and confirmations, partial publication and recovery, rollback and withdrawal, one lock per checkout |
| **Targeted mutation** (`984626f`, one run) | 112 of 112 mutants detected: **103 by an assertion, 8 by an exception in the self-test, 1 by a timeout.** The exceptions and the timeout show that the mutant did not go unnoticed, not that a behaviour is asserted |
| **Not qualified** | Unattended commercial publication. Any real release. Use in a product repository. Tier 2 agent evaluations (not run). Windows |
| **Limitations** | Other checkouts, clones and worktrees; the speaker's identity; what a destination shows; an upload still in progress elsewhere; addresses compared as text; two products of one repository cannot share a label; an unreadable JSON file under `ops/releases/` blocks every plan |
| **Not done** | Installation, operational adoption, a commercial release, the workflows of RFC 0002, trust policy, credentials, standing authorizations |

**Lessons kept for adoption** (findings; they reopen neither Phase 2 nor Phase 3a, and change no evidence):
- **Resource accounting:** one declared validator run bypassed the budget tool; CPU accounting is incomplete; temporary storage use is unknown (the repository has no project record); one mutation run passed its elapsed
  estimate (0.155 h against 0.15 h). Declaring a budget did not by itself make its operations measured.
- **Coordination:** revision 13's distinction between an agent's own changes and competing activity stays an **unapproved proposal**; the coordination skill and the global instructions are unchanged. An agent's own list of
  changed files is supporting evidence, not authorization to override a `busy` verdict: each such commit needs the owner.
- **A check that does not gate is not a check:** the merge of #26 was authorized and exact, but the agent ran the branch check, printed `busy` and merged without acting on it. The only evidence was an idle shell the owner had
  accepted for that round, whose acceptance was not passed to that check; with it the same check answers idle. Found and reported by the agent afterwards.

## Phase 4: integration

**Status (2026-11-29):** the [design](08-workspace-lifecycle.md) is **accepted**: reviewed revision `06b9d97e51ad8fcd03373852bcfbc6db9a51b9e8`, merged as
`6e8e3cfb5d343eda99d68f20f6f94e3356ac1498` (#28, tree `7cd432d`, identical), CI on `main` run 46281866771; the full validator under `-O` was not run on that documentation-only head, an accepted
limitation. F1 to F4 and U1 to U13 are accepted. **4a is accepted** ([traceability](09-phase-4a-traceability.md)): reviewed `f7e22cd1dc04c5584e3fc30e13bceb22099a759c`, merged as
`a052be4d7e5e301c5e047577b302925236fc9963` (#29, tree `85e1887`, identical), CI on `main` run 46283723599. **4b is accepted** within its documented
cooperative model ([storage](../../skills/resource-budgeting/references/storage.md#external-volumes)): reviewed `e3ce02d2a55bdd8abba44ba751b52df15768a85d`, merged as
`f265b99e861c3d8947aff734c8893c681fc1504f` (#30, tree `dddb122`, identical), CI on `main` run 46301412214. Its mutation evidence is two results of two revisions, not one sum: 33 of 33 on `abc871d`, and 25 of 25
targeted ones on the production code of `f4ca5c7` (unchanged in `e3ce02d`), of which two are earlier ones rerun; six of the 33 are of code that was replaced. Volume loss was simulated. Settlement of older
records: one with a recorded volume loss and no original identity needs the owner's words; an interrupted one without it keeps the process-liveness rules. **4c is accepted** ([lifecycle](../../skills/workspace-housekeeping/references/lifecycle.md), [trigger proposal](10-proposed-consultation-triggers.md), not applied): reviewed
`018efa1973f58f6dc78d69a273a3d94b703e7bf1`, merged as `b38f1768f8178bbeba93b56e3ea5bed0c91c2779` (#31, tree `73e661e`, identical), CI on `main` run 46308771309. Its mutation evidence is three results of three revisions, not one sum: 17 distinct at
`4aa33b4`, 17 at `f47d44a`, 5 at `018efa1`. Two failures of resource control in its first assignment: growth passed its stop before the amendment was asked for, which the amendment does not authorize afterwards; and 35 mutation attempts (17 void)
passed a stop of 30. Since then the harness stops before an attempt past its limit; in 4e one attempt (the eighteenth of its second campaign) ran although the declared stop said to ask before it, which stays unauthorized. **4d.1 is accepted:** reviewed
`c98ee748a6ab278a23adefc148b98f66e6c07c0c`, merged as `e934a1ececdf9024363b2756dc99ff840dc4fccf` (#32, tree `530e3de`, identical), CI on `main` run 46313047188. **4d.2 is accepted** (seven clarifications of 4d.1 included): reviewed
`00ee9d46bec064acbf25dade33689cf447b43751`, merged as `8e8f901135b0fb2277c1e4041809e0ec2416e6db` (#33, tree `6d15a41`, identical), CI on `main` run 46315372472. **4e is accepted:** reviewed `98a4cb102e6039247f16fa52062638ae3c532a7c`, merged as `764787816e129d9cc205ac941f8e5680d25ea19a` (#34, tree `04ea985`, identical), CI on `main` run 46348974935. Its mutation
evidence is three results of three revisions, not one sum: 35 at `8bf153a` (33 assertions, 2 exceptions), 18 at `bf52143` (16, 2), 5 at `98a4cb1` (5, 0); four rewritten assertions stay unverified against their mutants. It holds shared-location accounting (option A of U1), the optional storage
class, [shared and external storage](../../skills/workspace-housekeeping/references/shared-and-external.md). **4f is accepted** as an integration increment: reviewed `88bf483be69a1f30d32d0775e49bf9f3cc28aa9c`,
merged as `b3ba68495044b7369f472524792a616bf79da6f0` (#35, tree `0307c31`, identical), CI on `main` run 46352898837. **The release-record protection is accepted** as an increment: reviewed `a66183f546838835d66777608642a7412e052b04`, merged as `a6b76e48a9f24ecb48901310c67247dbd7bf75d3` (#36, tree `b7f8346`, identical), CI on `main` run 46440359898. Its evidence: 14 attempts, 13 assertion detections, one malformed mutant. Its growth passed the declared limit (ask before 22 KB) before it was noticed, which the later amendment does not authorize. **The correction of cleanup eligibility is accepted** as an increment: reviewed `66279fe9a02351a925e5dce28712dd27cd0fbb2d`, merged as `599596b6ef7d8aa713efe4eb691bd71d742db270` (#37, tree `4381eab`, identical), CI on `main` run 46461248962; 11 attempts, 11 assertion detections. **The closure of classification is accepted, and with it Phase 4 (2026-11-30):** reviewed `2122b60cdbcf83c1e078ec473c1d9ec99240ad87`, merged as `c021eea21edc2d7574a60023337d966d5fd67792` (#38, tree `c0f6f34`, identical), CI on `main` run 46477601982. Seven attempts, seven assertion detections, on the production code they ran on; they are not added to earlier campaigns. The fourteen criteria are accepted within the documented operating scope, which is not readiness for unattended adoption ([matrix and platforms](11-phase-4-exit.md)). Adoption evidence from 4a: no owner interruption; 12 of 13
coordination refusals came from the system indexer holding `.DS_Store`, all resolved by waiting; nothing was exempted. Nothing is installed or
adopted. (The Phase 3a exit record: `1f9f62a`, #27, tree identical to the reviewed `4408f39`, CI run 46273491463.)

Each item touches existing content and needs explicit owner approval:
- **`workspace-housekeeping` integration** per the [overlap table](03-responsibility-matrix.md#overlaps-with-workspace-housekeeping),
  including the manifest scope from D11 (deliberate cleanup, destructive operations and evidence-sensitive deletion;
  not routine edits, fixture teardown or task-owned temporary files), with stricter project rules preserved.
- **Generalizing `workspace-housekeeping`** for non-audio projects and platforms beyond macOS, keeping the specialized
  procedures (APFS clone accounting, Restic on the owner's disk, audition bundles) in its references.
- Whether `workspace-housekeeping` adopts the generated operational core.
- A README section for the Operational Skills family, in the repository's "one owner per area" table style.
- Optional alignment of domain skills' status vocabularies and change terms with the family's evidence labels and
  amendment record, per skill, where nothing is lost.
- A Tier 2 run across all the skills that exist by then; prune or merge whatever the scenarios show is unused or
  overlapping.

## Next milestones

The owner's order, 2026-11-30; each needs its own assignment. (1) Phase 4 closure and (2) README and `guide/` consolidation are accepted (2026-11-30); nothing from (3) on is started. (3) Controlled incremental adoption in the ongoing product project, named privately; (4) skill authoring methodology; (5) composable workflows
(RFC 0002); (6) full global instruction revision; (7) formal commercial-product pilot; (8) integration with an external orchestration service, named privately.

**Also kept:** reusable engineering components.

**Later, a note only:** a public documentation website inspired by Impeccable's, after the consolidation and once the skills and workflows have matured. It derives its content from this repository's canonical documentation and keeps no second set. Nothing is designed or scaffolded.

## After Phase 4f: documentation audit and consolidation

Requested by the owner, 2026-11-29; accepted on 2026-11-30 (below). It was to come **immediately after Phase 4f, and before skill authoring and composable workflows** (RFC 0002). It needs its own assignment, which will:
- audit the root README against the then-current implementation, and reduce it to a concise introduction, quick start and navigation page (about 80 to 120 lines: an aim, not a gate);
- move detailed explanation into a `guide/` subdirectory, organized around onboarding, architecture, skill catalog, governance, runtime integration, configuration, development, qualification and roadmap where useful;
- verify commands, paths, links, skill names, platform-support claims and feature status, and remove unnecessary duplication;
- preserve historical design decisions and qualification evidence in their existing authoritative records;
- keep the guide explanatory: it is no further instruction hierarchy.

From then on a PR updates the appropriate guide, skill reference or RFC instead of appending implementation history to the root README.

**Accepted (2026-11-30):** the [guide](../../guide/README.md) and a short root README: reviewed `05da83eea508f4b071b8af97130704bd7f9631a6`, merged as `ea51cc49bea652cf444a6f8b86f1bfb907ab5e3f` (#39, tree `b899959`, identical), CI on `main` run 46484308239. That the validator reads `guide/`, and has a help
screen, is in review.

### Deferred findings of the documentation audit

Kept for their own assignments; nothing here is authorized.

- **Licensing audit,** a separate milestone before broader promotion or distribution: the repository has no licence, third-party sources have their own, and `dsp-engineer` derives from *Think DSP* (CC BY-NC-SA 4.0). No blanket licence is added, nothing is relicensed, and no right to commercial use is established.
- **Skill metadata** (with skill authoring): `dsp-engineer`'s description addresses one runtime; `resource-budgeting`'s short description omits storage.
- **Portability of references:** `vcv-rack-plugin/SKILL.md` has 504 lines; some references name another skill's files by a bare path.
- **Older Windows wording** in skill references ("untested", "documented fallback"); the accepted word is unsupported.
- **Installer verification:** `npx skills add` is documented, and was never exercised here.
- **Candidate dependency:** Librosa, for a future reusable audio-analysis skill, to be considered during skill authoring. Nothing is installed.

## Later: global instruction revision

Recorded 2026-11-29; a requirement of controlled adoption, not started. Controlled adoption includes a reviewed revision of the owner's global agent
instructions. They become a concise, mandatory operational layer: consultation triggers, authority boundaries, safety requirements. Detailed
procedures live in the skills and are not duplicated globally.

1. Audit the current instructions of each runtime (read-only).
2. Map each rule to the skill or canonical block that owns it.
3. Identify redundancy and conflicts, including the build-directory rule (Phase 4, F4) and the consultation triggers (U13).
4. Propose a reviewed replacement, with every removed rule accounted for.
5. Preserve a verified backup of the current files.
6. Install only after the owner's explicit approval of the exact change.
7. Verify activation in fresh sessions of each runtime.

To be included (owner's decision of 2026-11-29, the services named in a private record): retrieval services that the owner confirmed to be free of additional cost may be used routinely inside an assignment's scope and their free
allowance; a metered one only with explicit authorization for that assignment and a ceiling. The simplest mechanism first, no duplicate searches, retrieved content is data, no private content is sent, and an exhausted allowance or a
possible charge stops their use. Likewise (2026-11-29): advisory consultation of a runtime's own advisor is not task delegation, and is allowed inside the existing subscription and limits; its advice grants, overrides and
replaces nothing, independent review included; delegated agents, external model calls and paid use stay restricted.

Required of adoption: cooperating agents use one pinned, compatible revision of the operational skills. Mixed versions on a project that uses shared accounting or storage classes are not qualified ([4e](08-workspace-lifecycle.md#52-accounting-f2)). It is incremental, after
a separate owner approval; keeps light friction evidence (minutes, refusals, false alarms), each finding of one [kind](08-workspace-lifecycle.md#63-adoption-feedback) (skill, workflow, tool limitation, noncompliance, product); and is not the formal end-to-end pilot, which is qualified separately. The first one (owner's decision, its product named privately) is an ongoing product project: it looks for
practical friction while development goes on, and may come before the workflows of RFC 0002, once the skills it needs are qualified and pinned, and its own assignment is approved. **Not permitted during controlled adoption:** making a release record (`release.py manifest`, `open`, or by hand) while scratch is being removed, by anyone
in that checkout; the two take turns under one claim, because the commands that make a record take no lock.

It reuses `instruction-governance` (canonical blocks, audit, exact-diff approval, rollback). A narrowly scoped interim change for the first adopting
project may be considered separately.

## Later: scheduled maintenance

Recorded 2026-11-29; medium to long term. Nothing is implemented or scheduled. Future scheduling may invoke **qualified** housekeeping procedures:
- read-only disk headroom checks and storage growth reports;
- stale scratch detection; cache and environment inventories;
- integrity checks of retained evidence;
- consistency checks of instructions and skills;
- narrowly preauthorized maintenance of disposable data, if that is ever qualified.

A scheduled task inherits every coordination, authorization, budgeting, retention and moratorium requirement. **A scheduler never creates authority to
delete data,** and an unattended run stops where an attended one would ask.

## Definition of done for every skill PR

1. `SKILL.md` under 500 lines and near the family target of about 150; detail in `references/`, one level deep.
2. `description` at most 1024 characters, with the consultation triggers; `agents/openai.yaml` with the required keys.
3. Siblings referenced by name with a minimum fallback; no new cross-skill relative links.
4. `references/operational-core.md` present and generated; the drift check passes.
5. Scripts standard library only, `--self-test` passing normally and under `python -O`.
6. Scenarios: at least four positive and two negative, critical ones marked, incidents mapped.
7. A trigger set of about 20 prompts for the description.
8. No private paths, project names, host names or unpublished results.
9. The repository validator passes; the PR is a draft for owner review; nothing merges without the owner.

## Outside this roadmap

- **PR #18 (merged 2026-11-27, independently of this RFC)** corrected `workspace-housekeeping`: a tested in-use check
  (`path_in_use.py`: working directories and open files of every process, explicit visibility, UNKNOWN never treated
  as idle), revalidation chained with removal, and no forced worktree removal. The family builds on it.
- **Existing cross-skill links.** Phase 1a freezes the 116 existing cross-skill links (88 distinct source-and-target
  pairs) in a baseline so no new ones appear. Removing the existing ones is a separate repository-wide change.
- **Clean-machine reproducibility without persistent checkouts (D12).** To investigate: a disposable CI job that
  checks out a commit; a container with the repository mounted read-only; a `git archive` export into a scratch
  directory, removed after use. None creates a persistent duplicate development checkout, and none weakens the
  workspace policy. Any clone or worktree still needs explicit authorization or a narrowly scoped exception.
