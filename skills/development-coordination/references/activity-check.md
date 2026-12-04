# Activity check

`python3 scripts/coordination.py check [--scope S] [--session T] [--disruptive [--own PATH]... | --destructive]
[--accept-passive ID]... [--all]` is read-only: it creates no registry, runs git without optional locks and writes no bytecode. It answers
**idle**, **busy** or **unknown**, and says whether coordination is available, what visibility it had and what it
found.

## Contents
- [What it inspects](#what-it-inspects)
- [Verdicts and output](#verdicts-and-output)
- [Disruptive and destructive checks](#disruptive-and-destructive-checks)
- [This session's own processes](#this-sessions-own-processes)
- [What a matching process is](#what-a-matching-process-is)
- [Owner acceptance of a passive process](#owner-acceptance-of-a-passive-process)
- [Interpreting benign system activity](#interpreting-benign-system-activity)
- [What it cannot detect](#what-it-cannot-detect)

## What it inspects

| Evidence | How | Effect |
|---|---|---|
| Coordination availability | `fcntl`, the filesystem type, the PID namespace, the registry's safety and git-ignore status | Unavailable: unknown, reported on its own line, never as idle |
| Other agents' claims overlapping the scope | The registry, read without the lock (claims are published atomically) | Live, expired-held, dead-unexpired or transfer-pending: busy. Unknown holder: unknown. Uninspectable registry: unknown |
| A claim carrying your session token but another process identity | The registry | Busy: it is not this session's claim (accept a transfer or recover it first) |
| Processes using the scope | `scripts/path_in_use.py`, a generated copy of `workspace-housekeeping`'s in-use check: every readable process's working directory **and** open files, including executables and mapped libraries, for every target of the scope | Active or passive: busy, unless an owner-accepted passive identity applies. An idle terminal: no conflict, except for a destructive check. Partial or failed visibility on any target: unknown |
| Git operations in progress | `index.lock`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `BISECT_LOG`, `rebase-merge/`, `rebase-apply/` in the git directory | Busy |
| Uncommitted and untracked work | `git status --porcelain` | Reported. Disruptive: busy, because the operation would put it at risk and its owner is unknown, unless every path lies within the paths this session declares as its own (`--own`). Destructive: busy |

Development servers and builds are detected through their working directories and open files: a server whose working
directory is elsewhere but which holds a file in the checkout open is still found.

## Verdicts and output

- **idle** means idle *within the verified scope*: no claim, process or git operation was found, coordination is
  available, and process visibility was complete or owner-complete (every process of the checkout's owner was
  inspected). Processes of other users are not inspected without root.
- **busy** means something was found. Defer, hand off, or choose a non-conflicting alternative.
- **unknown** means the check could not establish the answer: coordination unavailable, partial visibility, a failed
  `lsof` or `ps`, an uninspectable registry, an unverifiable holder. Unknown blocks disruptive operations exactly like
  busy. It is never a statement that the checkout is idle.

The verdict uses every matching process. The output gives the total (active, passive and accepted), lists the first
ten, says how many more were omitted, and `--all` lists every one. The visibility line reports the worst visibility
over all targets.

## Disruptive and destructive checks

- `--disruptive` (a branch switch, reset, rebase, commit in a shared tree, rebuild): requires this session's **live
  exclusive** claim that **covers** the scope, passed with `--session`. Covering is stricter than overlapping: a
  checkout claim covers everything, a paths claim only paths inside its own, a branch claim only that branch. A shared
  claim never authorizes it, and neither does a `paths=docs/**` claim for a checkout-wide `git switch`. Uncommitted
  work blocks, unless all of it lies within the paths given with `--own`.
- `--own PATH` (repeatable; a file, or a directory covering what lies beneath it) declares what this session changed.
  It is for a commit of exactly those paths, or a switch that carries them. Each path is the session's own statement,
  recorded in the evidence; declare only what you changed, stage only what you declared, and never `git add -A`.
  Renames count both paths. `--own` is refused with an ordinary or destructive check.
- `--destructive` (deleting files or directories, removing a worktree, discarding work): everything `--disruptive`
  requires, all uncommitted work blocks, idle terminals block, and no passive acceptance ever applies.

## This session's own processes

The check excludes only processes established, by ancestry, to belong to this session: the holder (validated as a
session boundary, as in [holder identity](protocol.md#holder-identity)), all of its descendants, and the tool's own
process chain. The number excluded is printed. Nothing is excluded because of its name. If no holder can be
established, only the tool's own chain is excluded, which may report the session's helper processes as busy:
conservative, never optimistic.

## What a matching process is

Every process whose working directory or open files lie in the scope falls in one class. Names are never consulted.

| Class | Evidence | Ordinary and disruptive checks | Destructive checks |
|---|---|---|---|
| **Idle terminal** | Only its working directory is in the scope. It is its controlling terminal's session leader and in that terminal's foreground (`ps` state flags `s` and `+`, on macOS and Linux). It has no child processes. All of this holds in a process snapshot taken before the open-file scan and in one taken after it, and its start time can be read | No conflict: listed, verdict unaffected | Busy: the operation would remove or discard what a person's terminal works in |
| **Passive** | Only its working directory is in the scope and it has no children, but it is no idle terminal: a detached or background worker, a command typed into a terminal, a process whose terminal state changed during the check. The reason is printed | Busy. The owner may accept that one identity for a reversible operation ([below](#owner-acceptance-of-a-passive-process)) | Busy; no acceptance applies |
| **Active** | It holds a file open in the scope (for reading or writing, executables and mapped libraries included), or has child processes (a shell running anything), or its start time cannot be read | Busy | Busy |

Why an idle terminal is no conflict: a shell waiting at its prompt runs nothing. That a person may type into it later
is a future action, which no snapshot rules out for any process; a cooperating agent declares its work with a claim,
and a person's own git commands meet git's own refusals. A reader such as a dev server or an editor is active,
because a branch switch changes what it reads.

Each check takes fresh snapshots: a terminal that starts a command is active at the next check, and a new process at a
reused PID has to qualify again. An idle terminal never stands in for this session's claim, and never hides another
agent's claim, a git operation in progress, uncommitted work or incomplete visibility. Shells that keep a helper
process running beneath them (some prompt themes do) count as running something, and are active.

## Owner acceptance of a passive process

For a **reversible** operation, the owner may accept one established passive process that the check cannot classify
further (a detached worker, for example), after deferring and re-checking has not cleared it:
1. Show the owner the passive line (process, command, working directory, reason, identity) and the operation.
2. With the owner's explicit approval for that identity and operation, run
   `check --session T --disruptive --accept-passive <identity>`, chained with the operation.
3. The acceptance applies only while the same process (same PID **and** start time) is still passive: each check
   revalidates it. A restarted process, a child process or an open file ends it.
4. Record the acceptance in the handoff or report.

An acceptance never applies to `--destructive` checks, never stands in for this session's claim, and never hides
another agent's claim, uncommitted work, a git operation in progress or incomplete visibility. There is no global
switch to ignore processes, and none is needed for idle terminals.

## Interpreting benign system activity

The operating system and tools often touch a checkout: Spotlight (`mdworker_shared`), file-system event daemons, IDE
indexers, backup agents, antivirus scanners. The check reports them like any other process, because a familiar name is
not evidence of harmlessness.

To judge such a report:
1. Read what it holds: `lsof -p <pid>`. A read-only handle on files you are not about to delete is usually harmless for
   a branch switch; a write handle, a working directory inside the checkout, or a lock file is not.
2. Re-run the check after a short wait. Indexers come and go; a persistent holder deserves attention.
3. Never kill a process you did not start without the owner's authorization.
4. For destructive operations (deleting, removing a worktree), a reported holder blocks the entry until it is gone or
   the owner decides.
5. Record what you saw and decided in the handoff or report. Do not add the process to any allowlist: there is none.

## What it cannot detect

- Agents or processes on other machines (remote branches and PRs are the only signals there).
- Processes of other users, unless run as root (reported as owner-complete visibility).
- Processes of this user that the system does not let `lsof` read (non-dumpable processes, as on GitHub-hosted
  Linux runners). Visibility is then partial, and the check answers unknown, never idle, unless run with more
  privilege. Ordinary work is unaffected; only disruptive steps wait for the owner.
- A process that will write into the checkout but has no working directory or open file there yet.
- What a person types into an idle terminal after the check, or what an idle process does next.
- Activity between the check and your operation: chain the check with the command to narrow the window.
- On Windows, or without `lsof` and `ps`, processes at all: the verdict is unknown.
- Processes in another PID namespace. In a Linux PID namespace other than the kernel's initial one (most containers),
  the check reports coordination as unavailable and an agent there cannot hold claims; coordinate such setups
  manually. The detection is best effort: it compares this process's PID namespace with the initial one.
