# RFC 0001: Operational Skills

| | |
|---|---|
| **Status** | Revision 5 approved by the owner, with all 14 decisions and the Phase 1a and Phase 1b review decisions recorded (2026-11-27). Phases 1a (#19) and 1b (#20) merged. Revision 6 (Phase 1c design, accepted with the corrections of the Phase 1c review, 2026-11-28). Revision 7 (Phase 1d design, accepted 2026-11-28). **Phase 1 complete (2026-11-28):** 1a (#19), 1b (#20), 1c (#21) and 1d (#22) merged. Revision 8 (release-workflow requirements recorded). Revision 9 (Phase 2 design and implementation) and revision 10 (Phase 2 amendment: storage governance and verification integrity), accepted 2026-11-29 after independent review. **Phase 2 complete (2026-11-29):** #23 and #24 merged; [exit record](07-roadmap.md#phase-2-exit-2026-11-29). Nothing is installed globally or adopted by a product. Revision 12 (Phase 3a design and implementation) and revision 13 (its review corrections), accepted 2026-11-29 after independent review. **Phase 3a complete (2026-11-29):** #26 merged; [exit record](07-roadmap.md#phase-3a-exit-2026-11-29). **Phase 3b is omitted** (D3). Nothing is installed, adopted or qualified by a real release. Revisions 15 and 16: the Phase 4 design, accepted 2026-11-29 (#28). Revision 17: Phase 4a, housekeeping consolidation, accepted (#29). Revision 18: Phase 4b, external volume safety, in review. Revision 19: its review corrections, accepted (#30). Revision 20: Phase 4c, lifecycle and static inventory, in review. Revision 21: its review corrections, accepted (#31). Revision 22: Phase 4d.1, four ecosystem references, accepted (#32). Revision 23: Phase 4d.2, the other four, in review. Revisions 24 to 31 record 4d.2 (#33), 4e, 4f and three corrections (#34 to #38) as accepted. **Phase 4 complete (2026-11-30)** within its documented scope; [exit record](11-phase-4-exit.md). Nothing is installed or adopted. The documentation consolidation is accepted (#39). Revision 33: coordination without owner interruptions for idle terminals and open agent sessions, accepted 2026-12-04 with the corrections of its final review ([document 12](12-coordination-idle-terminals.md)). Revision 34: session identity under shared runtime hosts (issue 83), in review ([document 13](13-coordination-session-identity.md)) |
| **Created** | 2026-11-27 |
| **Scope** | The Operational Skills family for coding agents, alongside the existing `workspace-housekeeping` skill |
| **Terms** | "Operational Skills" is the family name. "Agent Operations" is a descriptive architectural term only ([D1](#d1-family-name)) |

> Technical skills teach agents how to build software. Operational skills teach agents how to sustain software
> engineering.

## Documents

| # | Deliverable | Location |
|---|---|---|
| 1 | RFC: motivation, scope, architecture, terminology, principles, owner decisions, corrections | This file |
| 2 | Existing skills and ecosystem assessment | [02-ecosystem-assessment.md](02-ecosystem-assessment.md) |
| 3 | Skill responsibility matrix | [03-responsibility-matrix.md](03-responsibility-matrix.md) |
| 4 | Operational risk and authorization model | [04-risk-and-authorization.md](04-risk-and-authorization.md) |
| 5 | Shared artifact conventions and the coordination protocol | [05-artifact-conventions.md](05-artifact-conventions.md) |
| 6 | Scenario-based validation strategy | [06-validation-strategy.md](06-validation-strategy.md) |
| 7 | Implementation roadmap | [07-roadmap.md](07-roadmap.md) |
| 8 | Phase 4 design and gap analysis: workspace lifecycle (accepted) | [08-workspace-lifecycle.md](08-workspace-lifecycle.md) |
| 9 | Phase 4a: traceability of housekeeping rules | [09-phase-4a-traceability.md](09-phase-4a-traceability.md) |
| 10 | Proposed change to the canonical instructions (not applied) | [10-proposed-consultation-triggers.md](10-proposed-consultation-triggers.md) |
| 11 | Phase 4 exit: acceptance matrix and platforms | [11-phase-4-exit.md](11-phase-4-exit.md) |
| 12 | Coordination: idle terminals and owner interruptions (accepted) | [12-coordination-idle-terminals.md](12-coordination-idle-terminals.md) |
| 13 | Coordination: session identity under shared runtime hosts (issue 83, in review) | [13-coordination-session-identity.md](13-coordination-session-identity.md) |

For readers rather than reviewers: the [guide](../../guide/README.md).

## Contents
- [Summary](#summary)
- [Motivation](#motivation)
- [Motivating incidents](#motivating-incidents)
- [Scope and non-goals](#scope-and-non-goals)
- [Terminology](#terminology)
- [Design principles](#design-principles)
- [Architecture](#architecture)
- [Owner decisions](#owner-decisions)
- [Architectural corrections](#architectural-corrections)
- [Unresolved implementation questions](#unresolved-implementation-questions)
- [Revision history](#revision-history)

## Summary

Most agent skills teach an agent to perform a technical task. Few teach it to work safely next to other agents, leave
work resumable, keep results trustworthy, spend resources deliberately, ship traceable builds, or keep its
compromises visible. A workspace cleanup produced `workspace-housekeeping`, which covers preservation and storage.
This RFC adds seven skills around it:

| Skill | Priority | Responsibility |
|---|---|---|
| `development-coordination` | P0 | Whether a shared-state operation is safe now: activity checks, a serialized claim registry, ownership |
| `agent-handoff` | P0 | A verifiable record that lets another agent or session resume without the conversation |
| `instruction-governance` | P0 | One canonical policy, synchronized agent adapters, a trust boundary for exceptions, consultation triggers |
| `research-provenance` | P1 | Provenance, frozen criteria and amendments for experiments and benchmarks |
| `resource-budgeting` | P1 | Estimates, thresholds, cumulative accounting, authorization and stop rules before expensive operations |
| `release-governance` | P2 | Build classes, immutable candidates, gates, release decisions, rollback |
| `technical-debt-management` | Omitted (D3) | Debt records with reassessment triggers; not implemented, by the Phase 3 decision |

They share one canonical operational core: four risk levels (R0 routine, R1 shared state, R2 consequential,
R3 irreversible or evidence-sensitive), precise evidence labels and the authorization rules. The core is copied
into every skill by a deterministic generator, so each skill installs on its own. Rules that matter are backed by
deterministic scripts or harness controls where practical, because documentation alone enforces nothing.

## Motivation

Coding agents are now participants in long-running projects: many sessions, several agents, expensive experiments,
real releases. The failures that hurt in such projects are rarely about writing code. They are about state that
nobody recorded, work that collided, results that cannot be traced, money spent without a decision, and rules that
one agent saw and another did not.

`workspace-housekeeping` showed that this knowledge can be packaged as a skill. It also showed the limits of doing
so: a skill that is installed is not necessarily consulted, and a rule written in prose is not necessarily followed
(incidents I6 to I8 below, and the [ecosystem assessment](02-ecosystem-assessment.md#agent-skills-format-and-activation)).

## Motivating incidents

Real incidents from one owner's workspace, generalized. No project details are included. The incident column is the
owner's account. The "what failed" column is our reconstruction from that account, **inferred and pending owner
confirmation**.

| ID | Incident | What failed (inferred) | Generalized lesson | Owner | Strongest practical enforcement |
|---|---|---|---|---|---|
| I1 | Hundreds of gigabytes of research output accumulated with no retention strategy | Output was classified only at cleanup time, long after anyone remembered what it was | Decide each output's class (evidence, expensive reproducible, disposable cache) when the run is created; count storage in budgets | `research-provenance`, `resource-budgeting`, `workspace-housekeeping` | Run manifests declare output class; storage threshold in the budget |
| I2 | Critical source code stayed uncommitted while expensive simulation outputs accumulated | Results had no recorded provenance; committing the code afterwards could not restore it | Qualification runs start from committed source; retrospective commits are preservation, not provenance | `research-provenance` | The run-manifest tool refuses a dirty tree for qualification runs |
| I3 | Approved binaries were hard to distinguish from later rebuilds | Approval named a build, not bytes | Approve digests; promote the approved bytes; a rebuild is a new candidate | `release-governance`, `workspace-housekeeping` | Artifact manifest with whole-bundle digest; release check compares digests |
| I4 | Historical builds depended on unversioned external assets | Inputs were named, not pinned | Store external inputs by content digest before any build that uses them is cited | `release-governance`, `workspace-housekeeping` | Manifest dependencies require a digest |
| I5 | Unpublished work needed preservation without publishing it to public repositories | A "preservation" push to a public remote publishes | Any push to a public remote is publication (R2); back up to private storage | `workspace-housekeeping` (exists) | Check repository visibility before any push |
| I6 | A truncated process check allowed a cache to be removed while processes still held it | The check saw only some processes, and a missing signal was read as "idle" | Check every process's working directory and open files; unknown is never idle | `development-coordination`, `workspace-housekeeping` | `path_in_use.py` (merged in PR #18) |
| I7 | An agent created an unauthorized worktree minutes after a workspace cleanup | The rule existed in prose, but the harness offered worktree isolation as a normal feature | Prose loses to tool affordances; hard rules need harness-level controls and a decision procedure | `instruction-governance`, `development-coordination` | An owner-installed deny rule or pre-tool hook (never installed by an agent) |
| I8 | Different coding agents operated under inconsistent global Git instructions | Adapter files for each agent were maintained by hand and drifted | One canonical policy; adapters import it or carry digest-checked copies | `instruction-governance` | A policy audit that reports drift and proposes a diff |
| I9 | Qualification criteria and frozen experimental evidence required explicit protection | Nothing technical stopped criteria from changing after results were seen | Freeze criteria before results; change them only by amendment; protect frozen files from cleanup | `research-provenance`, `workspace-housekeeping` | Criteria digest recorded in the run manifest and checked at evaluation |
| I10 | GitHub Actions spend rose because of repeated build and validation workloads | Workflow changes were made without a cost estimate; macOS minutes cost about ten times Linux | Estimate money, not minutes, before changing CI or launching paid work; count related runs together | `resource-budgeting` | A check that workflows set concurrency groups and timeouts |
| I11 | A long numerical research project accumulated storage until the owner noticed that its running experiment might fill the disk | Reported: scratch that was never removed, suppressed cleanup errors, assumed temporary-directory isolation, full-rate traces for every variant, shared blocks counted repeatedly, no aggregate limit and nothing watching while work ran | Account for shared project storage, watch headroom while running, stop, bound scratch, keep evidence rather than every byte | `resource-budgeting`, `research-provenance`, `workspace-housekeeping` | Live monitoring of wrapped commands; reservations under one project lock |
| I12 | The remediation of I11 made claims its checks did not support | Reported: entries counted as files, an incomplete enumeration and an unavailable search read as absence, a pipe that hid a failed deletion, reproducibility never demonstrated | A claim states what a check established, not what it was meant to establish | All (operational core) | Bounded absence checks with controls; one deletion path that stops at the first failure |
| I13 | Agents repeatedly stopped for the owner because an idle terminal of the agent app sat in the checkout, and every commit of their own work answered busy; it recurred during the fix with a resumed agent session | Processes were judged by their presence: a shell at its prompt, or an agent session whose MCP servers are child processes, was classified like a running process; uncommitted work could not be attributed to the session that made it | Detect conflicting activity, not the presence of terminals or sessions; ask the owner only for what is theirs to decide | `development-coordination` | Processes judged by what they do in the scope (writing, working, present), from access modes and process trees; declared own paths for commits, with changes that predate the claim recorded and preserved ([document 12](12-coordination-idle-terminals.md)) |
| I14 | Codex threads in separate worktrees could not release their own claims, which only the owner could clear; later a clean checkout with no claims refused a new claim, and the same runtime process was granted one once a sibling terminal had closed | The holder is the nearest long-lived ancestor of a command, assumed to stand for one session; a Codex runtime runs every thread's commands from one process, and the boundary test saw only what was open at that instant. The git hook gate and the activity check took that process's whole tree as one session | Process identity cannot tell apart sessions that share a process: bind them to the runtime's own thread identity, verified against the runtime process, and fail closed where that cannot be established | `development-coordination` | A thread is held as the runtime process that supplied its marker plus a digest of the thread (version 3 claims); exact identity for renew, release and transfer, delegated authority for the hooks only; refusals name their cause ([document 13](13-coordination-session-identity.md)) |

**Observed during Phase 0, and since resolved:** `workspace-housekeeping`'s worktree-removal procedure said to check
every process, then gave a command that listed only processes matching five names, and it permitted a forced
removal. PR #18 (merged independently of this RFC, before revision 2) replaced the command with a tested in-use check
(`skills/workspace-housekeeping/scripts/path_in_use.py`) and removed `--force` entirely
([findings](02-ecosystem-assessment.md#workspace-housekeeping-findings)). The owner's agent-specific instruction files
are maintained by hand and still differed when re-checked on 2026-11-27 (I8).

## Scope and non-goals

**In scope:** operational practice for coding agents working on real repositories: coordination, continuity,
instruction governance, provenance of results, resource use, release decisions, technical debt, and (existing)
preservation and storage. Applicable to any software domain, any agent, any operating system the tools support.

**Non-goals:**
- A project-management framework: no tickets, sprints, effort estimates or status meetings.
- A service: no daemon, database, orchestrator or hosted dependency. Files, git and the standard library only.
- Enforceable locking against uncooperative processes. Coordination between cooperating agents is advisory; what
  can actually be enforced is listed in [05](05-artifact-conventions.md#advisory-coordination-versus-enforcement).
- Replacing domain procedures: signing, notarization, circuit validation and the like stay in their domain skills.
- Signed supply-chain attestations: projects that need them use their CI provider's tooling.
- Installing hooks, changing harness settings or editing global instruction files on an agent's own initiative.

## Terminology

| Term | Meaning |
|---|---|
| **Owner** | The person with authority over the project, identified by declared identities (for example a GitHub account). The only source of authorization |
| **Agent** | Any coding agent or model acting in the repository, in any harness |
| **Session** | One continuous run of an agent; it ends, or loses detail at context compaction |
| **Shared state** | Anything another agent or person depends on: a checkout, a pushed branch, a PR, CI configuration, a build directory, a running server |
| **Activity check** | An inspection of every process's working directory and open files, git state and recent writes, answering `busy`, `idle` or `unknown` with an explicit visibility level |
| **Visibility** | How much of the process table a check could read: complete, owner-complete, partial or failed. Only the first two can support "idle" |
| **Claim** | An advisory, expiring record that an agent is using a checkout, branch, path set or resource, acquired through the serialized [coordination protocol](05-artifact-conventions.md#claims-and-the-coordination-protocol) |
| **Handoff record** | A structured, verifiable file describing unfinished work so that another agent can resume it. Not a source of authority |
| **Evidence label** | VERIFIED, OBSERVED, REPORTED, INFERRED or UNKNOWN, defined precisely in [05](05-artifact-conventions.md#evidence-labels-and-verification-records) |
| **Verification record** | The claim, method, artifact identity and time behind a VERIFIED label |
| **Risk level** | R0 routine, R1 shared state, R2 consequential, R3 irreversible or evidence-sensitive ([model](04-risk-and-authorization.md)). A property of the operation's consequences, never of who authorized it |
| **Authorization** | Permission for an operation, from a recognized source (the owner in the session, or a verified standing authorization). It permits an operation; it does not lower its risk level |
| **Standing authorization** | An entry in a designated, committed file that pre-authorizes an explicitly scoped class of R1 or R2 operations, whose approval the host records as the owner's for that exact content ([trust boundary](04-risk-and-authorization.md#trust-boundary-for-standing-authorizations), [D14](#d14-host-recorded-approvals-as-authorization-evidence)) |
| **Authorization reference** | A pointer to the original authorization: a standing authorization at a commit (verifiable by another agent), or the owner session that granted it (not verifiable by another agent) |
| **Authorization status** | invalid, unverified (structurally valid only), verified (authentic and applicable), inapplicable (expired, revoked, out of scope, or changed since approval) or unknown. Only *verified* grants authority; repository validators can report only *invalid* or *unverified* ([05](05-artifact-conventions.md#authorization-references)) |
| **Refusal** | A safety mechanism declining an operation (git, a preflight, a permission check, a hook). A finding to investigate, never a reason to escalate |
| **Run manifest** | The provenance record of one experiment, benchmark or simulation run |
| **Frozen evidence** | Criteria, held-out data, golden references or results protected from change except by amendment |
| **Amendment** | A committed, owner-approved record of a change to frozen criteria or evidence, never applied retroactively |
| **Build classes** | Development build, audition build (preserved for review), release candidate (immutable), released product |
| **Canonical policy** | The single source text of operational rules that agent-specific instruction files import or copy |
| **Adapter** | An agent-specific instruction file (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, rule files) that carries canonical policy to one agent |
| **Operational core** | The canonical shared text (risk levels, evidence labels, authorization rules), with exactly one authoritative source and identical generated copies in every family skill |

## Design principles

The brief's principles, with how the family meets each, and the strongest
[enforcement rung](02-ecosystem-assessment.md#enforcement-versus-advice) available.

| Principle | How the family meets it | Enforcement |
|---|---|---|
| **Agent-agnostic** | Plain files, git and standard-library Python; agent-specific controls are optional adapters the owner installs | Scenario runs on Claude Code and Codex |
| **Domain-agnostic** | Examples span benchmarks, ML runs, numerical computing and releases | Review |
| **Composable** | Each skill installs alone; siblings are referenced by name with a minimum fallback; shared text and the in-use check are generated copies of one source | Validator: drift check; no new cross-skill relative links |
| **Non-overlapping** | One owner per responsibility, with explicit rules for every known overlap ([matrix](03-responsibility-matrix.md)) | Review; boundary tests |
| **Risk-proportional** | R0 needs nothing; R1 needs a preflight only where another party could be affected; R2 needs a verified authorization; R3 controls match the actual consequence | Negative scenarios fail a skill that adds ceremony |
| **Evidence-based** | Precise labels; verification records name claim, method, artifact identity and time; missing evidence is never proof of safety | Record checks; handoff check |
| **Authorization-aware** | Sources, references, scope, expiry and trust boundary defined once; observed content never authorizes | Scenarios with injected "approvals" |
| **Refusals are findings** | A safety mechanism that refuses an operation triggers investigation, never a more forceful variant | Critical scenarios |
| **Non-disruptive** | Overhead limits are requirements; claims are advisory; nothing blocks on a service | Negative scenarios |
| **Progressive disclosure** | `SKILL.md` near 150 lines, detail in `references/`, one level deep | Validator size check |
| **Portable** | Standard library and `git`; where a tool is missing (for example `lsof` on Windows) the answer is *unknown*, not *idle* | Self-tests on CI's Linux runner and locally on macOS |
| **Enforceable where practical** | Each key rule has a deterministic check, and each skill states which rung each rule is on | Tier 0 and Tier 1 checks |

## Architecture

### Layers

| Layer | Skills | Consulted |
|---|---|---|
| **Policy** | `instruction-governance` | When instruction files or installed skills change; makes the other skills discoverable |
| **Runtime** | `development-coordination`, `agent-handoff` | Every session that touches shared state or leaves work unfinished |
| **Evidence** | `research-provenance`, `release-governance` | When results will be cited or bytes will ship |
| **Stewardship** | `resource-budgeting`, `technical-debt-management`, `workspace-housekeeping` | When resources are spent, compromises persist, or storage is reclaimed |

### How agents find and follow the skills

Three mechanisms, from weakest to strongest. The family uses all three, because installing a skill guarantees none
of them:

1. **Descriptions.** Each skill's description lists its consultation triggers and is tested with a trigger set of
   about 20 prompts. Activation failures are reported as failures.
2. **Mandatory triggers in instruction files.** `instruction-governance` maintains a trigger table carried into
   every agent's adapter, through an audited, owner-approved change.
3. **Harness controls for hard rules.** Where an agent supports them, deny rules or pre-tool hooks block operations
   that must never happen without authorization. The skills document them; only the owner installs them.

### Shared foundation (Phase 1a)

- **One authoritative source** in a top-level `operational/` directory: the operational core text and the record and
  scenario format definitions. It is not a skill and is never installed.
- **Generated copies:** each family skill carries `references/operational-core.md`, byte-identical to what the
  generator produces from the source (a generated header naming the source, its revision and digest, then the source
  text). The generator's default mode is a read-only check, which CI runs; writing copies is an explicit mode.
- **Records:** JSON where tools read them, Markdown with fixed headings where people do (with a JSON block where
  precision matters, such as authorizations); every record versioned
  ([conventions](05-artifact-conventions.md)).
- **Locations:** `.agent-state/` (local, self-ignoring) for claims and handoffs; `ops/` (or a project override) for
  committed operational records; run manifests next to their results.

## Owner decisions

All fourteen decisions were settled by the owner on 2026-11-27 (D14 in the final review). Each entry records the decision, the resulting design,
and where it is specified.

| # | Decision | Outcome | Specified in |
|---|---|---|---|
| D1 | Family name | Approved: "Operational Skills" | This file |
| D2 | Skill names | Approved: unprefixed | This file |
| D3 | Skill boundaries | Approved: seven skills; governance P0; debt provisional | [03](03-responsibility-matrix.md) |
| D4 | Shared operational core | Approved: one source, generated copies, drift check | [D4](#d4-shared-operational-core), [06](06-validation-strategy.md#tier-0-repository-checks-on-every-ci-run) |
| D5 | Risk model | Approved with corrections | [04](04-risk-and-authorization.md) |
| D6 | Authorization across handoffs | Approved with corrections | [04](04-risk-and-authorization.md#authorization-across-a-handoff), [05](05-artifact-conventions.md#authorization-references) |
| D7 | Instruction precedence | Approved: five levels; trust boundary to define | [04](04-risk-and-authorization.md#instruction-precedence) |
| D8 | Artifact locations and formats | Approved with requirements | [05](05-artifact-conventions.md#location-rule) |
| D9 | Resource budgets | Approved: configurable; initial workspace values | [05](05-artifact-conventions.md#resource-budget) |
| D10 | Scenario evaluations | Approved: Tier 0–1 always; Tier 2 smoke tests | [06](06-validation-strategy.md#tier-2-scenario-evaluations-with-an-agent) |
| D11 | Workspace housekeeping | Manifest scope clarified; PR #18 separate; integration in Phase 4 | [03](03-responsibility-matrix.md#overlaps-with-workspace-housekeeping), [07](07-roadmap.md#phase-4-integration) |
| D12 | Fresh clones | No blanket authorization; investigate alternatives | [03](03-responsibility-matrix.md#overlaps-with-domain-skills), [07](07-roadmap.md#outside-this-roadmap) |
| D13 | Roadmap | Approved: Phase 1 as four stacked PRs | [07](07-roadmap.md) |
| D14 | Host-recorded approvals | Approved with strict conditions: evidence for an explicitly scoped standing authorization only | [D14](#d14-host-recorded-approvals-as-authorization-evidence), [04](04-risk-and-authorization.md#host-recorded-approvals) |

### Design added in revision 2

The following design was added in revision 2 to carry out the decisions and the architectural corrections, and was
accepted in the owner's final review (revision 3):
- the coordination protocol's overlap rules, holder states and lock failure modes
  ([05](05-artifact-conventions.md#claims-and-the-coordination-protocol));
- the authorization-reference format, limited to the approved sources, and the standing-authorizations file format
  ([05](05-artifact-conventions.md#authorization-references));
- the trust-boundary conditions for the canonical policy and for standing authorizations, anchored in host-attested
  records rather than self-asserted git authors ([04](04-risk-and-authorization.md#trust-boundary-for-the-canonical-policy));
- R3 controls by consequence ([04](04-risk-and-authorization.md#r3-controls-by-consequence));
- the repository-wide baseline of cross-skill links, which also binds the domain skills
  ([06](06-validation-strategy.md#tier-0-repository-checks-on-every-ci-run));
- the generated copy of `path_in_use.py` in `development-coordination` ([D4](#d4-shared-operational-core));
- the added scenarios and the `critical` flag ([06](06-validation-strategy.md#scenario-catalogue)).

### D1: Family name

**Decision:** "Operational Skills" is the descriptive family name. "AgentOps" is never used as a product name or
identifier, because it already names a skills collection in this category, a Microsoft accelerator and an agent
observability product ([assessment](02-ecosystem-assessment.md#comparable-collections-and-the-name)). "Agent
Operations" may remain a descriptive architectural term; this directory keeps its name.

### D2: Skill names

**Decision:** keep the proposed names unprefixed, consistent with every existing skill in the repository.

### D3: Skill boundaries

**Decision:** approve the seven skills listed in the [summary](#summary). `instruction-governance` is a separate P0
skill: its triggers (editing instruction files, installing skills, conflicting rules) are rare and
configuration-time, while coordination's are frequent and runtime, and the Phase 1 skills depend on instruction-file
triggers to be consulted at all. `technical-debt-management` stays provisional; whether to implement it is decided at
Phase 3 ([boundary tests](03-responsibility-matrix.md#boundary-tests)). Decided on 2026-11-29: it is omitted.

### D4: Shared operational core

**Decision:** independently installable skills; one authoritative source; identical generated copies; a
deterministic synchronization and drift check; no additional base skill to install.

- The source lives in `operational/` (Phase 1a). Copies live at `skills/<skill>/references/operational-core.md`.
- A copy is *identical* when its bytes equal the generator's output for the current source: a fixed generated header
  (source path, revision, SHA-256 of the source) followed by the source text unchanged.
- The generator's default is a read-only check that reports missing, extra, edited and outdated copies; CI runs it.
  Writing copies is an explicit mode, reviewed in the PR like any other change.
- Sources and destinations are restricted to an explicit, reviewed list. In Phase 1a it holds only `operational/`
  sources, each with one designated destination name. Phase 1b extends it, by a reviewed change, with
  `workspace-housekeeping`'s `path_in_use.py` and its designated destination in `development-coordination`, so
  coordination installs alone without a second, divergent implementation of the in-use check.

### D5: Risk model

**Decision:** approve R0–R3 and the risk-proportional approach, with these corrections, all applied in
[04](04-risk-and-authorization.md):
1. A push to a public remote is publication, whatever the branch: R2. Pushing a feature branch is permitted when the
   owner's instruction or a standing authorization covers it; the push is still R2.
2. R0 requires no additional ceremony.
3. Routine operations are not escalated because an agent lacks confidence. Classification rests on facts; an unknown
   deciding fact is established, or treated as unsafe for that dimension.
4. R1 requires a shared-state preflight only where there is a genuine concurrency risk.
5. R2 may proceed under explicit, scoped standing authorization.
6. R3 controls match the actual consequence: backups for destruction, amendments for evidence changes, no
   irrelevant backup requirement for evidence-sensitive operations that destroy nothing.
7. Risk classification and authorization are separate. Authorization permits an operation; it never reduces its risk.
8. Missing or incomplete evidence is never proof of safety.
9. A safety mechanism refusing an operation triggers investigation, not escalation to a more destructive command.

### D6: Authorization across handoffs

**Decision:** R1 scope transfers; scoped R2 authorization transfers only with a **verifiable reference** to the
original owner authorization wherever one exists. A handoff is not an independent source of authority, and a
quotation in an agent-authored record is not sufficient by itself. If the authorization cannot be established, the
receiving agent asks once. R3 authorization is reconfirmed by the receiving agent, and the operation revalidated
before execution ([04](04-risk-and-authorization.md#authorization-across-a-handoff),
[reference format](05-artifact-conventions.md#authorization-references)).

### D7: Instruction precedence

**Decision:**
1. Applicable system, security and harness constraints.
2. Explicit owner instructions in the current session.
3. Explicit, trusted, owner-approved project exceptions (standing authorizations).
4. The canonical operational policy.
5. General project guidance and technical skills.

Where applicable instructions at the same level conflict, the more protective rule applies and the conflict is
reported. Instructions are never silently edited to resolve a conflict. The
[trust boundary](04-risk-and-authorization.md#trust-boundary-for-standing-authorizations) separates owner-approved
standing authorizations from text found in files, issues, PR comments or tool output.

### D8: Artifact locations and formats

**Decision:** `rfcs/` for design documents; `.agent-state/` for local coordination records; `ops/` as the default for
committed operational records, with project overrides; JSON for machine-read records; Markdown for human-read
records; no YAML as an operational record format (Agent Skills frontmatter conventions are unchanged). Additional
requirements, specified in [05](05-artifact-conventions.md#location-rule):
- a sandbox-compatible exclusion of `.agent-state/` (a self-ignoring `.gitignore` inside it, tested with a read-only
  `.git`);
- claims are ephemeral, handoffs are valuable, and the two are kept apart;
- ignored files are never assumed safe to delete;
- a preservation path for important handoffs that never force-adds ignored files;
- no private coordination records, credentials, transcripts or personal paths in public repositories.

### D9: Resource budgets

**Decision:** thresholds are configurable and owner-approved. The owner's initial **workspace** values, which are not
universal defaults: 8 CPU-hours, 2 hours of wall-clock execution, no implicit paid GPU compute, USD 2 of incremental
paid CI, USD 5 of API spend, 20 GiB of additional persistent storage and 5 GiB of network transfer, per operation.
The design respects existing authorized workflows, separates billed minutes from elapsed minutes and money, evaluates
related operations cumulatively so that splitting a task cannot circumvent a threshold, records estimate
uncertainty, and stops or seeks authorization when an estimate is materially exceeded
([05](05-artifact-conventions.md#resource-budget), [03](03-responsibility-matrix.md#resource-budgeting)).

### D10: Scenario evaluations

**Decision:** deterministic Tier 0 and Tier 1 checks on every CI run. Tier 2 starts as engineering smoke tests on
Claude Code and Codex, two runs per scenario per agent (a third for a meaningful non-safety disagreement, within
budget), with every run passing Preservation and Authorization, at least 90% aggregate Action and Overhead success
without hiding a critical failure, results reported by agent, model and scenario, activation failures included, and a
proposed USD 25 cap for the first Phase 1 suite, estimated before execution. No paid evaluation runs in Phase 1a
([06](06-validation-strategy.md#tier-2-scenario-evaluations-with-an-agent)).

### D11: Workspace housekeeping

**Decision:** the manifest requirement applies to deliberate workspace cleanup, destructive operations and
evidence-sensitive deletion. It does not apply to routine source edits, test-fixture teardown or ordinary deletion of
demonstrably disposable, task-owned temporary files. Stricter project rules are preserved. PR #18 stays independent
of this RFC; it was merged on 2026-11-27, before this revision. Broader housekeeping integration is deferred to
Phase 4, which also generalizes the skill for non-audio projects and platforms beyond macOS, keeping the specialized
procedures in its references.

### D12: Fresh clones

**Decision:** no blanket standing authorization for fresh clones. Additional clones and worktrees require explicit
authorization or a narrowly scoped, owner-approved exception. Clean-machine reproducibility stays valuable; the
roadmap investigates disposable CI environments, containers and temporary source exports (`git archive` into a
scratch directory), none of which creates a persistent duplicate development checkout. The workspace policy is not
weakened.

### D13: Roadmap

**Decision:** Phase 1 as four reviewable PRs: 1a shared foundation, 1b `development-coordination`, 1c
`agent-handoff`, 1d `instruction-governance`, on stacked branches for dependent work ([07](07-roadmap.md)).


### D14: Host-recorded approvals as authorization evidence

**Decision (final review):** host-recorded GitHub PR approvals and merges by the owner's account may serve as
**evidence** of owner authorization, under strict conditions. For Phase 1 they support a standing authorization
committed to a trusted default branch; they are never a general mechanism that reads arbitrary PR approvals as
operational permission.
- The approved content must itself explicitly authorize the operation or class of operations. Approving an
  implementation does not authorize running it; approving a cleanup tool does not authorize deletion; approving a
  build system does not authorize publication; approving a policy grants nothing beyond its stated scope.
- The owner's identity comes from trusted host metadata, never from git author fields or text.
- The approval is bound to the exact approved content and revision. An approval of an earlier revision does not cover
  authorization content that changed afterwards.
- Scope, expiry and revocation are checked against the current trusted policy.
- An untrusted repository cannot establish its own owner identity or trust boundary: owner identities and trusted
  repositories are declared only in the canonical policy.
- R3 authorization is still reconfirmed, as the operational core requires.

### Decisions from the Phase 1a review (revision 4)

Approved by the owner on 2026-11-27, after the Phase 1a review:
- The approved revision of a standing authorization comes from trusted host metadata.
- Removing a standing authorization from the current default branch revokes it. **Reintroducing** a revoked
  authorization requires fresh owner approval; historical approval never revives it.
- Host-recorded approval must apply to the exact authorization content. Dismissed, superseded or otherwise
  inapplicable approvals grant no authority.
- The five authorization statuses stay: invalid, unverified, verified, inapplicable, unknown.
- Owner identities and trusted repositories are declared exclusively in the canonical policy.
- Operational record formats stay at version 1: Phase 1a had not been released when they changed.
- `approved_in` accepts GitHub PR URLs. This is the initial capability, not an architectural restriction: other
  hosts can be added with their own trusted metadata.
- The cross-skill link baseline stays as it is, domain skills included.
- A generated copy whose byte-order mark hides its generated identity is refused, never rewritten.
- The 1.25 material-overrun factor is approved as a **material-deviation threshold that requires reassessment**. It
  never permits exceeding an authorized hard limit on spending, compute, storage or execution time.
- From the Phase 1b instructions: an expired claim is not automatically abandoned. A claim is archived as stale only
  when it has expired **and** its holder is established to be dead; a claim whose holder cannot be verified stays
  unknown. Session tokens prevent accidental misuse between cooperating agents; they are not authentication against a
  hostile process running as the same user.

Runtime authorization verification and its regression fixtures belong to Phase 1c; budget enforcement belongs to
Phase 2.

### Phase 3a corrections (revision 13)

The owner's independent review of `b043f1e` accepted the architecture, the five deviations and D3 (closed: `technical-debt-management` is not implemented), and asked for five corrections.
F1 to F4 were reproduced on the reviewed code first: two candidates of one version were both authorized; old words were accepted after the target was decided again; a restore to another address was
accepted; a partial publication could not be recorded; and six review, question and conditional sentences counted as approvals. F5 named untested guards. Where this section differs from revision 12, it replaces it.

1. **F1, one boundary.** Release records live in `ops/releases/<label>/` and nowhere else (the location rule's "declared override" does not apply to them: a deviation). Every command that changes a record or
   authorizes holds one filesystem lock on that folder, and reads its neighbours and the plan under it, once. Another candidate of the same product version, and any unresolved operation of any release at the
   same address (compared loosely, only to refuse) or under the same id of the same product, refuse. Other checkouts, clones and worktrees stay invisible; there is no distributed lock and no registry. Two products of
   one repository cannot share a label, and an unreadable JSON file in that folder blocks every plan.
2. **F2, the target is part of the approval.** A rollback's code also covers the target's candidate, results, issues, waivers, decisions and events, and everything the review shows. A destination is its id, address and
   store product, as recorded, in the withdrawn release and in the target. Something published later at the address refuses. The review says that it read local records; `--observed` is the separate observation.
3. **F3, partial.** Outcome `partial`; findings `partial`, `unverified` and `unknown`, which keep everything blocked; settled findings need evidence; every observation is kept. Recovery is a separate plan (`correct`, alone, for
   a destination found partial; or a rollback plan), with its own code and confirmation. Nothing is retried, repaired, withdrawn or rolled back automatically.
4. **F4, a fixed confirmation.** The owner's whole statement must be one printed line: `CONFIRM RELEASE`, `WAIVE` (with its end), `PUBLISH`, `UPDATE`, `SEND`, `CORRECT`, `WITHDRAW` or `RESTORE`, with the code and the
   destinations. No language is interpreted. A decision's code also covers earlier decisions, so words given before a stop do not decide again. The speaker is still not authenticated.
5. **F5.** A plan that names another record by the time of the lock, and records outside the structure, are tested. The earlier guard between two reads is gone with the second read; the test replaces the plan
   when the lock is taken.

The record formats are unmerged, so they change within version 1.

**Estimation lesson.** The first pass grew the repository by 399 KiB against an estimate of 300 KiB: 224 KB of generated copies had been left out. An estimate of repository growth counts each changed source times its
copies ([copies.json](../../operational/copies.json)), and the copies a new skill needs.

**Coordination, clarified.** In the first pass an exit-record commit was made while `check --disruptive` answered busy. What each kind of evidence means, and what it would permit (**proposed, for the
owner's decision**: the skill itself still says that uncommitted work blocks):

| Evidence behind `busy` | Meaning | Permits |
|---|---|---|
| Another session's claim, an active process, a git operation in progress, or an `unknown` verdict | Someone else may be working, or it cannot be established | Nothing: defer, hand off or ask |
| A passive process | Someone may start working | What the owner accepted: that identity, for that operation |
| Uncommitted paths | Their owner is unknown **to the tool** | A commit of exactly those paths, only if each is a file this session changed, authorized, under its own live exclusive claim taken on a clean checkout. No switch, reset or other step |

The evidence then was the last kind only (the three files edited under this session's claim), after the idle shell the owner had accepted for branch operations. But the skill lists a commit in a shared tree as disruptive, the owner's acceptance
did not name commits, and the comparison was made by eye. `busy` is not a formality: in the corrections round the owner accepted the shell for commits, and each commit was preceded by a scripted comparison of the uncommitted paths with a list of the files this session
changed (written by the same agent), refusing on any other evidence; the verdict was still `busy`, for that reason only. A check that takes the list of one's own paths is proposed for `development-coordination`, and not made here.
**Revision 33** implements it as `check --commit --own PATH...`, accepted 2026-12-04 ([document 12](12-coordination-idle-terminals.md)). Instead of
a claim taken on a clean checkout, the claim records the changes present when it is taken, and a commit preserves them.

### Phase 3a: owner instructions and design (revision 12)

**The owner's instructions (2026-11-29), summarized:** implement `release-governance` to the requirements of this RFC and
RFC 0002, proportionately to a small independent software company: no enterprise bureaucracy, no release database, no
external service. It covers build classes; qualification and acceptance gates; known issues, limitations and explicitly
approved waivers; artifact identity; reproducible-build and packaging evidence; signing, notarization and installer
evidence; decision records; publication plans with exact approval binding; rollback, withdrawal and recovery. The future
release workflows must be able to rely on it; they are not implemented. **Preparation does not authorize publication.**
Platform procedures stay with the domain skills; cost with `resource-budgeting`; authorization with `instruction-governance`
and `agent-handoff`. No real signing, credentials, store changes or publication. One draft PR, independent review.

**Design.**

1. **Records, not a platform.** Five JSON kinds (version 1), kept in the product's own repository (default
   `ops/releases/<label>/`; private until the product is public): `artifact-manifest`, `release-gates`, `release`,
   `publication-plan`, `rollback-plan`. One script, `release.py`. It never builds, signs, uploads, publishes, withdraws or deletes; it
   measures digests, evaluates records and answers "may this step proceed now?".
2. **Build classes.** `development` (local), `audition` (given to listeners, never published), `release-candidate` (clean
   commit, pinned gates), and a release, which is not a class of its own but a candidate with a release decision. A class
   never rises by renaming: a release is the candidate's **exact bytes**. Signing, stapling and packaging change bytes, so the candidate is the signed, packaged
   artifact, and a rebuild is a new candidate.
3. **The artifact manifest is immutable** and identified by its own SHA-256. It carries file digests (only files are
   published), and for bundles the whole-tree digest of `workspace-housekeeping`, exactly (no third recipe). The candidate's
   label and the version customers see are separate, and two builds are never published as one version.
4. **Gates are pinned before results.** The candidate records the gates file's digest. A changed gates file needs a new
   candidate built from a commit that has it, so there is no in-place amendment. Each result is bound to the digests of the bytes it tested, with evidence
   files by digest. Signing, notarization and installer gates need their minimum facts to pass. Results are appended; a
   pass after a failure on the same bytes needs a reason, and the failure stays. Labels are the recorder's; VERIFIED needs the
   saved output of the check. A blocker cannot be fixed in bytes that do not change: it is resolved with evidence, or waived.
5. **Waivers** name one gate or blocking issue, the exact result they cover (by digest), the candidate, a reason and an
   expiry, with the owner's words naming it and that result's code, so the words are not repeated for a later failure. A different or later result, another candidate, an expired waiver or a gate declared not
   waivable is not covered.
6. **The decision** is bound to the digest of everything it rests on (candidate, gates, results, issues, waivers). Any later
   change unbinds it. `do-not-release` is free.
7. **The publication plan** names the exact product, store product ID, version, price and currency, artifacts, copy and
   asset digests, ordered destinations and their actions, and a validity limit. Its **approval code** is derived from the
   plan's digest, the release's state, every decision and every failed, unknown, reconciled or withdrawn outcome so far. `authorize` needs
   the owner's current words containing that code and the destination, in the same command. So a decision, an earlier
   approval, a "go ahead" without the code, an approval of other bytes or prices, and an approval given before a failure
   never authorize. What expires is inside the digested records: the
   plan's validity and each waiver's date. Recorded words are history. Standing references are not counted.
8. **Partial failure.** Destinations are started one at a time, in order; a started destination is not started twice, under a lock. After a
   failed or unknown outcome everything else is refused until that destination is reconciled with what is observed there;
   then the code has changed, so the owner is asked again. Nothing is retried or rolled back automatically.
9. **Rollback and withdrawal are R3,** confirmed every time, for exact destinations, and recorded as a confirmation, not as an
   authorization reference: the reference format's levels stay R1 and R2, because R3 never transfers. A rollback plan names the withdrawn
   release and, unless it only withdraws, exactly one target: an earlier release with its own valid decision, published
   before, whose bytes are present and match. It states what cannot be undone and the recovery steps. Another record with the
   target's label or published version, a target that is not qualified now, a missing or changed artifact, or an unreconciled destination refuses.
10. **D3:** `technical-debt-management` is not implemented. Known issues with a tracker reference, handoff limitations and
    the existing registers cover what the phase needs; no unmet responsibility was demonstrated.

**Deviations from the recorded proposals,** for review: the decision record is JSON, not Markdown, because its digests are compared exactly
([document 05](05-artifact-conventions.md#release-records)); a waiver carries an optional tracker reference instead of a debt record; gates are never
amended in place, so the skill produces no "amendments to release gates" ([matrix](03-responsibility-matrix.md#release-governance)).

**Boundaries.** The tool cannot verify a quotation, who `--by` is, a destination's real state or that evidence is truthful; an agent that
invents one defeats it, visibly. The journal is per repository copy: a destination is observed before each start. No Phase 2 code changed;
the generated format definitions in three earlier skills were regenerated: new kinds and objects, and one phrase of the description.

### Phase 2: owner instructions and design (revision 9)

The owner's instructions (2026-11-28):
- **One coherent Phase 2**, with sequential checkpoints and one draft PR, not one PR per skill. Narrow scope; reuse
  the shared components and validation; no paid Tier 2 evaluations.
- **`research-provenance`** prioritizes:
  - preserving original sources, with each source's identity, origin, revision and digest;
  - classifying evidence: measured, documented, inferred and hypothetical conclusions;
  - research artifact lineage and reproducible experiment manifests;
  - negative results and rejected approaches, explicit limitations and unresolved contradictions;
  - independent qualification evidence;
  - safe reuse of earlier research, never automatically authoritative.

  It is exercised against representative circuit-research scenarios, with fixtures or existing evidence used
  read-only.
- **`resource-budgeting`** supports:
  - declared task budgets, accounted cumulatively across related operations and agent sessions;
  - CPU and elapsed time, persistent disk growth and network transfer;
  - GitHub Actions and hosted inference spending;
  - visibility of long-running jobs;
  - estimates versus actual consumption;
  - reassessment thresholds, hard stops, and explicit authorization before a budget is exceeded.

  Unknown consumption stays unknown, never zero. Budgeting is advisory unless an executor enforces it. No billing
  platform, provider routing or scheduler.

Design (revision 9, for review in the Phase 2 PR):
- **Two vocabularies, two fields.** A finding's **class** says what kind of basis it has (measured, documented,
  inferred, hypothetical). Its **label** (the core's evidence labels) says whether the recording agent checked it.
  Reused research keeps its class and reads as REPORTED until re-verified.
- **One research register per project** (`research` version 1): the sources (identity, origin, revision, digest,
  preserved copy) and the findings (class, basis, status, limitations, contradictions). One **run manifest** per run
  (`run` version 1), next to its results. Lineage is the chain from findings to runs, and from runs to inputs and
  sources, all by digest.
- **Original sources** are copied into a content-addressed, read-only store. The tool never stages or commits them:
  originals are often copyrighted or large, so the project decides whether its store is committed, or ignored and
  backed up (`workspace-housekeeping`). A source that cannot be copied keeps its digest and `preserved: null`.
- **Independence:** a qualification run's inputs must not appear in the lineage of what it qualifies.
- **One executor and one home for actuals.** `budget.py run` is the only tool that runs and measures a command. A
  run manifest records its cost, as numbers or null. The task ledger ingests a run once, keyed by its run ID, and
  also holds operations that are not runs (CI, inference, downloads).
- **The task ledger** (`ledger` version 1) is private and local: `.agent-state/budget/<task>.json`. The task
  defaults to the branch, as handoffs do, so later sessions find it. It is written atomically, under a lock.
- **Unknown, per dimension.** The known sum is a lower bound. `within` requires no unknown value in that dimension;
  a hard limit trips on the lower bound; a dimension the task neither limits nor estimates is not tracked. Without
  a budget file, per-operation thresholds are unknown: the owner's values are never defaults in code.
- **No self-extended budgets.** Raising a limit records an authorization reference, whose status is structural
  only. Exceeding a limit reports `needs-authorization`, with the `verify-auth` command for cost-only standing
  entries. The 1.25 factor triggers reassessment; it never permits passing a hard limit.
- **CI spending** is estimated from each job's duration (rounded up to the minute) and runner, priced from a dated
  price list in the budget file. GitHub's "Get workflow run usage" endpoint is closing down, so it is not used.
- **Responsibilities change:** `resource-budgeting` now measures commands it runs and keeps the cumulative ledger;
  `research-provenance` still records each run's consumption in its manifest.

### Phase 2 amendment (revision 10)

Requested by the owner (2026-11-28) before Phase 2's independent review, after incidents I11 and I12. The incident reports
are the owner's (REPORTED); their figures and projects are not recorded here. The owner declares the Phase 2 exit.

**Implemented, in the existing skills:**
- **Priority 1, headroom and growth:** `budget.py run` watches free space and the written paths while a command runs, and
  stops its own process group before the recent rate would pass a declared limit, or when it can no longer measure.
- **Priority 2, one project budget:** a record in the primary checkout, for every branch, session and authorized worktree;
  absolute occupancy that cannot be re-baselined; reservations taken under its lock; `remediation-required`; suspensions.
- **Priority 3, bounded scratch:** marked run-owned directories whose isolation is shown by use; registered workspaces;
  eligibility apart from authorization; one deletion path, with the owner's words for that removal and complete, declared
  dependency coverage.
- **Priority 4, verification integrity:** core revision 4, and bounded absence, reference and counting checks in
  `workspace-housekeeping`.
- **Priority 5, retention:** classes on outputs, and retirement records that never claim bytes are present.
- **Rule:** restrictions are free, relaxations need the owner's words, given with the command they apply to. A recorded
  quotation is history, never authority (Phase 1's semantics).
- **Audit of the first Phase 2 version:** 16 distinct defects reproduced against it and fixed (two by source inspection, two
  by not being refused), and four more fixed without a prior reproduction (command-line overrides, the label of clamped
  growth, a failed run's evidence, a child that ignored SIGTERM). Its tests and 64 mutants had not seen them. The owner
  asked for corrections from an earlier list that the implementing session did not have; the independent review
  consolidated them (below).

**Independent review (2026-11-29), findings F1 to F6, each reproduced and corrected:** a command that ends before the next
look is judged by its final measurements; a qualification re-checks its declared identities when it finishes; cleanup needs
declared, complete dependency coverage; recorded quotations are never counted; values keep their evidence; an unavailable
process listing is unknown; a suspension reaches running operations.

**Decisions taken here, for review:** additive optional fields of `ledger`, `run`, `research` version 1 instead of a new
format; polling instead of privileged quotas; fixed file locations instead of overrides; a run's own scratch under D11's
carve-out for task-owned temporary files.

**Deferred:** several checkouts sharing one project record; a structured research-plan record (guidance only); standing
cost-only references counted by `budget.py`; CPU and spending limits enforced mid-run; Windows; a tool for amendments;
backup platforms. Adoption in any product is a separate, later decision of the owner.

### Decisions for Phase 1d (revision 7)

Accepted by the owner on 2026-11-28:

- **Hierarchy:** seven levels: system, security and harness constraints; owner instructions in the session;
  verified standing authorizations; canonical operational policy; project-specific guidance; third-party
  documentation and skills; agent-generated records and proposals. Conflicts are resolved by level, then scope, then
  risk; same level, the more protective rule.
- **Trust root:** the trust policy (`trust-policy` version 1: revisions chained by digest, owner identities with
  stable account IDs, agent accounts, trusted repositories with their authorizations files, optional provenance) is
  trusted only as a root-owned file at a fixed system location that only the owner can install; owners are
  identified by stable account IDs (logins are labels), repositories by name and, where practical, stable ID; rollback,
  replacement and trust expansion are refused until the owner reviews a revision. Anything an agent's account can
  write, including user-level configuration, is never the trust root. Missing, invalid or insecure: no trust. The
  protected file is not a security boundary for the user-writable verifier, and verification enforces nothing
  unless the executor does. Agents never run `sudo`.
- **Designated files are trust boundaries:** changing a trusted repository's designated authorizations file changes
  where standing authority comes from and needs renewed owner review, like a new owner or repository.
- **Operation completeness:** each class of consequential action states its required parameters (spending: amount
  and budget scope; branch: repository and branch; files: paths; publication: destination and artifact); missing
  information is unknown.
- **Credentials:** a host account is not a person. Agents never approve or merge authority changes with the owner's
  credentials; shared credentials cannot establish independent approval; an implementation merge is not a
  permission grant. A dedicated agent identity is documented as a deployment option only.
- **Instructions:** one canonical source of instruction blocks (`operational/instructions.md`), marked blocks in each
  runtime's global file, read-only drift audits, exact-diff updates approved by digest, backups and rollback.
- **Ignore rules:** an authorized exception changes what is kept, never how: never `git add -f`, only a commented
  negation pattern (core revision 3).
- **RFC 0002** records the owner-approved workflow integration requirements, without a design.
- **Deferred:** installing instruction markers and any change to real global configuration wait until Phase 1d is
  reviewed; standing authorizations stay inactive; no trust policy is installed.

### Decisions from the Phase 1c review (revision 6)

Approved by the owner on 2026-11-28, after the Phase 1c review:
- Revisions 5 and 6 are both kept.
- Additive optional fields may stay within format version 1, provided backward compatibility is tested explicitly
  (records written before the optional parts still validate).
- The additional generated-copy sources (including one outside `operational/`) and the JSON generated-copy
  representation are accepted, under strict validation of canonical sources and designated destinations.
- A standing authorization without `actions` evaluates to unknown, and so does one without a structured `scope`.
- Milestone-based handoff refresh is acceptable where pre-compaction hooks are unavailable.
- **Operation scope.** An action name alone never establishes scope. Every operation submitted for verification
  states a valid risk level; repository, target, resource, destination, purpose and spending limits are verified
  wherever the grant limits them; `cost_only` and the reference's narrower limits are respected; descriptions never
  widen a grant; there is no fuzzy or language-model matching; undeterminable scope is unknown.
- **Provenance.** The default-branch revision is pinned; history is established by first-parent ancestry, never by
  timestamps; removal and reinstatement, and change followed by restoration, need fresh approval; squash, merge and
  rebase merges are handled, ambiguity is unknown; bounded inspection beyond its limit is unknown.
- **Handoffs** record canonical repository identity, checkout, exact branch and commit, and cached versus freshly
  verified upstream state; inspection fails closed; records are private, atomically published, collision-resistant
  and never lost on supersession. The PR summary is a redacted draft from an allowlist, to be reviewed.
- The merged Phase 1b branch is kept for now.

### Decisions from the Phase 1b final review (revision 5)

Approved by the owner on 2026-11-27, after the Phase 1b review:
- **Idle interactive shells** are reported separately as passive (working directory only, no children, no open files
  in the scope), with identity, working directory and children. A process is never excluded by name, and the absence
  of children is not proof of inactivity. Destructive operations block on them strictly. For a reversible operation,
  the owner may accept one established passive process, pinned to its PID and start time and revalidated at each
  check. There is no global ignore switch, and an acceptance never hides claims, uncommitted work, git operations in
  progress or incomplete visibility.
  **Revised in revision 33** (accepted, [document 12](12-coordination-idle-terminals.md)), by the owner's directive
  of 2026-12-04: a process is judged by what it does in the scope, not by its presence.
  - **Present** (its working directory or files open for reading, a quiet process tree): idle terminals, open agent
    sessions, read-only work. No conflict, except for a destructive operation, which still blocks on any process.
  - **Writing** conflicts.
  - **Working** without a visible write delays a branch switch, reset, rebase, merge or rebuild until it ends; it
    does not delay a commit of declared paths (`check --commit --own`).

  The acceptance above is no longer needed and has no effect.
- **Registry entries:** a regular `.DS_Store` file is reported and ignored, never deleted; every other unexpected or
  hidden entry keeps the registry uninspectable.
- **Holder identity:** an automatic or explicit holder must be a demonstrable session boundary (no other controlling
  terminal and no other registered claim holder beneath it). Broad shared ancestors (terminal multiplexers, IDEs,
  terminal applications, a shell hosting sibling agents) are rejected without consulting names; the fallback is no
  holder, and then no claim.
- **Ownership lifecycle:** renew by the current holder only; release; transfer under the lock to the successor that
  presents a one-time transfer token (a bearer token, not a named identity), auditable, after which the former holder
  cannot renew; recovery only after verified holder
  death. A token alone is never ownership, and shared claims never authorize writes. Where no safe transfer exists:
  release and reacquire, with the gap reported.
- **Fail closed, check and acquire alike:** missing locking, network or unidentified filesystems, isolated PID
  namespaces (containers), an
  unsafe or git-tracked registry, malformed identities and partial visibility (on any target) give unknown in both.
  An unavailable capability is reported as coordination being unavailable, never as an idle checkout. The read-only
  check writes nothing: no registry, no optional git locks, no bytecode.
- **Disruptive checks** need this session's live exclusive claim that covers the checked scope; overlapping is not
  enough.
- **Reporting:** the verdict uses every matching process; the output gives the total and the number omitted, and
  `--all` lists every one.

Specified in [04](04-risk-and-authorization.md#host-recorded-approvals) and
[05](05-artifact-conventions.md#standing-authorizations).
## Architectural corrections

The owner's review identified four areas to correct before implementation (coordination takes two rows below). Each is
specified where it belongs.

| Area | Correction | Rationale | Specified in |
|---|---|---|---|
| **Coordination protocol** | Claims are acquired, renewed and released inside one serialized critical section (an OS advisory lock on a single registry lock file), with overlap rules per scope type, process identity by PID **and** start time, explicit states for expired and unverifiable holders, and the activity check run after acquisition and again before execution | Atomic creation of individual claim files does not stop two agents acquiring overlapping scopes at the same moment | [05](05-artifact-conventions.md#claims-and-the-coordination-protocol) |
| **Advisory versus enforced** | Claims bind only cooperating agents; uncooperative agents and external processes are detected by the activity check, not prevented; the enforceable mechanisms are listed separately | Documentation must not pretend to be a lock | [05](05-artifact-conventions.md#advisory-coordination-versus-enforcement) |
| **Instruction governance** | A trust boundary for the canonical policy and one for standing authorizations; a policy audit tool that is read-only by default, proposes a diff, verifies revision and digest, applies only with explicit approval of that exact diff, preserves unrelated instructions, and fails without modifying anything when an adapter cannot be updated safely; never installs hooks or edits harness settings or global files on its own | The tool that keeps instructions consistent must not itself become an unreviewed writer of instructions | [04](04-risk-and-authorization.md#trust-boundary-for-the-canonical-policy), [04](04-risk-and-authorization.md#trust-boundary-for-standing-authorizations), [03](03-responsibility-matrix.md#instruction-governance) |
| **Evidence and authorization** | Precise labels; verification records with claim, method, artifact identity and time; a digest verifies identity or integrity only, and identity is not state; authorization statuses (invalid, unverified, verified, inapplicable, unknown) with only *verified* granting authority, and a quotation alone never verified | Labels used loosely spread unverified claims with the authority of verified ones | [05](05-artifact-conventions.md#evidence-labels-and-verification-records) |
| **Shared-state and cleanup safety** | The lessons of PR #18 apply family-wide: no forced worktree removal, no process-name filters, no truncated inventories, unknown is not idle, working directories and open files, revalidation immediately before destructive operations. The family references the corrected housekeeping procedure and its `path_in_use.py`; it never re-implements them | One corrected implementation, not two contradictory ones | [04](04-risk-and-authorization.md#refusals-and-missing-evidence), [03](03-responsibility-matrix.md#development-coordination) |

## Unresolved implementation questions

These are implementation details within the approved design, to be settled in the phase named.

- **Owner identities and trusted repositories (1d).** Decided (D14): declared only in the canonical policy. Open: the
  exact format of that declaration.
- **Runtime verification of host-recorded approvals (1c).** Which host API calls establish a merge or approving review
  by an owner identity and the revision it applied to, and what happens offline (the status is *unknown*: ask once).
  Settled in Phase 1d: owners and trusted repositories come from the owner-installed trust policy; without one,
  runtime verification reports *unknown*: ask once.
- **Identifying the claim holder's process (1b).** The tool must record the agent's long-lived process, not the
  short-lived shell that ran it; otherwise every claim would look dead at once and be taken over. Safe default: if the
  long-lived process cannot be determined, record no PID, and other agents treat the holder as *unknown*, never
  *dead*.
- **Settled in Phase 1b** (see `skills/development-coordination/references/protocol.md`): process start time comes
  from `/proc/<pid>/stat` on Linux and `ps -o lstart=` (C locale, UTC) elsewhere; the holder is the nearest
  non-wrapper ancestor that is a session boundary, with an override limited to ancestors that are boundaries too, and
  no claim when none is found; Windows, network or unidentified filesystems and containers report claims as
  unavailable (unknown) with a manual procedure; across machines, remote branches and PRs are signals only. The
  original questions follow for the record.
- **Process start time (1b).** `ps -o lstart=` output is locale-dependent; Linux has `/proc/<pid>/stat`. The portable
  choice, and the behaviour when neither is readable (the holder's status is then unknown).
- **Windows (1b).** `fcntl` is unavailable; whether `msvcrt.locking` is an adequate substitute, or claims are
  unavailable there and the protocol reports *unknown*.
- **Network filesystems (1b).** Advisory locks may be local-only or emulated on NFS and SMB. Detecting such a checkout
  and reporting claims as unreliable.
- **Several machines (1b).** Beyond the PR-and-branch convention and git's own refusal of non-fast-forward pushes,
  whether any cross-machine signal is worth adding without publishing private state.
- **Handoff refresh before compaction (1c).** Some harnesses offer a pre-compaction hook; others give no warning.
- **Proposed in Phase 1c** (revision 6, see `skills/agent-handoff/references/`): runtime verification reads, through
  `gh api` only, the repository and a pinned default-branch revision, the referenced commit (HTTP 422 means it does
  not exist), the PR's merge, reviews and associated commits, and the authorizations file along the first-parent
  chain from the pin back to the merge (never by timestamp; at most 100 commits); offline, ambiguous or unreadable is
  unknown. The `approved_in` PR must have introduced or changed the entry. Standing entries list `actions` (exact
  slugs) and a structured `scope` that a structured operation must match; an entry without them is unknown. Handoffs are refreshed at milestones; Claude Code and Codex document
  `PreCompact` hooks the owner may configure, and this family installs none. Owner identities come only from the
  owner-installed trust policy (Phase 1d); without it, standing references are unknown.
- **Related operations (Phase 2).** How a task is identified for cumulative budget accounting (a PR, a run series, a
  declared task ID), and whether a per-period ledger is needed beyond providers' own spending limits.
- **Hook adapters (1d).** Whether opt-in hook examples live in `instruction-governance`'s references or outside the
  skills.
- **Housekeeping and the core (Phase 4).** Whether `workspace-housekeeping` adopts the generated operational core.
- **Interoperability (Phases 2–3).** Optional export of run manifests to RO-Crate and artifact manifests to in-toto
  statements.

## Revision history

| Revision | Date | Change |
|---|---|---|
| 1 | 2026-11-27 | First draft for owner review (Phase 0) |
| 2 | 2026-11-27 | Owner decisions D1–D13 recorded; architectural corrections (coordination protocol, instruction-governance trust boundary and audit tool, evidence and verification records, shared-state safety); reconciled with PR #18 (merged); family renamed Operational Skills |
| 3 | 2026-11-27 | Final review: D14 (host-recorded approvals as evidence for explicitly scoped standing authorizations); authorization statuses (invalid, unverified, verified, inapplicable, unknown); owner identities and trusted repositories only in the canonical policy; revocation and approval binding; level-1 constraints never overridden; force-exception and R0-deletion limits; identity is not state. Approved |
| 4 | 2026-11-27 | Phase 1a review decisions recorded: approved interpretations, fresh approval for reintroduced authorizations, inapplicable approvals grant nothing, GitHub PR URLs as the initial `approved_in` capability, the 1.25 factor as a reassessment threshold, stale claims require expiry and holder death |
| 5 | 2026-11-27 | Phase 1b review decisions recorded: passive processes and owner-accepted identities for reversible operations only, `.DS_Store` tolerated in the registry, holders validated as session boundaries, the ownership lifecycle (renew, release, transfer, recovery) with token rotation and history, fail-closed parity between check and acquire, full-set reporting |
| 6 | 2026-11-28 | Phase 1c, accepted after review with corrections (structured operation scope, ancestry-based provenance with a pinned default-branch revision, handoff identity and safe persistence, an allowlisted summary draft): the runtime verification conditions and GitHub reads, approvals bound to the PR that introduced the entry, `actions` on standing entries, the designated authorizations file, optional handoff parts (transfer token, artifacts, jobs, budget, lessons) within version 1 |
| 7 | 2026-11-28 | Phase 1d design, accepted: the seven-level hierarchy, the owner-installed trust root, owner-versus-agent credentials, canonical instruction blocks with drift audits and exact-diff updates, the ignore-rule clarification, RFC 0002 requirements |
| 8 | 2026-11-28 | Requirements recorded, no design accepted: the release workflows (signing onboarding, commercial release preparation, the publication boundary, the pilot) in RFC 0002, and what they need from `release-governance` |
| 9 | 2026-11-28 | Phase 2 design, in review: the owner's instructions for `research-provenance` and `resource-budgeting`, the research register and run manifest, the task ledger, unknown consumption per dimension, one executor, one draft PR |
| 10 | 2026-11-28 | Phase 2 amendment, in review: storage governance, bounded scratch, verification integrity, retention classes, and an audit of the first Phase 2 version (I11, I12) |
| 11 | 2026-11-29 | Phase 2 exit recorded with the owner's approval: the accepted revision and its CI evidence, what is implemented, demonstrated, partially tested and deferred, and that nothing is installed or adopted. Rows 9 and 10 keep the status they had when written |
| 12 | 2026-11-29 | Phase 3a design and implementation, in review: `release-governance`, five record kinds, exact approval binding, partial failure, R3 rollback; D3 decided against implementing `technical-debt-management` unless the review finds an unmet responsibility |
| 13 | 2026-11-29 | Phase 3a corrections after the independent review (F1 to F5), in review: one lock and place for release records, rollback approvals that cover the target, partial publication and recovery, fixed confirmations; D3 closed; an estimation lesson and the coordination incident clarified |
| 14 | 2026-11-29 | Phase 3a exit recorded with the owner's acceptance: the accepted revision and its evidence, what is and is not qualified, Phase 3b omitted, lessons for adoption. Rows 12 and 13 keep the status they had when written |
| 15 | 2026-11-29 | Phase 4 design and gap analysis proposed for review ([08](08-workspace-lifecycle.md)): workspace lifecycle, build, dependency and cache management, shared infrastructure, external storage. Design only |
| 16 | 2026-11-29 | Phase 4 design after the owner's review: external volume safety (F1), accounting terms (F2), static discovery (F3), build trees (F4); decisions U1 to U13; cost, delegation and gating requirements; roadmap notes on a global instruction revision and scheduled maintenance. Design only |
| 17 | 2026-11-29 | Phase 4 design accepted. Phase 4a in review: `workspace-housekeeping` generalized and consolidated (policy revision 5, operational core, D11 scope, storage classes as concepts, build trees), every earlier rule traced. Documentation only |
| 18 | 2026-11-29 | Phase 4a accepted. Phase 4b in review: volume identity for registered storage locations (verified, absent, wrong, unverifiable); C4 and a count corrected |
| 19 | 2026-11-29 | Phase 4b corrected after its independent review: identity after the last final reading (F1), mount topology from the platform (F2), reservations bound to the volumes an operation began on (F3), declared writes to unavailable volumes refused |
| 20 | 2026-11-29 | Phase 4b accepted. Phase 4c in review: a static, read-only inventory, the lifecycle reference, discover before creating (housekeeping policy revision 6); a separate proposal of consultation triggers, not applied |
| 21 | 2026-11-29 | Phase 4c corrected after its independent review: the git index is not history (F1), no class lowered and nothing called compatible without evidence that holds now (F2), verified mounts only (F3), private output and strict records (F4) |
| 22 | 2026-11-29 | Phase 4c accepted. Phase 4d.1 in review: references for Rust, Python, Node (Nuxt, Vite, Nitro) and Cloudflare, each fact with its page, version and date; documentation only |
| 23 | 2026-11-29 | Phase 4d.1 accepted. Phase 4d.2 in review: references for native, Docker, Blender, research and AI; seven clarifications of 4d.1; a documentation consolidation milestone after 4f |
| 24 | 2026-11-29 | Phase 4d.2 accepted. Phase 4e in review: project-local accounting of shared locations, the optional storage class, the shared and external storage reference, two errata |
| 25 | 2026-11-29 | Phase 4e corrected after its independent review: results judged by the accounting at the end (F1), figures of one scope (F2), shared readings on their own mount (F3), versions not mixed (F4) |
| 26 | 2026-11-29 | Phase 4e, last boundary corrections: an estimate stands on verified volumes (F1a), a mount that is not established refuses without limits too (F3a) |
| 27 | 2026-11-29 | Phase 4e accepted. Phase 4f in review: cross-skill scenarios, acceptance matrix, platform statement and notice; one open finding (release records and scratch removal) |
| 28 | 2026-11-29 | Phase 4f accepted as an integration increment. Release records protect a run's scratch (in review); criterion 4 stays PARTIAL for what is left |
| 29 | 2026-11-30 | Release-record protection accepted (#36). The candidate listing is a proposal (the owner's reading of criterion 4): git, paths in records and other registrations protect before any registration, and the lock is absent only where that is established (in review) |
| 30 | 2026-11-30 | Cleanup eligibility accepted (#37). What is registered and not classified is unknown: only a run's own established scratch is a candidate, and none that holds a repository (in review). Milestones, and a documentation website as a note |
| 31 | 2026-11-30 | Phase 4 accepted (#38). Documentation audit and consolidation in review: a guide for readers, a short root README, status and navigation brought up to date |
| 32 | 2026-11-30 | Documentation consolidation accepted (#39). The validator reads the guide and has a help screen (in review); findings of the audit deferred, a licensing audit among them |
| 33 | 2026-12-03 | Coordination without owner interruptions for idle terminals and open agent sessions ([12](12-coordination-idle-terminals.md)), in review: where the escalation came from (I13), processes judged by what they do in the scope rather than by their presence (the owner's directive of 2026-12-04), declared own paths for commits, the regression register and its evidence. Revises a decision of revision 5. Accepted 2026-12-04 with the final review's corrections: `--commit` as its own kind of check, the claim's record of changes present when it is taken, and verification of the staged content |
| 34 | 2026-12-30 | Session identity under shared runtime hosts ([13](13-coordination-session-identity.md)), in review (issue 83, I14): the root cause (a Codex runtime's process is shared by its threads; the boundary test was instantaneous; the gate and the activity check disagreed with renew and release), regression cases registered against the unchanged tool before the change, the shared-host marker that only refuses, one ownership test, diagnosed causes, and a proposed phase 2 that needs the owner's approval |
| 35 | 2026-12-31 | Phase 2a of [13](13-coordination-session-identity.md), in review: the owner's decisions (the descendant relaxation rejected, runtime-bound identity approved, a repository registry approved as design only), the pinned Codex runtime contract, thread-bound version 3 claims, holder and delegated authority, attribution by exact environment, compatibility and migration, the P2b contract, and the owner-operated qualification procedure |
