# Activity check

`python3 scripts/coordination.py check [--scope S] [--claim ID] [--disruptive [--own PATH]... | --commit --own PATH [--own PATH]...
| --destructive] [--own-preexisting PATH]... [--all]` is read-only: it creates no registry, runs git without optional locks and writes no bytecode. `--own` takes one path per flag: repeat it for each path. It answers
**idle**, **busy** or **unknown**, and says whether coordination is available, what visibility it had and what it
found.

## Contents
- [What it inspects](#what-it-inspects)
- [Verdicts and output](#verdicts-and-output)
- [Disruptive and destructive checks](#disruptive-and-destructive-checks)
- [This session's own processes](#this-sessions-own-processes)
- [What a matching process is](#what-a-matching-process-is)
- [Interpreting benign system activity](#interpreting-benign-system-activity)
- [What it cannot detect](#what-it-cannot-detect)

## What it inspects

| Evidence | How | Effect |
|---|---|---|
| Coordination availability | `fcntl`, the filesystem type, the PID namespace, the registry's safety and git-ignore status | Unavailable: unknown, reported on its own line, never as idle |
| Other agents' claims overlapping the scope | The registry, read without the lock (claims are published atomically) | Live, expired-held, dead-unexpired or transfer-pending: busy. Unknown holder: unknown. Uninspectable registry: unknown |
| The claim named with `--claim`, if it is not active or another process identity holds it | The registry | Busy: it is not this session's claim (a claim ID is not ownership: accept a transfer or recover it first) |
| Processes using the scope | `scripts/path_in_use.py`, a generated copy of `workspace-housekeeping`'s in-use check: every readable process's working directory **and** open files, including executables and mapped libraries, for every target of the scope. Then, for the processes it matched only, their access modes (a second, targeted `lsof`) and their process trees (two `ps` snapshots, one on each side of the scan) | Judged by what each does ([below](#what-a-matching-process-is)): writing conflicts, working delays a plain disruptive check, present blocks only a destructive one. Partial or failed visibility on any target: unknown |
| Git operations in progress | `index.lock`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `BISECT_LOG`, `rebase-merge/`, `rebase-apply/` in the git directory | Busy |
| Uncommitted and untracked work | `git status --porcelain`, and the record of the paths present when this session's claim was taken | Reported. Disruptive: busy, because the operation would put it at risk and its owner is unknown, unless every path lies within the paths this session declares as its own (`--own`) and none of those was recorded when the claim was taken. A commit also preserves recorded paths it leaves out. Destructive: busy |
| Staged content (`--commit` only) | `git diff --cached --name-only` | Busy if nothing is staged, or if a staged path lies outside the declared paths |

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

The verdict uses every matching process. The output gives the total (writing, working, present, unidentified), lists the first
ten, says how many more were omitted, and `--all` lists every one. The visibility line reports the worst visibility
over all targets.

## Disruptive and destructive checks

- `--disruptive` (a branch switch, reset, rebase, commit in a shared tree, rebuild): requires this session's **live
  exclusive** claim that **covers** the scope, recognized by this session's process identity (and named with
  `--claim` to insist on one). Covering is stricter than overlapping: a
  checkout claim covers everything, a paths claim only paths inside its own, a branch claim only that branch. A shared
  claim never authorizes it, and neither does a `paths=docs/**` claim for a checkout-wide `git switch`. Uncommitted
  work blocks, unless all of it lies within the paths given with `--own`. A working process blocks it, declared paths
  or not.
- `--commit` (a commit of exactly the declared paths, and nothing else): everything `--disruptive` requires, with
  three differences.
  - It needs `--own`.
  - What is staged must lie within the declared paths, and something must be staged. Stage first, check, then commit
    the index with a plain `git commit` (no `-a`, no paths), chained.
  - Working processes that write nothing do not block it. Undeclared paths recorded when the claim was taken are
    preserved instead of blocking, while undeclared paths that appeared since still block.
- `--own PATH` (repeatable; a file, or a directory covering what lies beneath it) declares what this session changed.
  Each path is the session's own statement, recorded in the evidence. Declare only what you changed, stage only what
  you declared, and never `git add -A`. Renames count both paths. A declared path recorded when the claim was taken
  is refused: its changes predate this session. So is every declared path when the claim holds no record (a claim
  taken by an earlier revision). `--own` is refused with an ordinary or destructive check.
- `--own-preexisting PATH` declares a path whose earlier changes the assignment covers: a handoff, or work the owner
  asked this session to commit. The evidence names it. Without that, leave earlier changes uncommitted.
- **The record.** `acquire` stores the paths uncommitted at that moment in the claim (`preexisting`), and `renew`,
  `transfer`/`accept` and `adopt` keep it. Acquire before editing and renew rather than re-acquire, or your own edits
  are recorded as earlier work.
- `--destructive` (deleting files or directories, removing a worktree, discarding work): everything `--disruptive`
  requires, all uncommitted work blocks, and so does every process in the scope, present or not.

## This session's own processes

The check excludes only processes established, by ancestry, to belong to this session: the holder (validated as a
session boundary, as in [holder identity](protocol.md#holder-identity)), all of its descendants, and the tool's own
process chain. The number excluded is printed. Nothing is excluded because of its name. If no holder can be
established, only the tool's own chain is excluded, which may report the session's helper processes as busy:
conservative, never optimistic. Under a runtime that runs several sessions from one process (Codex), the runtime's
whole tree is never excluded: only the processes whose exact environment carries this thread's ID. Another thread's,
or one whose environment cannot be read, is judged like any other session's: writing conflicts, an idle terminal is
present, no conflict.

## What a matching process is

Every process whose working directory or open files lie in the scope falls in one class, by what it does there. Names
are never consulted, and no PID is remembered.

| Class | Evidence | Ordinary check | Commit of declared paths (`--commit`) | Other disruptive check (a switch, reset, rebase, merge or rebuild, with or without `--own`) | Destructive check |
|---|---|---|---|---|---|
| **Present** | Its working directory, files open for reading, program text or mapped files in the scope, and a quiet process tree: the same processes on both sides of the scan, none running. This covers idle terminals ("at the prompt of terminal ..."), open or resumed agent sessions and their MCP servers, read-only work such as a dev server or an editor reading files, and harmless background processes | No conflict | No conflict | No conflict | Busy: the operation would remove or discard what it works in |
| **Ended** | Matched by the scan, gone before it was classified, with nothing open | No conflict | No conflict | No conflict | Busy |
| **Working** | Its tree was running (`ps` state R, D or U), or started or ended processes, and still was after up to three re-samples half a second apart; nothing was seen writing | No conflict, reported | No conflict, reported | **Busy**: check again shortly; not a question for the owner | Busy |
| **Writing** | A file in the scope open for writing (`w` or `u`), or with an access mode lsof does not give (counted as writing), or a write seen during re-sampling | Busy | Busy | Busy | Busy |
| **Unidentified** | Alive, but its start time cannot be read, so the evidence cannot be tied to one process | Busy | Busy | Busy | Busy |

Why presence is no conflict:

- **The existence of a process changes no file.** A shell at its prompt, an agent session between turns and a reader
  change nothing in the checkout.
- **Later actions are a future no snapshot rules out, for any process.** A person may type into a terminal, or an
  agent may start a turn. A cooperating agent declares its work with a claim, and a person's git commands meet git's
  own refusals.
- **Claims coordinate shared resources; they do not license processes to exist.** An overlapping claim conflicts
  whether or not its holder is busy.

Why working is tiered:

- **A commit of declared paths changes the index and a branch reference.** No file a running process uses is
  touched.
- **A branch switch or reset changes the working tree.** It would do so under a running build or test, so the check
  answers busy until the work ends.

Each check takes fresh snapshots. A terminal that starts a command is judged at the next check, and a new process at a
reused PID has to qualify again: the command must match in both snapshots. A present process never stands in for this
session's claim, and never hides another agent's claim, a git operation in progress, uncommitted work or incomplete
visibility.

There is no switch to ignore processes, and none is needed. (`--accept-passive`, a leftover of earlier revisions that
had no effect, is gone: a script that still passes it gets a usage error, which blocks.)

## Interpreting benign system activity

The operating system and tools often touch a checkout: Spotlight (`mdworker_shared`), file-system event daemons, IDE
indexers, backup agents, antivirus scanners. The check reports them like any other process, because a familiar name is
not evidence of harmlessness.

To judge such a report:
1. Read its line: the check already tells reading from writing. A present indexer blocks only destructive steps; a
   writing one is a conflict. `lsof -p <pid>` shows the rest.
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
- Work caught between two writes while nothing in its tree runs or starts: it reads as present.
- Activity between the check and your operation: chain the check with the command to narrow the window.
- On Windows, or without `lsof` and `ps`, processes at all: the verdict is unknown.
- Processes in another PID namespace. In a Linux PID namespace other than the kernel's initial one (most containers),
  the check reports coordination as unavailable and an agent there cannot hold claims; coordinate such setups
  manually. The detection is best effort: it compares this process's PID namespace with the initial one.
