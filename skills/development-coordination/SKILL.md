---
name: development-coordination
description: Coordinate cooperating coding agents sharing one git checkout, without a daemon or service. Covers session claims through a serialized advisory registry (acquire, renew, release, transfer to a successor, recovery after holder death), conservative overlap of checkout, branch, path and resource scopes, holder identity by host, boot, PID and start time validated as a session boundary, activity checks of process working directories, open files, claims, git operations in progress and uncommitted work, presence versus writes and work, partial visibility reported as unknown, safe disruptive and destructive operations, and fallbacks for Windows, network filesystems and containers. Use before switching branches, committing, resetting, rebasing, cleaning or rebuilding in a checkout other agents may use, before starting or stopping a shared dev server, before pushing to a branch you did not create, when handing work to another session, when another agent's activity is observed, or when a harness offers a worktree.
---

# Development Coordination

Lets several coding agents (Claude Code, Codex, OpenCode or others) work in one shared checkout without stepping on
each other: who holds the working tree, whether anything is running in it, and how to perform a disruptive operation
safely. Everything is files, git and the standard library: no daemon, database or hosted service.

- The protocol, overlap rules and holder identity: [references/protocol.md](references/protocol.md).
- The activity check and how to read it: [references/activity-check.md](references/activity-check.md).
- Safe execution, busy checkouts, fallbacks and composition: [references/procedures.md](references/procedures.md).
- Checks that run without being remembered (`guard`, git hooks, the agent command gate): [references/gates.md](references/gates.md).
- The shared risk, authorization and evidence rules: [references/operational-core.md](references/operational-core.md)
  (a generated copy; do not edit it).

## When to use it, and when not

Use it when you will change shared state that another agent may depend on: switching branches, committing, resetting,
rebasing, cleaning or rebuilding in a checkout others may use; starting or stopping a long-lived dev server; pushing to
a branch you did not create.

Do **not** use it for routine work in your own scope. No claim per edit, no activity check before every test run, no
confirmation prompts. One session-level claim covers a whole task.

## Principles

1. **A clean working tree is not an idle checkout.** Another agent may be running a server, a build or a git command
   in it. Check before disruptive operations.
2. **Claim the checkout once per session** when you will modify a shared working tree, then work normally. Renew it
   for long tasks; release it when the task ends, or transfer it when another session takes over.
3. **Unknown is not idle.** Partial process visibility, an uninspectable registry or a missing capability is reported
   as unknown, and unknown blocks disruptive operations.
4. **Claims are advisory.** They stop cooperating agents, not other processes. The activity check is the backstop.
5. **Busy means defer, hand off or choose a non-conflicting alternative.** Never stash or overwrite another agent's
   work, switch branches under another session's running work, kill another session's processes, bypass git's refusals, or create
   a worktree because the checkout is busy.
6. **Owner approval does not resolve unknown concurrency.** It authorizes an operation; it does not make an unknown
   process safe to disturb.
7. **Revalidate immediately before a destructive step**, chained with it.

## Session workflow

```bash
C=skills/development-coordination/scripts/coordination.py      # or this skill's installed scripts/ folder
python3 $C check                                                 # read-only: idle, busy or unknown, with evidence
python3 $C acquire --scope checkout --intent "Refactor the parser" --ttl 120   # before editing
# -> {"status": "granted", "claim": {"id": "20261127T184000Z-7f3a1c2b", ...}}     the ID is public: it names the claim
python3 $C check --claim <id>                                    # after acquiring: catches non-participants
# ... edit, build and test normally: no further checks ...
python3 $C guard --claim <id> --disruptive -- git switch release/1.4     # before a disruptive step
git add -- src/parser.py && python3 $C guard --claim <id> --commit --own src/parser.py -- git commit -m "..."
python3 $C renew --id <id> --ttl 120                             # long task
python3 $C release --id <id>                                     # task ends
python3 $C transfer --id <id>          # handing over: an offer nobody can take until it is addressed
python3 $C accept --id <id>            # the successor: records its request, prints a request ID (exit 1)
python3 $C transfer --id <id> --to <request ID>    # the holder addresses the offer to that one session
python3 $C accept --id <id>            # the successor again: takes over, atomically
python3 $C archive-stale --dead        # after an interrupted session: its claim, kept for review
```

`guard` runs the command only when its own check is idle, so a busy or unknown verdict cannot be passed over by a
pipe or a forgotten `&&`. Routine read-only work needs no claim and no check.

The tool records the session's long-lived process as holder and checks that it stands for this session alone (no
other terminal and no other claim holder beneath it, and running for ten seconds, so that a `timeout`, `make` or
script in between never becomes the holder); it never goes by process names. Under Codex, whose threads all run
beneath one shared process, a thread is held as that thread: the runtime process that supplied `CODEX_THREAD_ID`
and a digest of it (never the ID), so two threads are two holders and one thread stays one across its commands. A
marker the nearest process inherited, a missing or malformed one, or an unreadable environment refuses with its cause;
never unset or set the variable, or point `--holder-pid` at the runtime.
Leave `--holder-pid` unset unless that choice is wrong. That process identity is the session's authority. A claim ID only names a claim:
`renew`, `release`, `transfer` and `check`/`guard --claim` need the holder's exact identity (not a relay or an agent
started beneath it); the hooks let the holder's own git commands through on its behalf, and grant nothing else; `accept --id` takes over
only an open offer the holder addressed to the caller's own process, and otherwise records a request the holder may
address; `adopt --id` needs a holder that provably died. A session that knows the claim ID, or another session's
request ID, or uses the same `--agent` label, gains nothing. No command prints, takes or stores a credential an agent
could copy: the offer's secret stays in `.agent-state/credentials/`, read by the tool alone, so handing over never
passes a secret through a transcript, a log or a handoff record
([ownership lifecycle](references/protocol.md#ownership-lifecycle), and
[the trust boundary](references/protocol.md#trust-boundary): this protects against accidents and leaks, not against
a hostile process of the same OS user).

**Presence is not a conflict.** A process in the checkout is judged by what it does there, never by its name:

- **Present, no conflict except before a destructive step:** an idle terminal, an open or resumed agent session with
  its MCP servers, read-only work, a harmless background process.
- **Writing, a conflict:** a file in the scope open for writing.
- **Working, a retry:** a process tree that keeps running or starting processes without a visible write blocks a
  disruptive step other than a commit of declared paths, such as a branch switch or reset. Check again shortly; it is not a question for the owner.
  If it is still working after a few minutes, defer that step, carry on, and report it with the process named.
- **Busy, with the reason:** anything the check cannot tie to one process.

See [what a matching process is](references/activity-check.md#what-a-matching-process-is).

**Commit your own work without asking.** A check cannot tell on its own whose uncommitted work it sees:
- **Acquire before editing.** The claim records the uncommitted paths already present, and keeps that record through
  `renew` and `transfer`/`accept`. Renew; never re-acquire mid-task, or your own edits are recorded as earlier work.
- **Commit:** stage exactly the paths this session changed, then `check --commit --own PATH` with `--own` repeated
  for each path (one path per flag), then a plain `git commit` of the index, chained. The check verifies what is staged. It preserves changes recorded when the claim
  was taken, refuses to count them as yours, and is not delayed by processes that work without writing. Any other
  uncommitted path still blocks.
  An exclusive claim on the checkout, on the current branch or on the declared paths covers it: no second claim.
- **Earlier changes the assignment covers** (a handoff, work the owner asked you to commit): declare them with
  `--own-preexisting PATH`, which the evidence records. Otherwise leave them uncommitted.
- **A branch switch, reset, rebase, merge or rebuild** that carries your changes is `--disruptive --own`. Working
  processes still delay it.

**Coordination is not authorization.** An idle verdict says the operation collides with nobody; it never permits a
destructive, external or out-of-scope step. Owner approval permits an operation; it never makes a conflict or an
unknown process safe. When the check is idle and the operation is within the assignment, proceed: do not ask. Ask the
owner only for what the risk model reserves to them, or when the check stays busy or unknown, the operation cannot
wait and no non-conflicting work remains ([when the checkout is busy](references/procedures.md#when-the-checkout-is-busy)).

| Command | Purpose | Exit status |
|---|---|---|
| `check [--scope S] [--claim ID] [--disruptive [--own PATH]... \| --commit --own PATH [--own PATH]... \| --destructive] [--own-preexisting PATH]... [--all]` | Read-only activity check. `--own` takes one path per flag, repeated for each path | 0 idle, 1 busy, 2 unknown |
| `acquire --scope S --intent TEXT [--mode shared] [--ttl M]` | Serialized conflict check and claim | 0 granted, 1 conflict, 2 unknown |
| `renew --id I [--ttl M]` / `release --id I` | Extend or end your claim (the holder's process only) | 0 done, 2 otherwise |
| `transfer --id I [--to R]` / `accept --id I` | Offer a claim, addressed to the requesting successor R; the successor requests, then takes it over atomically | 0 done, 1 requested (accept), 2 otherwise |
| `adopt --id I` | Recover a claim whose holder provably died | 0 done, 2 otherwise |
| `migrate` | Upgrade an earlier revision's claims: drop their session tokens ([migration](references/protocol.md#migration-from-version-1-claims)) | 0 done, 2 otherwise |
| `status` | List claims with their holder state | 0, or 2 if uninspectable |
| `archive-stale [--dead]` | Move claims that are expired **and** whose holder is dead to `claims/stale/`; with `--dead`, also unexpired ones of a dead holder | 0, or 2 |
| `guard [check options] -- COMMAND...` | Run COMMAND only when the check is idle | COMMAND's own, or 1 busy, 2 unknown |
| `gate [--kind ref\|destructive]` | Claims only, fast: what the hooks ask | 0 pass, 1 refuse, 2 unknown |
| `install-hooks` | Write this checkout's git hooks | 0 installed, 1 partial, 2 refused |
| `uninstall-hooks` | Remove the hooks `install-hooks` wrote, and nothing else | 0 removed |

## Scopes

| Scope | Use it for | Overlaps |
|---|---|---|
| `checkout` (default, exclusive) | Any session that modifies the shared working tree: edits, builds writing shared paths, index or HEAD changes | Everything in the checkout |
| `branch=NAME` | Operations on a ref without the working tree (push, PR updates). **Not** ownership of the working tree | The same branch, and checkout claims |
| `paths=GLOB,...` | Edits limited to paths shown to be independent of other work | Parent, child and aliased paths; checkout claims |
| `resource=ID[@PATH]` | A build directory, port or device | The same ID; paths containing or inside PATH; checkout claims |

Shared mode lets several holders read the same scope; it never authorizes writes. When overlap cannot be determined
(a path escaping the checkout through a symlink, for example), it counts as a conflict.

## What is enforced, and what is not

| Mechanism | Strength |
|---|---|
| The registry lock serializes acquire, renew, release and stale archival among agents using this tool | Enforced between cooperating agents only |
| Claims | Advisory by themselves. With the git hooks installed, git refuses commits, pushes and branch updates under another session's claim, for whoever runs it; with the agent gate, the runtime refuses such commands before they start ([gates](references/gates.md), with what gets past) |
| The activity check (working directories, open files, claims, git state, uncommitted work) | Detection, not prevention; partial visibility is reported |
| git's own refusals (index lock, non-fast-forward push, unmerged branch deletion) | Enforced by git unless forced, which is never done |
| Operating-system permissions, branch protection, owner-installed harness rules | Enforced outside this skill |

A race window remains between a check and the operation for processes that do not participate. Chaining the check with
the command narrows it; nothing closes it. The protocol does not guarantee safety against arbitrary concurrent writers.

## Platforms

- **Tested:** macOS (locally), with `fcntl.flock`, `ps` and `lsof`: every path, including the full idle check and
  `guard`. Linux (CI): claims, transfer binding and the path where process visibility is partial, which answers
  unknown. The hosted runner sees only part of its process list, so its idle verdicts are not exercised there.
- **Documented fallback, not tested:** on Windows, on network or unidentified filesystems, in containers with their
  own PID namespace and
  wherever locking or process inspection cannot be established, the tool reports coordination as unavailable and the
  result as unknown. It never reports a grant or "idle" it cannot back. Ordinary non-conflicting work continues; disruptive
  operations follow the manual procedure in [procedures](references/procedures.md#manual-coordination-fallback).
- Remote branches and PRs are coordination signals across machines, not distributed locks.

## Composition

- **`workspace-housekeeping`** owns worktree policy, worktree removal, deletion manifests and the authoritative
  in-use check; this skill runs a generated copy of that check (`scripts/path_in_use.py`) and never re-implements it.
  If housekeeping is not installed, delete nothing that is not a disposable, task-owned file without the owner's
  approval.
- **`agent-handoff`** (Phase 1c) records the claim ID and whether a transfer is offered, never a credential, so the
  session given the handoff can accept the claim and resume.
- **`instruction-governance`** (Phase 1d) carries this skill's consultation triggers into each agent's instruction
  file and holds any owner-approved standing exception, for example one permitting worktrees for a named task.

## Example: two agents, one checkout

Agent A (Claude Code) claims the checkout for a refactor. Agent B (Codex) is asked to switch to the release branch:

```text
B$ python3 coordination.py acquire --scope checkout --intent "Switch to release/1.4 and build an RC"
{"status": "conflict", "conflicts": [{"state": "live", "reason": "process 41237 is running",
 "intent": "Refactor the parser", "agent": "claude-code", "expires": "2026-11-27T20:40:00Z", ...}]}
B$ python3 coordination.py check
verdict: busy
coordination: available
evidence: claim 20261127T184000Z-7f3a1c2b (exclusive checkout, live: process 41237 is running): Refactor the parser
evidence: 2 matching processes (1 writing, 0 working, 1 present, 0 unidentified)
evidence: writing: process 52110 (node) works in /work/app; has open /work/app/dist/app.js; has /work/app/dist/app.js open for writing; identity 52110:3f9a61c0d2e84b17
evidence: present (no conflict): process 48817 (zsh) works in /work/app; at the prompt of terminal ttys004; nothing open for writing in the scope; identity 48817:91c2d0e4a7b35f18
```

B does not switch, stash or open a worktree. It tells the owner the checkout is held for the parser refactor until
20:40, and offers to wait, to prepare the release notes meanwhile, or to ask A's session to hand over.

## Common mistakes

| Mistake | Correction |
|---|---|
| Treating a clean `git status` as "nobody is working here" | Run `check`: processes, open files, claims and git state |
| Claiming per edit, or checking before every test | One session claim; check only before disruptive steps |
| Treating an expired claim as abandoned | Stale needs expiry **and** a dead holder; an expired claim whose holder runs is a conflict |
| Ignoring a process because its name looks harmless | Judge by identity and evidence; see [benign activity](references/activity-check.md#interpreting-benign-system-activity) |
| Opening a worktree because the checkout is busy | Defer, hand off or pick a non-conflicting task; worktrees need explicit authorization |
| Retrying with `--force` after git refuses | Investigate the refusal |
| `check ... \| head && git push` | The chain follows `head`. Use `guard ... -- git push` |
| Running `acquire` through `timeout`, `make` or a background subshell | Run it directly from the session: a short-lived process is refused as holder |
| Unsetting or setting `CODEX_THREAD_ID`, or naming the Codex runtime with `--holder-pid`, after `missing-runtime-identity` or `inherited-runtime-marker` | The thread cannot be established from here. Run the command directly from the thread (not through a nested agent or relay); otherwise report it |
| Renewing or releasing through `timeout`, `make` or a script | Run it directly from the session: a relay is not the holder, whatever it was started by |
| Using a branch claim to edit the working tree | Branch claims cover the ref only; edits need a checkout or independent paths claim |
| Treating a claim ID as ownership, or looking for a token to pass on | The ID only names the claim: the successor requests with `accept --id`, the holder addresses that request with `transfer --to`, the successor accepts; `adopt` only once the holder has provably died |
| Asking the owner about an idle terminal, an open agent session or a commit of your own declared paths | None is a conflict: proceed. The owner decides authorization, not whether processes exist |
| Judging a process by its existence, or calling it harmless because it looks quiet | Judge what the check reports it doing: writing conflicts, working delays a branch switch or reset, present blocks only a destructive step |
