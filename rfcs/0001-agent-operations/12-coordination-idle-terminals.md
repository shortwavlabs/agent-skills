# 12. Coordination: idle terminals and owner interruptions

Part of [RFC 0001: Operational Skills](README.md). Status: **accepted** by the owner on 2026-12-04 (revision 33),
with the corrections of the [final review](#final-review-2026-12-04). The owner authorized its merge and installation
once those corrections pass validation.

## Contents
- [The assignment](#the-assignment)
- [Where the escalation comes from](#where-the-escalation-comes-from)
- [Regression register](#regression-register)
- [The revised classification](#the-revised-classification)
- [Commits of a session's own work](#commits-of-a-sessions-own-work)
- [Final review (2026-12-04)](#final-review-2026-12-04)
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

**Revised by the owner (2026-12-04),** after the problem recurred in this assignment with a resumed agent session.
The owner distinguished a session's existence from conflicting activity:

- **No conflict:** an open terminal; an open or resumed Claude Code or Codex session; an idle session without a
  claim; an active session doing read-only work.
- **Conflict:** incompatible active claims, or actual conflicting operations on shared resources.

Further rules:

- Uncertain activity is investigated automatically, and escalated only when a material conflict cannot be safely
  resolved. Claims coordinate access to shared resources; they do not authorize the existence of agent processes.
- Without a claim, the check determines whether there is actual conflicting activity, without investigating harmless
  background processes indefinitely or asking the owner to approve each one.
- Protection against concurrent writes, branch changes, shared build-directory interference, destructive operations
  and genuine races stays. Read-only inspection stays available while coordination is being resolved.
- The owner must be able to leave several Claude Code and Codex sessions open without obstructing unrelated
  authorized work. This is a core requirement for the orchestrated deployment, not a convenience.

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
  - The revised tool, at `7128d81`, answered "idle terminal (no conflict)" for the same identity,
    `3588:c772bca131571c56`. It was busy only for the 9 uncommitted paths, which `--own` attributes.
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

    Anything else still refuses. The commits from `b5e5c9f` on passed through it. It refused once, because
    the resumed session used 10 ms of CPU within the one-second window (a timer). The app still reported that session
    idle, and the next run passed. CPU time is noisy; the tool itself does not use it.
  - **What the revision says.** At 04:22 UTC, the tool at `31dbbc7` checked the same checkout read-only. The verdict
    was **idle**. The resumed session's five processes and the terminal were listed as "present (no conflict)", each
    with "nothing open for writing in the scope", and no acceptance was needed.

## Regression register

Registered before the implementation changed. Each requirement names the self-test cases of
`skills/development-coordination/scripts/coordination.py --self-test` that cover it. **Existing** cases ran before this
change; **new** ones are added with it. Existing cases kept passing until the owner's directive of 2026-12-04, which
changed or removed some of them: they are listed below the table. The idle terminals are real interactive shells in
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
| 20 | **Final review:** only a commit of declared paths is relaxed for working processes. A branch switch, reset, rebase, merge or rebuild carrying declared paths is not | `check --commit --own`: no conflict. `check --disruptive --own`: busy, as a retry. `--commit` with nothing declared, or combined with another kind: a usage error | New: the spinner of 17 with a staged declared path, both kinds |
| 21 | **Final review:** changes present when the claim is taken | Recorded by `acquire`, kept by renewal and transfer. Declaring one is refused unless `--own-preexisting` acknowledges it. A commit preserves the undeclared ones instead of blocking; a branch switch does not. An undeclared change that appeared during the claim still blocks. A claim with no record takes no declared paths | New: a repository with two changes before the claim; the transfer case keeps the record |
| 22 | **Final review:** what a commit would include | Nothing staged, or a staged path outside the declared paths: busy | New: in the 12/12 and 12/21 repositories |

**Revised by the owner, 2026-12-04.** Requirements 14 to 19 come from the owner's directive. An open or resumed
agent session is not a conflict, nor is an idle session without a claim, nor an active session doing read-only work.
Incompatible claims and actual conflicting operations on shared resources are conflicts. Three earlier rows are read in
that light, and their wording above stays as registered:

- **Rows 3 and 8.** The child must be conflicting, that is, writing or working, not merely present. A terminal
  running a quiet command that holds nothing open for writing is present.
- **Row 11.** A detached worker conflicts when it writes or works in the scope. A harmless detached process (a
  `sleep`) is no conflict, except for a destructive operation.
- **Requirement 15.** Its existing case changes expectation: it was busy, and it becomes no conflict.
- **Rows 12, 14 and 17, after the final review.** "A commit of declared paths" means `check --commit --own`, with the
  paths staged. The cases that check it moved from `--disruptive --own` to `--commit`.
- **Row 17's real fixture changed** after Linux CI failed at `216aeb7`. A loop starting a 50 ms `sleep` read as present
  under `-O`, because the open-file scan fell between two starts, so both snapshots showed the same quiet tree. That is
  the snapshot limit below. The fixture is now a busy loop, which is running in every snapshot. Starting and ending
  processes stay covered on synthetic tables.

Every existing assertion the directive changed or removed (at `31dbbc7` and `5e2b058`). Rows 3, 4, 5, 11 and 13 cite
some of the old labels; the cases that now cover those rows are named here.

| Before (main, `3304130`) | Now | Rows |
|---|---|---|
| "a process with children is active": busy | Removed: a quiet child is present. Covered by "12/3, 12/8: a terminal running a command that writes in the scope conflicts" | 3, 8 |
| "another agent's dev server holding a file, working directory elsewhere": busy, active | Idle: "12/15: another agent's dev server reading a file, working directory elsewhere". The write case is "12/4: a build writing into the build directory conflicts with a rebuild" | 4, 15 |
| The detached `sleep 300`: busy, active | Idle: "12/11: a harmless detached process does not block a reversible operation". The conflict is "12/11, 12/16: a detached worker writing in the scope" | 11 |
| "twelve matching processes": busy, "12 active" | Idle, "12 present"; "the omitted count is reported" is now idle too | |
| "a passive process is reported separately": busy, passive | Removed: there is no passive class. A present process is reported with its terminal, children and identity | |
| "an owner-accepted passive process, reversible operation": idle, accepted | "--accept-passive is still accepted, and has no effect": idle, with a note | |
| "an acceptance pinned to another identity is not applied": busy | Removed: an acceptance has no effect, so there is nothing to pin | |
| "an acceptance never unblocks a destructive operation": busy | Same expectation: "12/13: a present process blocks a destructive operation, acceptance or not" | 13 |
| "an acceptance never hides" a git operation in progress, uncommitted work, another agent's claim, partial visibility (twice), and "never stands in for this session's claim": busy | Same expectations, renamed "a present process never hides …" and "a present process never stands in for this session's claim" | 5, 10 |

## The revised classification

The rule for agents is in the skill ([what a matching process is](../../skills/development-coordination/references/activity-check.md#what-a-matching-process-is)).
A matching process is one with its working directory or an open file in the scope, other than this session's own.
Each one is judged by what it does there:

| Class | Evidence | Ordinary check | Commit of declared paths (`--commit`) | Other disruptive check (a switch, reset, rebase, merge or rebuild, with or without `--own`) | Destructive check |
|---|---|---|---|---|---|
| **Present** | Its working directory or files open for reading in the scope, and a quiet process tree: the same processes on both sides of the open-file scan, none running. This covers idle terminals, open or resumed agent sessions with their MCP servers, read-only work and harmless background processes | No conflict | No conflict | No conflict | Busy |
| **Ended** | Matched by the scan, gone before it was classified, with nothing open | No conflict | No conflict | No conflict | Busy |
| **Working** | Its tree was running (`ps` state R, D or U), or started or ended processes, and still was after up to three re-samples half a second apart. Nothing was seen writing | No conflict, reported | No conflict, reported | **Busy**, as a retry: not a question for the owner | Busy |
| **Writing** | A file in the scope open for writing (`w` or `u`), or with an access mode lsof does not give, or a write seen during re-sampling | Busy | Busy | Busy | Busy |
| **Unidentified** | Alive, but its start time cannot be read, so the evidence cannot be tied to one process | Busy | Busy | Busy | Busy |

Unchanged:

- **Claims.** Another session's overlapping claim conflicts, whatever its holder is doing (19).
- **Git operations in progress and uncommitted work.** They block a disruptive check as before; `--own` attributes
  only declared paths, never ones recorded when the claim was taken ([final review](#final-review-2026-12-04)).
- **Visibility.** Partial or failed visibility, an unverifiable holder or unavailable coordination still yields
  unknown.

The evidence is what `ps` and lsof report, never a name:

- No executable is exempt, and no PID is remembered.
- Nothing is killed.
- Access modes come from a second lsof call limited to the matching processes; `path_in_use.py` is unchanged.
- Quiet trees cost nothing beyond the check itself; only a tree seen working is re-sampled.

Decisions the owner can overturn:

- **Work without a visible write is tiered by what the operation touches.** A commit of declared paths changes the
  index and a branch reference, not files a running process uses, so it proceeds. A branch switch, reset, rebase,
  merge or rebuild changes the working tree under a running build or test, so it answers busy, declared paths or not. That is a retry, not a
  question for the owner. A destructive check is busy while anything is in the scope.
- **Read-only work is no conflict.** This reverses an earlier choice in this document: a dev server or editor that only
  reads files was treated as active. A branch switch under it is now allowed; it sees the new files.
- **Mapped files and program text count as reads.**
- **`--accept-passive` is kept and has no effect.** Running sessions and their scripts that pass it neither fail nor
  change behaviour; the evidence says it is no longer needed.

**Superseded first design.** At `ef43f81`, an idle terminal was recognized by its signature: session leader, in the
foreground, no children, stable across the scan. Every other cwd-only process stayed passive and busy, and a process
with children stayed active. The recurrence with a resumed agent session, whose MCP servers are children, showed that
any presence-based rule blocks open sessions. `31dbbc7` replaced it with the classes above.

## Commits of a session's own work

E2 was fixed in `7128d81` with `--own`, and narrowed by the [final review](#final-review-2026-12-04). The rules:
- **`--own PATH`** declares what this session changed. Uncommitted work entirely within the declared paths no longer
  blocks. Anything else, either side of a rename included, still does.
- **The claim.** The session's own live exclusive claim is still required.
- **Refusals.** `--own` is refused with an ordinary or destructive check, and for paths outside the checkout.
- **The declaration** is the agent's own statement. Two checks bound it. The claim's record refuses changes that predate
  the claim, and the commit check refuses anything staged outside the declared paths.

The Phase 3a proposal asked for a claim taken on a clean checkout. The record replaces that condition: earlier work
is preserved and kept apart, so a clean checkout is not required.

## Final review (2026-12-04)

The owner accepted the classification and the escalation policy, kept `--own`, and asked for three corrections:

| Correction | Implementation |
|---|---|
| **Operation-specific checks.** The relaxed working-process check applies to commits of declared paths only, not to branch switches, resets, rebases, merges or shared rebuilds | A third kind of check, `--commit`, besides `--disruptive` and `--destructive`. It needs `--own`. Only `--commit` lets working processes go on, and `--disruptive --own` waits for them (requirement 20) |
| **Ownership of changes.** `--own` must not silently authorize committing changes that predate the assignment or belong to another session. No blanket clean-checkout requirement, no new subsystem | `acquire` records the uncommitted paths present (`preexisting`, an optional claim field that renewal, transfer and recovery keep). A declared path in the record is refused unless `--own-preexisting` acknowledges it, which the evidence names. A commit preserves undeclared recorded paths instead of blocking; changes that appeared since still block. A claim without the record, from an earlier revision, takes no declared paths (requirement 21) |
| **Verify what is committed.** Check the staged content and commit scope before committing | `--commit` reads `git diff --cached`. Nothing staged, or a staged path outside the declared paths, is busy. The procedure is stage, check, then a plain `git commit` of the index, chained (requirement 22) |

The owner also confirmed the escalation policy:
- **No owner questions about presence.** Idle terminals and open or resumed agent sessions never prompt routine owner
  approval requests.
- **Routine work proceeds when coordination permits.** Authorized terminal operations, builds, tests, commits and
  draft PR pushes go ahead.
- **Persistent conflicts are reported, not asked.** A persistent nonurgent conflict is deferred and reported, and the
  agent continues independent work.
- **Safeguards stay.** Destructive, materially risky and out-of-scope operations keep theirs, and native permission
  mechanisms are unchanged.

The current operational instructions were searched for contradicting legacy requirements: this skill, its
references, the operational core and its copies, the instruction blocks, the other skills and the eval scenarios.
- **Owner approval:** the hits concern destructive operations, releases, budgets, criteria and authority. None
  concerns an idle process.
- **Accepting a process:** the only remaining mention is the `--accept-passive` compatibility note.
- **Historical records:** revision 5's decision and the Phase 3a record stay as written, annotated where revision 33
  revises them.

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

- **Routine decisions are automatic.** Idle terminals, open or resumed agent sessions, read-only work and a commit of
  declared own paths pass without a person; work without a write only delays a branch switch or reset until it ends.
- **Agents cooperate through claims.** A conflicting claim prints its intent, agent and expiry; the skill says to wait
  or choose other work, and never to ask a person to arbitrate between agents.
- **Conflicts carry their reasons.** Each busy line says what was found: the file a process writes, what was running,
  a process that cannot be identified, a claim with its intent and expiry, undeclared paths.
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

- **A snapshot.** A quiet process may start work a second after the check. A build caught between two outputs, with
  nothing running and nothing started during the scan and the re-samples, reads as present. On Linux CI a loop starting
  a 50 ms `sleep` read as present once (requirement 17). Chaining the check with the
  operation narrows the window and nothing closes it. Between agents, claims are the mechanism; for a person's own git
  commands, git's own refusals (the index lock, overwrite protection) remain.
- **Work without a write.** A process that works but writes nothing visible may still write later; it blocks only a
  plain disruptive check. A long read-only scan does the same until it ends.
- **A tree that never goes quiet.** An IDE, file watcher or dev server whose tree keeps running or starting processes
  blocks a plain disruptive check for as long as it does. Nothing else waits on it. The agent checks again over a few
  minutes, and if the tree is still working, the branch switch or reset waits. The agent carries on with work that
  does not need it and reports the deferred step with the process named. It never stops the process, and it does not
  ask the owner to accept it.
- **Mapped files.** A file in the checkout mapped writable and shared is counted as a read.
- **Uncommitted work that appears during the claim** and is not declared still blocks a commit. It may be another
  session's concurrent work, so this is the concurrent-write protection. Changes recorded when the claim was taken are
  preserved instead. Attributing uncommitted paths to the live claim that covers them, so that agents with separate
  path claims can commit independently, is a candidate follow-up.
- **The record is a list of paths, not contents.**
  - A recorded path stays refused for this claim, even if someone commits it and this session then changes it.
    Declare it with `--own-preexisting` if the assignment covers it, or leave it.
  - Releasing and re-acquiring mid-task records the session's own edits as earlier work. Renew instead.
  - A claim taken before this revision holds no record, so it takes no declared paths. Commit under a new claim.
- **The declaration is the agent's statement.** The record and the staged-content check bound it. They cannot prove
  that a change made during the claim is this session's rather than a concurrent non-participant's.
- **PID reuse inside one check.** The command must match in both snapshots, and the start time is read once after the
  scan; a different process taking the same PID with the same command between them is not ruled out.
- **Platforms.** Process states and lsof access modes mean the same on macOS and Linux (procps). CPU time is not
  used: Linux `ps` reports it to the second. On a Linux runner with partial visibility the verdicts are unknown and
  only the evidence is checked. Windows remains unsupported.
- **Cost.** A check is unchanged when everything is quiet. A tree seen working adds up to 1.5 s and one lsof call per
  re-sample. The self-test grew from about 50 to about 115 seconds on a loaded machine, inside its 300-second
  watchdog.
- **Not qualified to run unattended.** Self-tests show the tool's behaviour, not an agent's. No scenario has been run
  with an agent.

## Regression evidence

The classification last changed at `5e2b058`, the commit kinds and the record in the final-review commit that adds
requirements 20 to 22. On macOS, locally:

| What | Result |
|---|---|
| Negative control (case 0), at `d47c40c`, against the unchanged classification | PASS: the idle terminal was reported passive and busy |
| Negative control for the owner's scenario (14), at `b66df19`, against the classification of `7128d81` | PASS: two quiet session trees outside any terminal were reported active and busy |
| `coordination.py --self-test` at `5e2b058`, normally and under `-O` | PASS, about 115 s each on a loaded machine |
| Every case of the register (0 to 19) | Covered by the self-test at `5e2b058`, labelled `12/N` where new |
| Requirements 20 to 22 and the whole self-test, at the final-review commit, normally and under `-O` | PASS |
| Mutations at the final-review commit: `--own` relaxes working (the behaviour of `ac5c0f3`), declared pre-existing paths allowed (the behaviour of `ac5c0f3`), no preservation for a commit, staged content ignored, `acquire` records nothing, a claim with no record takes declared paths | Each caught (2, 3, 3, 4, 9 and 1 failures). The first two are the negative controls: the earlier behaviour fails the new cases |
| The previous revision (`3304130`) reading a registry that holds a claim with the new field | `status`: ok, the claim live; the field is ignored |
| Mutations of the classification, on the scripts of `b8e7798`: presence conflicts, writes ignored, unreadable mode quiet, work ignored, working always blocks, no re-sampling, destructive allows presence | Each caught (18, 9, 2, 9, 2, 1 and 4 failures) |
| Mutations that survived at `b8e7798`: re-sampling ignores writes, ended counts as unidentified | Caught at `5e2b058` (1 and 3 failures) once a case was added for each. The classification code is unchanged since `b8e7798`, and the self-test only gained cases |
| Mutations of `--own`, rerun on the scripts of `7128d81`: undeclared paths ignored, allowed with destructive, rename source ignored | Each caught (2, 1 and 1 failures); the last two survived until a case was added for each |
| Mutations of the first design, rerun on the scripts of `7128d81`: always idle, never idle, no second snapshot | Each caught (16, 8 and 3 failures). That design is superseded |
| This repository's own checkout, read-only, with the agent app's idle terminal, at the start | Installed revision: busy, one passive `zsh`. Tool at `ef43f81`: idle |
| The same checkout, `check --disruptive` under the session's claim, 2026-12-04 03:46 UTC | Installed: busy (passive 3588, and 9 uncommitted paths). Tool at `7128d81`: busy only for the 9 paths, which `--own` covers |
| The same checkout with the resumed agent session loaded, 2026-12-04 04:22 UTC | Installed and `7128d81`: busy, the session active. Tool at `31dbbc7`: **idle**; the session's five processes and the terminal present, no conflict |
| An event-only file handle (`O_EVTONLY`, as file watchers use on macOS) held by a detached process in a temporary repository, after `216aeb7` | lsof gave the access mode `r`; the tool at `216aeb7` read it present, verdict **idle** |
| Owner interruptions in this session | One question (to accept the terminal), and two owner messages restating the authorization and setting the directive. All came from E1 and E2 ([observed](#where-the-escalation-comes-from)) |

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
   terminal or an open agent session, `check` lists it as "present (no conflict)".
4. Start new agent sessions, so that they read the new `SKILL.md`, and take new claims: a claim taken before the
   installation holds no record of earlier changes, so `--own` is refused under it.

## Rollback

Reinstall the backup (or `skills/development-coordination` at `3304130`), and verify it the same way. Nothing else
needs undoing. The claim gained one optional field, `preexisting`. The previous revision validates only the fields it
knows and ignores this one ([evidence](#regression-evidence)), so claims made under either revision stay valid under
the other. After a rollback, idle terminals and open agent sessions block again, `--own` and `--commit` are gone, and
agents return to asking the owner to accept a process.

## Sessions already running

- A session keeps the `SKILL.md` it loaded. Under the new tool, its checks still gate on the exit status, which is now
  0 for an idle terminal or an open session, so it proceeds; it may still offer to ask about a terminal until it is
  restarted.
- `--accept-passive` is accepted and has no effect; the evidence says it is no longer needed.
- `--own`, `--commit` and `--own-preexisting` are unknown to the old tool, which refuses them as a usage error
  (exit 2, fail closed): never mix revisions in one project
  ([one revision at a time](../../guide/runtime-integration.md#what-has-been-qualified)).
- A claim taken before the installation holds no record of earlier changes: the new tool refuses `--own` under it.
  Finish or hand off, release, and take a new claim in a new session.
- Claims held across the installation stay valid for everything but `--own`; nothing needs releasing before the
  task ends.
