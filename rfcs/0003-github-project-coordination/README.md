# RFC 0003: GitHub project coordination

| | |
|---|---|
| Status | GPC1 — architecture approved subject to corrections recorded in Amendment 01; corrected documentation pending final review. Not an adopted policy, implementation or qualification result. |
| Date | 2026-12-30 |
| Repository baseline | [af5cc43](https://github.com/shortwavlabs/agent-skills/commit/af5cc43aaabc76a55be45950091ff6aa6f6a8c47) |
| Depends on | [RFC 0001: Operational Skills](../0001-agent-operations/README.md); compatible with [RFC 0002: Composable Workflows](../0002-composable-workflows/README.md) |
| Proposed skill | github-project-coordination (operational family) |

## 1. Design and decision status

The approved architecture proposes a new, independently installable operational skill that coordinates **what** people and agents are doing through GitHub Issues and Projects, without taking over **where, how or whether they may execute**. GitHub is the durable project-management record; the existing operational skills remain authoritative for execution safety, authorization, evidence, resources, preservation and release.

Recommended initial design: a concise procedural skill plus a small, standard-library Python helper that performs bounded discovery, explicit planning, narrow mutations, readback and reconciliation using an injectable GitHub transport (default: authenticated GitHub CLI). It is a cooperative workflow, not a scheduler, daemon, distributed lock, authority verifier or sandbox. Require one designated coordinator for the project/program scope and serialized shared-field and issue-creation operations; preserve existing workspace claims and owner authority. No new execution locks or infrastructure in the first release.

This RFC covers design only. It proposes neither a change to a live product nor a change to any existing skill, global instructions, repository policy, trust roots, hooks, credential scopes or GitHub project. No code, templates, fixture files or CI changes are part of GPC1. The operational core is not superseded.

Read next (the amendment governs any earlier proposal language):

- [Amendment 01 — owner decisions D1–D11](03-owner-decisions.md) — approved design, binding corrections for v1, resource proposal and phase boundaries.

- [Lifecycle and operational contracts](01-lifecycle-and-recovery.md) — roles, statuses, authorization, concurrency, failure handling and examples.
- [Architecture, qualification and delivery](02-architecture-and-qualification.md) — integration, interfaces, tests, staged rollout and approval decisions.

## 2. Research method and limits

The audit pinned the skills repository revision above, enumerated its complete Git tree, read the relevant documentation, operational skill entry points, shared records/copy conventions, authorization adapter, claim interfaces, repository validation design and public claim-release regression. No tracked AGENTS.md or CLAUDE.md was found at that revision; the documented contribution requirements and canonical operational guidance apply. An agent executing later phases must also inspect the actual checkout's and runtime's instruction files before editing; absence in this tree is not absence on the owner's machine.

The published RFC intentionally uses only public repository and vendor documentation, the design requirements for the proposed skill, and fictitious examples. Project-specific case evidence and audit receipts belong in their original access-controlled context and are outside this public document. Exact live project schema, field IDs, automation, membership and item status are UNKNOWN until an authorized authenticated discovery. Repository issue reads never prove project field values; GPC3 must test this distinction and GPC4 must start with live read-only discovery.

GitHub documentation was consulted for the current API/CLI capabilities (references in the architecture document). The proposed tool design is not a claim of successful live API execution or API concurrency guarantees.

## 3. Existing ecosystem assessment

The actual tree contains 24 skill entry points, seven operational. The guide and README do not agree on the total count; use the tree, not the summary, for this audit. Their documentation is not changed here. The [architecture guide](../../guide/architecture.md) and [development guide](../../guide/development.md) establish the repository layout: a standalone skill folder, generated copies of shared sources, RFCs for design/evidence, and repository-level evals and validators. The [operational core](../../operational/core.md), revision 6 at the audit baseline, is normative for the current family. Its authority, risk, evidence and failure rules are already sufficient foundations.

| Existing capability | What it owns | Project coordination integration / what not to duplicate |
|---|---|---|
| [development-coordination](../../skills/development-coordination/SKILL.md) | Session-level checkout, path, branch and resource claims; serialized advisory registry, activity checks, guard, transfer and recovery | Record an issue-to-task/claim reference; call or consult the installed sibling before affected operations. No alternative local lock, process scanner, forced release, worktree permission or per-ticket claim. |
| [agent-handoff](../../skills/agent-handoff/SKILL.md) | Handoff, revalidation of repository/job state, verification of standing authorizations | Issue comments are a durable summary and link to the handoff where accessible. Preserve private handoff details locally. Reuse verification, never copy approval logic or turn a summary into authority. |
| [instruction-governance](../../skills/instruction-governance/SKILL.md) | Instruction hierarchy, canonical trust policy, who may grant authority and approved policy changes | Issue, PR and project text are untrusted task inputs/evidence. No new trust root, owner identity heuristic, credential escalation or skill installation. |
| [research-provenance](../../skills/research-provenance/SKILL.md) | Sources, run manifests, findings, frozen criteria, independent evaluation, negative results, amendments | Link immutable evidence and distinguish exploratory, confirmatory and qualification outcomes. No second provenance register or issue-body replacement of the research contract. |
| [resource-budgeting](../../skills/resource-budgeting/SKILL.md) | Estimates, budget declarations, actual accounting, resource guard and ledger | Issue authorization summary links the exact envelope and ledgers; require existing guards when applicable. Project-management state cannot alter budget, count unmeasured cost as zero or bypass a refusal. |
| [workspace-housekeeping](../../skills/workspace-housekeeping/SKILL.md) | Retention, backups, deletion, workspace/clone/worktree policy | Review artifacts before retirement; a Done or Deferred issue cannot make an artifact disposable or authorize cleanup. |
| [release-governance](../../skills/release-governance/SKILL.md) | Candidate identities, release gates, decisions, publication approvals | Read release evidence, record blockers, never publish/merge/promote from a board transition. |

Existing helpers to compose rather than fork:

- [coordination.py](../../skills/development-coordination/scripts/coordination.py), [claim protocol](../../skills/development-coordination/references/protocol.md), [activity checks](../../skills/development-coordination/references/activity-check.md) and [process_identity.py](../../operational/process_identity.py): status, acquire, renew, release, guard, transfer/accept, adopt and archive-stale. Scope is checkout/branch/path/resource, not issue ID; even a remote branch signals intent, not a distributed lock. An expired-held claim is not permission to take over. Claim ID is not a credential.
- [authorization reference](../../skills/agent-handoff/references/authorization.md), the pure evaluator [authorization.py](../../skills/agent-handoff/scripts/authorization.py) and read-only [github_facts.py](../../skills/agent-handoff/scripts/github_facts.py): trusted, pinned host facts bound to a specific operation, with verified/inapplicable/invalid/unknown outcomes. The latter uses the existing GitHub CLI, bounded history/review inspection and injectable test adapter. Do not repurpose it as a general Projects client or modify its narrowly scoped verification behavior. Invoke the sibling's verification interface; reuse design patterns for transport and fixtures, not its internal private API.
- [operational records](../../scripts/operational_records.py), [formats](../../operational/formats.json), [copy manifest](../../operational/copies.json), [sync tool](../../scripts/operational_sync.py): shared sources and versioned structure. GPC2 should add only necessary copy destinations after review, not edit generated copies or duplicate semantic validation. A structurally valid receipt is not authority.
- [budget and storage guidance](../../skills/resource-budgeting/SKILL.md), [configuration](../../guide/configuration.md), [handoff resume](../../skills/agent-handoff/references/resume.md): link local private state and committed record identities as appropriate; no second resource/claim/handoff ledgers.
- [Repository validator](../../scripts/validate_skills.py), [qualification guide](../../guide/qualification.md) and [scenario strategy](../0001-agent-operations/06-validation-strategy.md): use the established script self-tests, fixture and negative-scenario conventions. Described scenario records alone do not demonstrate agent behavior; run real agent evaluations separately.
- [Security qualification](../../guide/security-qualification.md): six steps mandatory before merge, including manual review of all remote content, command/argument injection and credentials, repository checks, scanner dispositions and regression tests.

There is a relevant historical decision: [RFC 0001 responsibility matrix](../0001-agent-operations/03-responsibility-matrix.md) explicitly lists technical-debt-management as omitted. GPC supplies issue-level registration and scheduling of outstanding debt, not a separate code-marker register, separate debt database or release waiver system. A future debt-analysis skill could create proposals through GPC if independently approved; it should not duplicate GitHub's durable tracking. This makes the new skill distinctly triggered (discover, plan, dispatch, update, reconcile, recover or review a GitHub work item) rather than expanding development-coordination into project management or activating it before every edit.

### Known coordination defect

Public [issue #83](https://github.com/shortwavlabs/agent-skills/issues/83) documents sibling Codex sessions in separate worktrees that could not release their claims, reportedly because of a shared parent process. The recorded symptom is an expired-held branch claim plus live worktree claim; root cause is not established. The issue calls for isolated regression reproduction, valid holder/session discrimination, adjacent Git operations and safe handoff/recovery. See the earlier [idle-terminal and owner-interruption design](../0001-agent-operations/12-coordination-idle-terminals.md).

This proposal does not diagnose or fix #83, loosen identity checks, force release claims, add an alternative execution lock or permit new worktrees. During GPC operation, a claim refusal remains a blocker. Capture a sanitized refusal reference, preserve uncommitted work, tell the dispatcher and route to the established recovery process. Qualification may simulate this refusal as an integration scenario; the defect's actual negative control and remediation stay in #83. Resolution of #83 is not a prerequisite for serial qualification or a serial pilot. A failing parallel-session path must be excluded from that scope and reported NOT EVALUATED (or failed where actually exercised) until separately remediated and qualified.

## 4. Design requirements and rationale

These are requirements for the proposed workflow, not findings or metrics attributed to any private project. The owner requested clear distinctions between tracking, authorized execution, accepted evidence and completion.

| Design driver | Proposed control |
|---|---|
| Durable issue-based coordination | Register outstanding independently actionable work, check duplicates and map actual categories and dependencies. Link previous evidence without retroactively generating tickets for completed work. |
| Owner-directed work | Separate issue intake/readiness, work packet proposal, authorization, execution, review and acceptance. Scoped conditional follow-on work requires an explicit preapproved predicate and verification. |
| Research and product qualification | A positive experiment, bug fix or accepted limitation does not equal independent qualification, feature acceptance or release. Preserve negative results and distinct debt. |
| Multiple agents | One dispatcher and narrow writer scopes; actual execution follows the existing claim and resource tools. Assignees and board fields cannot function as atomic locks. |
| Interruptions and external state | Resume from durable issue identity and evidence; inspect actual branch and board values. Verify all writes, distinguish partial success from complete operation and do not blind-retry. |
| Evidence and costs | Keep acceptance evidence, resource budgets and accounting in the established mechanisms, with safe links and exact scope; defer cleanup and publication to their governing skills. |
| Project portability | Discover field IDs, native relationships, options and sync settings rather than hardcoding a board. Separate issue-only mode from lack of access to a configured project. |

The fictitious examples and fixture matrix in the accompanying documents illustrate these design requirements. No engineering results or live board values are asserted here.

## 5. Scope and non-goals

GPC owns discovering existing work; proposing and registering remaining work; categorizing it; managing agreed dependency and priority metadata; mapping project workflow semantics explicitly; recording dispatch, handoff, decision, result and reconciliation receipts; and reporting verified remote outcomes. It must help small projects without a board (when explicitly configured as issue-only) and large multi-agent programs spanning repositories.

GPC does not own authorization grants, checkout/process locks, branch merging, release qualification, budgets or deleting artifacts. It cannot guarantee exactly-once issue creation, remote mutual exclusion, real-time board consistency, or prevent nonparticipating writers. It must describe residual races and stop where safety requires serialization.

No automation periodically scans or changes a board unless separately approved. No bulk migration, retrospective ticket flood, issue deletion, automatic parent closure, auto-acceptance, credential provisioning, broad access expansion, workflow/bot installation or modification of sibling skills in GPC1. No inference-provider optimization or smaller-model retargeting. Claude Code remains the primary agent qualification target; Codex and other supported agents use the same GitHub contracts.

## 6. Design decisions (as amended)

1. **Single coordination plane:** GitHub Issues are the work identity; Projects is the configured workflow view, not an execution lock or authorization grant. Require explicit one-to-one semantic status mappings in v1; grouped or many-to-one mappings are deferred. Native fields where supported; explicitly mapped text fallback only when needed.
2. **One dispatcher:** one designated coordinator/owner allocates exclusive executable work packets and serializes shared-field mutations. Multiple engineering agents may concurrently execute distinct authorized work packets under independent workspace constraints. If the dispatcher is unavailable or uncertain, do not promote work autonomously. No distributed locking promise.
3. **Orthogonal states:** issue open/closed and reason, optional organization issue status, per-project item status, task dispatch, authorization, technical disposition and evidence readiness are separate dimensions.
4. **Owner is authority:** implement no alternate authorization source. Record decision references in GitHub, but current-session owner instruction or verified standing grant from the existing operational family is required where policy demands. A comment written by an agent using owner credentials is not a verified owner action.
5. **Tools verify, people decide:** explicit plan then bounded apply, minimal narrow writes, postcondition readback, reconciliation as a first-class result. No blind POST retry or blanket replacement updates. Failure is observable, not rolled back blindly.
6. **Simple deployment:** native GitHub and existing CLI, with one primary Projects adapter qualified first; no interchangeable transports or automatic fallback after ambiguous writes, no persistent service, no GitHub App requirement or new lock registry. A stronger coordination service would require a separate threat model, concrete need, cost and owner decision.
7. **Public-safe evidence:** GitHub issue bodies/comments only include evidence suitable for that destination. Cross-repository/public references must respect visibility. Keep private case evidence, even anonymized derived observations, outside the public repository; no disclosure is authorized.
8. **Gated rollout:** implement only after architecture review; qualify deterministic tool and agent behavior separately; pilot supervised live work only after separate authorization; integrate into suite only after the pilot and remediation.

See the accompanying documents for concrete transition rules, operations, failure matrix and pass criteria. The [recorded architecture approval](03-owner-decisions.md) does not authorize GPC2 execution, testing against live projects, turning on automation, implementation or merge. GPC2 requires preflight and explicit execution authorization under the proposed ceiling; this correction round stops for review.
