# 12. Coordination: idle terminals and owner interruptions

Part of [RFC 0001: Operational Skills](README.md). Status: **in review** (revision 33). Nothing is installed: the
skills in use stay at the revision they were installed from until the owner approves this one.

## Contents
- [The assignment](#the-assignment)
- [Where the escalation comes from](#where-the-escalation-comes-from)
- [Regression register](#regression-register)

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
