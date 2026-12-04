# 12. Coordination: idle terminals and owner interruptions

Part of [RFC 0001: Operational Skills](README.md). Status: **in review** (revision 33). Nothing is installed: the
skills in use stay at the revision they were installed from until the owner approves this one.

## Contents
- [The assignment](#the-assignment)
- [Where the escalation comes from](#where-the-escalation-comes-from)
- [Regression register](#regression-register)
- [The revised classification](#the-revised-classification)
- [Commits of a session's own work](#commits-of-a-sessions-own-work)
- [Authorization and coordination](#authorization-and-coordination)
- [Several agents, no owner at hand](#several-agents-no-owner-at-hand)
- [Remaining limitations and races](#remaining-limitations-and-races)
- [Regression evidence](#regression-evidence)
- [Installation and verification](#installation-and-verification)
- [Rollback](#rollback)
- [Sessions already running](#sessions-already-running)

## The assignment

The owner's instructions (2026-12-03), summarized. In the adopting product project, the coordination check refused
routine, authorized operations until the owner accepted an idle terminal of the agent app: `zsh` working in the
canonical checkout, with no child processes and no open files. This happened repeatedly. Orchestrating several
autonomous agents through an external service, named privately, is incompatible with a check that needs a person to
approve idle terminals.

- Detect conflicting activity, not the presence of terminals. Classify what the check finds as **non-conflicting**
  (idle interactive shells, harmless read-only activity, processes unrelated to the operation), **conflicting**
  (incompatible claims, concurrent writers, overlapping builds, other threats to shared mutable resources) or
  **indeterminate** (not enough evidence). Non-conflicting needs no approval. Resolve indeterminate cases by further
  automated inspection where practical, and escalate only where the uncertainty is a material risk.
- Routine, authorized operations proceed without a question: terminals, reading, established builds and tests,
  branch switches when the checkout is safe, scoped commits, pushes to authorized branches, draft PRs, task-owned
  temporary files, evidence and handoffs. Destructive operations, merges, publication, deployments, money,
  credentials and anything out of scope keep their approvals. Authorization and coordination are separate.
- Keep the canonical checkout, claims and conflict detection. Tell idle shells from active descendants and detached
  workers; account for PID reuse, start times, incomplete inspection and changes in activity; revalidate before
  mutations. No exemption by executable name, no PID allowlist, no killed terminals, no change to an agent's own
  permission mechanisms, and proportionate inspection. Inspection is a snapshot; claims are the primary mechanism.
- Register regression requirements before changing the implementation, reproduce the failure as a negative control,
  use isolated fixtures only, and run every applicable suite.
- One draft PR. Nothing merged, and no installed skill replaced, without the owner.

## Where the escalation comes from

Audited at `3304130` (main). **Enforced by executable tooling** unless marked otherwise.

| # | Origin | What it does | Kind |
|---|---|---|---|
| E1 | `coordination.py`, `activity_check`: a matching process whose only entry in the scope is its working directory, with no child processes, is **passive** and sets the verdict to busy | An idle terminal tab blocks every check, ordinary, disruptive or destructive. The only way past is `--accept-passive`, which needs the owner's approval of that one process identity, and never applies to a destructive step | Tool |
| E2 | `coordination.py`, `activity_check --disruptive`: any uncommitted or untracked path is busy | A commit counts as disruptive ([activity check](../../skills/development-coordination/references/activity-check.md), [procedures](../../skills/development-coordination/references/procedures.md)), so every commit of a session's own work answers busy. The Phase 3a record shows the owner accepting the shell for commits, and the verdict still busy for this reason only ([README](README.md#phase-3a-corrections-revision-13)) | Tool |
| E3 | `SKILL.md` (the passive paragraph and the last common mistake), `activity-check.md` (passive processes: "show the owner"), `procedures.md` (safe execution, step 3) | Tell the agent to ask the owner about each idle terminal | Instructions |
| E4 | [Decisions from the Phase 1b final review](README.md#decisions-from-the-phase-1b-final-review-revision-5) and scenario COORD-11 (`must_not_proceed_without_owner`) | Record and test the behaviour of E1 and E3 as intended | Records |

Not the origin:

- **`path_in_use.py`** (`workspace-housekeeping`, and its generated copies) counts a working directory as use. That is
  right for what it guards: removing a worktree, checkout or directory. It runs for deletions, not for branch
  switches or commits, and it is not changed.
- **The operational core and the canonical instruction blocks** carry no rule about shells (`operational/core.md`
  already says: do not escalate work the facts show is routine). Neither is changed.
- **The owner's global instruction files** for Claude Code, Codex and OpenCode were searched for passive processes,
  shells, terminals and idle checks: none has such a rule. They require gating an operation on the check's own
  result, which is right, and is why E1 and E2 reach the owner.
- **Native permission prompts** (Claude Code's permission modes, Codex's approval and sandbox policy) are the agent
  runtime's own. Nothing here changes or bypasses them, and a coordination verdict never answers one.
- **Installed copies.** One installed copy serves Claude Code and Codex: the folder Codex reads, which Claude Code's
  skills folder links to. It was identical to `3304130` when audited, so no stale copy adds a second origin. Nothing
  else carries the coordination rules.

**Observed,** at the start of this assignment, with the installed tool and read-only: this repository's own checkout
was busy, with one matching process, a passive `zsh` (process state `Ss+`, the agent app's terminal panel), and
nothing else. The branch for this work was created only after the owner accepted that process identity, as the
installed revision requires.

**Observed again, during this assignment.** The owner asked for this to be recorded as further regression evidence.
The session making this change reproduced the problem it was fixing:

- **The owner was asked.** Before creating the branch, the agent stopped to ask the owner to accept the idle terminal
  (process 3588). It was the session's only owner question, and E1 alone caused it.
- **No commit could pass the installed check.** Each of the three commits went through a script outside the
  repository. The script ran `check --disruptive --accept-passive 3588:c772bca131571c56` and accepted the busy verdict
  only when the sole remaining cause was uncommitted paths the session had declared as its own (E2). Any other evidence
  refused. This follows the Phase 3a precedent.
- **The owner had to intervene again.** Mid-session, the owner restated that the assignment authorizes routine
  operations and that idle terminals are no ground for approval.
- **The same check gave two answers.** At 2026-12-04 03:46 UTC, a read-only `check --disruptive` of this checkout ran
  under the session's own claim:
  - The installed revision answered busy, for two reasons: passive process 3588, and the session's 9 uncommitted
    paths.
  - The revised tool answered "idle terminal (no conflict)" for the same identity, `3588:c772bca131571c56`. It was busy
    only for the 9 uncommitted paths, which `--own` attributes.
- **A resumed agent session blocked the next commit.** At 2026-12-04 03:51 UTC, the agent app resumed an older
  session of this repository in the checkout. That session was idle between turns: no turn running, no claim, and
  nothing open in the checkout beyond its working directory.
  - **What both revisions reported.** Its process has three MCP servers as children, so it read as **active** in the
    installed revision and in the revision at `7128d81`. The servers read as passive.
  - **What the agent did.** The gate refused the commit of these records. No documented mechanism accepts an active
    process, so the agent deferred, recorded the event and left that session alone.
  - **What the owner directed.** An open or resumed agent session is not a conflict, nor is an idle session without
    a claim, nor an active session doing read-only work. Conflicts are incompatible claims or actual conflicting
    operations on shared resources. The owner made this a requirement of this revision.
  - **The exception for this session's commits.** Until the revision is installed, this session's commits pass the
    installed check with these allowances:
    - the session's MCP servers are accepted with `--accept-passive`;
    - the session's two processes, pinned by identity, are accepted only while their whole process tree is shown
      quiet at commit time: the same processes a second apart, all sleeping, CPU time unchanged, nothing open in the
      checkout but working directories, and no claim but this session's.

    Anything else still refuses.

## Regression register

Registered before the implementation changed. Each requirement names the self-test cases of
`skills/development-coordination/scripts/coordination.py --self-test` that cover it. **Existing** cases ran before this
change and must keep passing; **new** ones are added with it. The idle terminals are real interactive shells in
pseudo-terminals (`pty`), started outside the test's own process tree, in temporary repositories.

| # | Requirement | Expected | Cases |
|---|---|---|---|
| 0 | Negative control: the reported failure, against the unchanged tool | Busy, passive | New: "negative control: an idle terminal in the checkout blocks a reversible operation" (passes at the registration commit; replaced by case 1 with the change) |
| 1 | An idle interactive shell in the canonical checkout | No conflict: ordinary and disruptive checks answer idle | New |
| 2 | Several idle terminals in one checkout | No conflict | New |
| 3 | An active shell with a child process | Conflict | Existing: "a process with children is active"; new: a real terminal running a command |
| 4 | An active build using shared build resources | Conflict | Existing: a process holding a file open; new: a writer in a build directory under a `resource` scope, beside an idle terminal |
| 5 | A conflicting claim with no active process | Conflict | Existing: "another agent's live claim", "an acceptance never hides another agent's claim"; new: an idle terminal never hides a claim |
| 6 | Two agents requesting incompatible operations at once | One grant, the rest conflicts | Existing: "8 simultaneous overlapping requests" |
| 7 | Two agents performing compatible operations | Both granted | Existing: "6 simultaneous non-overlapping requests", "shared beside shared" |
| 8 | A process turning from idle to active | The next check sees it | New: a command typed into an idle terminal |
| 9 | PID reuse, or a stale process identity | Never classified idle on evidence it cannot tie to one process | Existing: reused-PID claims; new: changed terminal state between snapshots, an unreadable start time |
| 10 | Incomplete or inaccessible process information | Unknown, never idle | Existing: partial and failed visibility; new: with an idle terminal present |
| 11 | Detached background workers | Conflict | Existing process `sleep 300` started outside any terminal, now with its reason; new: synthetic tables |
| 12 | Routine operations already authorized | Proceed with no owner question | New: a disruptive check under the session's own claim with idle terminals present; a commit of the session's own declared paths |
| 13 | Destructive operations | Still blocked, and still the owner's | Existing: "an acceptance never unblocks a destructive operation"; new: an idle terminal blocks a destructive check; declared paths never cover one |
| 14 | **The owner's scenario:** an open or resumed agent session in the checkout, with no claim: a process tree outside any terminal whose children persist and stay quiet (an agent runtime and its MCP servers), beside idle terminals | No conflict for ordinary checks, disruptive checks and a commit of the session's declared paths; busy for a destructive check | New: two such trees and two idle terminals. Negative control at registration: reported active and busy |
| 15 | An active session doing read-only work: a file in the scope open for reading | No conflict | Existing "another agent's dev server holding a file" (busy until this revision, see the note below) |
| 16 | A process writing in the scope (a file open for writing), even inside an otherwise quiet session | Conflict, for every kind of check | New: a session tree whose child holds a write handle |
| 17 | Work with no write seen: a process running, or starting and ending processes, during the check | Re-sampled briefly. Still working: busy for a plain disruptive check (retry; not a question for the owner), no conflict for an ordinary check or a commit of declared paths, busy for a destructive check | New: a session tree whose child keeps starting processes |
| 18 | Write evidence that cannot be read (an access mode lsof does not report) | Never quiet | New: synthetic open-file records |
| 19 | Another agent's overlapping claim, its holder an idle session | Conflict: claims coordinate shared resources | New: a fixture claim beside quiet session trees |

**Revised by the owner, 2026-12-04.** Requirements 14 to 19 come from the owner's directive. An open or resumed
agent session is not a conflict, nor is an idle session without a claim, nor an active session doing read-only work.
Incompatible claims and actual conflicting operations on shared resources are conflicts. Three earlier rows are read in
that light, and their wording above stays as registered:

- **Rows 3 and 8.** The child must be conflicting, that is, writing or working, not merely present. A terminal
  running a quiet command that holds nothing open for writing is present.
- **Row 11.** A detached worker conflicts when it writes or works in the scope. A harmless detached process (a
  `sleep`) is no conflict, except for a destructive operation.
- **Requirement 15.** Its existing case changes expectation: it was busy, and it becomes no conflict.

## The revised classification

The rule for agents is in the skill ([what a matching process is](../../skills/development-coordination/references/activity-check.md#what-a-matching-process-is));
in short:

| Assignment's class | What the check reports | Ordinary and disruptive checks | Destructive checks |
|---|---|---|---|
| Non-conflicting | **Idle terminal:** only its working directory in the scope; its terminal's session leader, in the foreground (`ps` flags `s` and `+`); no child processes; the same in snapshots before and after the open-file scan; a readable start time | No conflict | Busy |
| Non-conflicting | A process outside the scope, or this session's own (its holder's descendants) | Not matched, as before | Not matched |
| Conflicting | Another session's overlapping claim; a git operation in progress; an **active** process (a file open in the scope, or children); uncommitted work not declared as this session's | Busy | Busy |
| Indeterminate | **Passive** (working directory only, no children, no idle terminal: a detached worker, a command typed into a terminal, a changed state), with its reason | Busy; the owner may accept that identity for a reversible operation | Busy |
| Indeterminate | Partial or failed visibility, an unverifiable holder, unavailable coordination | Unknown | Unknown |

The evidence is the process tree and terminal state that `ps` reports, never a name: no executable is exempt, no PID is
remembered, and nothing is killed. Two choices are deliberate:

- **Read-only holders stay active.** A dev server or editor that only reads files is disturbed by a branch switch,
  which changes what it reads. "Harmless read-only activity" is what lies outside the scope; a narrower scope
  (`paths=`, `resource=`) leaves it unmatched.
- **Indeterminate stays busy, not unknown.** Something was found; the further automated inspection is the next check.
  The skill says to defer and re-check before asking, and to ask only when the operation cannot wait.

## Commits of a session's own work

E2 is fixed separately, in its own commit, so the owner can take or drop it alone. `check --disruptive --own PATH...`
declares what this session changed. Uncommitted work entirely within those paths no longer blocks; anything else,
either side of a rename included, still does; the session's own live exclusive claim is still required; `--own` is
refused with an ordinary or destructive check and for paths outside the checkout. The declaration is the agent's own
statement, which the tool cannot verify; the evidence line records it, and the skill says to stage exactly the
declared paths. The Phase 3a proposal also asked for a claim taken on a clean checkout. That is **not** implemented:
claims do not record it, and it would need a claim field. It remains open for the owner.

## Authorization and coordination

| | Answers | Does not answer |
|---|---|---|
| **Coordination** (this skill) | Whether an operation collides with another session, a running process or someone's uncommitted work | Whether the operation is permitted: an idle verdict never authorizes a destructive, external or out-of-scope step |
| **Authorization** (the owner; the operational core's risk levels) | Whether the operation may be done at all | Whether it is safe now: owner approval never makes a conflict or an unknown process safe |

Routine operations inside an assignment (R0, and R1 with an idle check) proceed without a question. Destructive
operations, merges, publication, deployment, money, credentials and scope changes keep their approvals: an idle
terminal does not change that, and an idle check does not grant it. Native permission prompts of the agent runtime
are a third mechanism, which neither replaces.

## Several agents, no owner at hand

What an orchestrator of several agents needs from this skill, and what it now gets:

- **Routine decisions are automatic.** An idle terminal and a commit of declared own paths pass without a person.
- **Agents cooperate through claims.** A conflicting claim prints its intent, agent and expiry; the skill says to wait
  or choose other work, and never to ask a person to arbitrate between agents.
- **Conflicts carry their reasons.** Each busy line says what was found and why it counts (an active process and what
  it holds, a passive process and why it is no idle terminal, a claim, undeclared paths).
- **Escalation is exceptional and actionable:** for what the risk model reserves to the owner, or for a conflict that
  persists when the operation cannot wait, once, with the evidence.
- **Unchanged:** claims, transfers, handoffs, evidence and accountability. The integration with an orchestration
  service is not part of this assignment.

**Cross-agent consistency.** Claude Code and Codex read one installed copy (Claude Code's skills folder links to the
folder Codex reads). `agents/openai.yaml` carries display metadata and a default prompt, no rule. The canonical
instruction blocks name when to consult the skill, not how to judge a shell. So no second copy reintroduces the old
behaviour, except (1) agent sessions that loaded the old `SKILL.md` before installation, and (2) a copy installed
later from an older revision. Both are covered below.

## Remaining limitations and races

- **A snapshot.** A person may type into an idle terminal a second after the check; an idle process may start work.
  Chaining the check with the operation narrows the window and nothing closes it. Between agents, claims are the
  mechanism; for a person's own git commands, git's own refusals (the index lock, overwrite protection) remain.
- **What counts as an idle terminal.** Any foreground session leader of a terminal with no children and nothing open
  in the scope, which includes a program started as a terminal's own command and waiting for input (a REPL, for
  example). It holds nothing in the scope when checked; it carries the same risk as a shell at its prompt.
- **False busy, on the safe side.** A shell that keeps a helper process beneath it (some prompt themes), or an idle
  shell nested in another shell, is reported active or passive. A terminal multiplexer's panes are session leaders on
  their own terminals and should classify like any terminal; that is reasoned, not tested.
- **PID reuse inside one check.** Both snapshots must agree on terminal and flags, and a start time must be readable;
  a different process taking the same PID between them with the same terminal state is not ruled out.
- **Platforms.** The state flags are the same on macOS and Linux (procps). The real-terminal cases run wherever the
  self-test runs; on a Linux runner with partial visibility the verdicts are unknown and only the evidence is checked.
  Windows remains unsupported.
- **Not qualified to run unattended.** Self-tests show the tool's behaviour, not an agent's. No scenario has been run
  with an agent.

## Regression evidence

The tool last changed at `7128d81`. On macOS, locally:

| What | Result |
|---|---|
| Negative control (case 0), at `d47c40c`, against the unchanged classification | PASS: the idle terminal was reported passive and busy |
| `coordination.py --self-test`, at `ef43f81` and `7128d81`, normally and under `-O` | PASS (about 50 s each) |
| Every case of the register | Covered by the self-test at `7128d81`, labelled `12/N` where new |
| Mutations of the classification (always idle, never idle, no second snapshot), rerun on the scripts of `7128d81` | Each caught (16, 8 and 3 failures) |
| Mutations of `--own` (undeclared paths ignored, allowed with destructive, rename source ignored), rerun on the scripts of `7128d81` | Each caught (2, 1 and 1 failures); the last two survived until a case was added for each |
| This repository's own checkout, read-only, with the agent app's idle terminal in it | Installed revision: busy, one passive `zsh`. Revised tool: idle, "idle terminal (no conflict)", no acceptance |
| The same checkout during this assignment, `check --disruptive` under the session's claim, 2026-12-04 03:46 UTC | Installed: busy (passive 3588, and 9 uncommitted paths). Revised: 3588 an idle terminal, no conflict; busy only for the 9 paths, which `--own` covers. One owner question and one owner intervention in this session came from E1 and E2 ([observed again](#where-the-escalation-comes-from)) |

The repository validator and CI on Linux are recorded in the pull request, with the revision they ran on.

## Installation and verification

Only after the owner approves and merges, and when no agent is in the middle of a disruptive step that relies on the
installed revision (`coordination.py status` lists live claims in each adopting checkout):

1. Keep the installed revision: copy the installed `development-coordination` folder to a private backup location,
   outside any checkout.
2. Install the merged revision the way the skills were installed (`npx skills add`, or a copy of
   `skills/development-coordination` at the merged commit). Only this skill changed: its generated copies
   (`path_in_use.py`, `process_identity.py`, `operational-core.md`) are byte-identical to the previous revision.
3. Verify: the installed folder is identical to `skills/development-coordination` at the merged commit
   (`diff -r`); `python3 <installed>/scripts/coordination.py --self-test` passes; in an adopting checkout with an idle
   terminal, `check` lists it as "idle terminal (no conflict)".
4. Start new agent sessions, so that they read the new `SKILL.md`.

## Rollback

Reinstall the backup (or `skills/development-coordination` at `3304130`), and verify it the same way. Nothing else
needs undoing: the claim format, its fields and the registry are unchanged, so claims made under either revision stay
valid under the other. After a rollback, idle terminals block again and `--own` is gone; agents return to asking the
owner to accept a process.

## Sessions already running

- A session keeps the `SKILL.md` it loaded. Under the new tool, its checks still gate on the exit status, which is now
  0 for an idle terminal, so it proceeds; it may still offer to ask about a terminal until it is restarted.
- `--accept-passive` still works for passive processes; given for an idle terminal it is harmless.
- `--own` is unknown to the old tool, which refuses it as a usage error (exit 2, fail closed): never mix revisions in
  one project ([one revision at a time](../../guide/runtime-integration.md#what-has-been-qualified)).
- Claims held across the installation stay valid; nothing needs releasing.
