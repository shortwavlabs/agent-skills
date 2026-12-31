# Procedures

## Contents
- [Session lifecycle](#session-lifecycle)
- [Handing a claim to another session](#handing-a-claim-to-another-session)
- [Safe execution of disruptive operations](#safe-execution-of-disruptive-operations)
- [Common operations](#common-operations)
- [When the checkout is busy](#when-the-checkout-is-busy)
- [Manual coordination fallback](#manual-coordination-fallback)
- [Several machines](#several-machines)
- [Composition with other skills](#composition-with-other-skills)
- [Limitations](#limitations)

## Session lifecycle

1. **Start.** If the task will modify a shared working tree, run `check`, then `acquire --scope checkout`, before
   editing: the claim records the uncommitted paths already there, so they are never taken for yours. Keep the claim
   ID; name it in your handoff record. It is public and only names the claim: this session's process is the holder.
2. **Work.** Edit, build and test normally. No claim per edit, no check before every test run.
3. **Renew** before the claim expires if the task continues (`--ttl` is in minutes, at most 1440). Never release and
   re-acquire mid-task: the new record would count your own edits as earlier work.
4. **Release** when the task ends. If another session takes over, transfer the claim instead of releasing it (see
   below). There is no token to hand over, and none is needed.

Read-only work (reviewing, running tests in your own build directory, reading logs) needs no claim.

## Handing a claim to another session

| Situation | What to do |
|---|---|
| You are handing over (compaction ahead, quota running out, switching agent or model) | `transfer --id I --ttl 60`, then `handoff.py new --claim I`: the record says an offer is open. Nobody can take it yet. When the successor's `accept` has printed its request ID (the owner passes it on, or the successor's session reports it), address the offer with `transfer --id I --to R`. The claim stays yours until then. If your process ends before you address the offer, nobody can accept it and another session may recover the claim at once with `adopt`; an offer you addressed stays reserved for its recipient until it lapses |
| The successor finds an open offer | `accept --id I` before it lapses, only if it is the handoff you were given. Exit 1 (`requested`) prints a request ID: give it to the holder's session (through the owner), which runs `transfer --id I --to R`; then `accept --id I` again. From then on your process is the holder: renew, check and release by the ID |
| `accept` says the offer is addressed to another session | It was meant for another successor, or the holder chose another request. Do not retry: ask the owner which session should take over |
| The holder ended before addressing its offer | Nobody can accept it, and `accept` says so. If this is the handoff you were given, recover the claim now with `adopt --id I`: it ends the offer and its credential in the same locked update, and what the holder left uncommitted is recorded as earlier changes (below). If the claim was released, acquire anew |
| The holder ended after addressing its offer | The offer stays reserved for its recipient until it lapses: the recipient still accepts with `accept --id I`, and `adopt` is refused until then |
| An offer made by an earlier revision (`accept` says it has no credential here) | Not accepted: its token was printed. The holder runs `transfer --id I` again; if the holder has died, the offer lapses and the claim is recovered as below. Never copy an old token into a command or record |
| The previous session died without offering a transfer | `adopt --id I` succeeds only once the holder is provably dead (process gone, PID reused or host rebooted). What it left uncommitted is recorded as earlier changes; the claim's history records the recovery |
| The holder is alive, unknown, or on another host | Nothing takes the claim over. Ask the holder to transfer or release it, or wait for expiry and the owner's decision |
| No safe transfer is possible | Release it (or let it expire) and acquire anew; report the gap between the two claims in the handoff |
| `acquire`, `renew` or `release` says `missing-runtime-identity` or `inherited-runtime-marker` (a Codex command) | The thread cannot be established from here: a command without its thread ID, or one run through a nested agent or relay that carries the marker itself. Run it directly from the thread; otherwise do the work that needs no claim and report the step. Never set or unset `CODEX_THREAD_ID` or name the runtime with `--holder-pid` |
| The Codex runtime restarted while a thread held a claim | Its holder process ended: the claim's holder is dead. The same thread, resumed, is another identity: recover the claim with `adopt --id I` (what was left uncommitted is recorded as earlier changes) |
| A Codex thread ended while its runtime keeps running | Nothing shows that the thread ended: its claim stays held. Release it from the thread before it ends; otherwise it expires and the owner decides, or the runtime's end clears it |
| A claim an earlier revision granted to a shared runtime process blocks you (its holder is that runtime; every thread is refused as its owner) | It clears by the ordinary rules once that process ends: `archive-stale` if expired, else `adopt` or `archive-stale --dead`. While the runtime runs, report it: only the owner may move the file to `claims/stale/` after expiry. Nobody's uncommitted work is touched |
| `renew` or `release` says `ambiguous-session-identity` | A terminal outside this command's chain is open beneath the holder: another session's, or a persistent one of this session's runtime. Every path refuses alike while it is open; retry once it has ended, and report it if it persists |

Naming another session's claim ID does not make this session the holder: `renew`, `release`, `transfer` and
`check --claim` refuse it and report the claim as someone else's.

## Safe execution of disruptive operations

1. **Authorization.** Establish what the risk model requires (the operational core): task scope for R1, a verified
   authorization or the owner's instruction for R2, owner reconfirmation for R3.
2. **Claim.** Hold an exclusive claim covering the operation's scope.
3. **Check.** `check --claim <id> --disruptive` (or `--destructive` for deletions and discards): claims,
   processes, git state, uncommitted work. A commit is its own kind: stage exactly the paths this session changed,
   then `check --claim <id> --commit --own <each path>`. Idle terminals, open agent sessions and read-only work
   block neither. A process writing in the scope blocks both. Work with no visible write blocks a branch switch,
   reset, rebase, merge or rebuild until it ends, declared paths or not. It does not block a commit of declared paths
   (see [what a matching process is](activity-check.md#what-a-matching-process-is)).
4. **Preconditions.** Confirm what the operation assumes still holds (the branch exists, the tree is clean, the commits
   are pushed).
5. **Execute** within the authorized scope, through `guard`, which runs the command only when its own check is idle:
   `python3 $C guard --claim <id> --disruptive -- git switch release/1.4`, or for a commit
   `git add -- <paths> && python3 $C guard --claim <id> --commit --own <paths> -- git commit -m "..."`.
   The verdict goes to standard error and the command keeps standard output, so piping the result cannot let the
   command run after a refusal. A hand-written `check ... && command` still works; `check ... | head && command`
   follows `head`, which always succeeds, and is how a busy verdict was once passed over.
6. **Verify** the resulting state (`git status`, the branch, the build output).
7. **Release or renew** the claim.

Never: stash or overwrite another agent's work; switch branches under another session's running work; kill another session's
processes without authorization; bypass git's safety refusals (`--force`, `-D`, `--no-verify`); create a worktree
because the checkout is busy; treat owner approval as proof that an unknown concurrency condition is resolved.

## Common operations

| Operation | Scope | Notes |
|---|---|---|
| Switch branches, reset, rebase, merge, clean | `checkout`, `--disruptive` check | Uncommitted work blocks: preserve or attribute it first (`workspace-housekeeping`) |
| Commit in a shared checkout | `checkout` | The index and HEAD are shared even when the files are not. Stage exactly the paths you changed, `check --commit --own <each path>`, then a plain `git commit`. Changes present when you acquired the claim stay uncommitted unless the assignment covers them (`--own-preexisting`) |
| Rebuild a shared build directory | `checkout`, or `resource=build@<dir>` if independence is established | A build writing shared paths conflicts with other edits |
| Start or stop a long-lived dev server | `resource=<name>@<dir>` or `checkout` | Stopping someone else's server needs their session's consent or the owner's |
| Push to a branch you did not create | `branch=<name>` | Fetch and compare immediately before; a non-fast-forward refusal is investigated, never forced |
| Remove a worktree or delete build output | — | `workspace-housekeeping`: owner-approved manifest, in-use check, plain `git worktree remove` |
| Create a scratch environment | — | Register it and its size (`resource-budgeting`: `run --scratch`, `workspace add`); never copy a research tree when a subset will do |
| Use storage other sessions share | the project record | Reservations are taken under its lock (`resource-budgeting`); a reservation whose holder is unknown still counts |
| A harness offers an isolated worktree | — | Decline unless the owner explicitly authorized it for this task or a scoped standing exception covers it |

## When the checkout is busy

An idle verdict needs nothing more: within the assignment's scope, proceed without asking. Read the evidence of a busy
or unknown verdict first; each line says what was found and why it counts:
- **Another session's claim:** that session is working; its intent, agent and expiry are printed.
- **A writing process, or a git operation in progress:** something is changing the checkout now; the file is printed.
- **A working process** (busy only for a plain disruptive check): something runs in the scope without a visible
  write. Check again shortly; a commit of your declared paths is not blocked by it. If it is still working after a
  few minutes, the switch or reset waits: carry on with work that does not need it, and report the deferred step
  with the process named. Never stop the process, and do not ask the owner to accept it.
- **An unidentified process:** the check cannot tie its evidence to one process; check again.
- **Uncommitted work:** someone's changes, possibly yours; declare yours with `--own`. A declared path refused as
  earlier work predates your claim: leave it out, or use `--own-preexisting` if the assignment covers it.
- **Staged content outside the declared paths, or nothing staged** (a commit): stage your paths, and unstage or
  declare what you staged yourself. Content someone else staged is theirs: leave it, and defer the commit.
- **Unknown:** the check could not see enough (visibility, an unverifiable holder, unavailable coordination).

It normally leads to one of:
- **Defer:** wait for the claim to be released or the process to finish, then check again.
- **Hand off:** ask the owner, or the holding session, to release the claim or offer you a transfer.
- **Choose a non-conflicting alternative:** work that does not touch the shared tree (planning, reviewing, writing
  notes in your own files), or a narrower paths claim if its independence from the holder's work is established.

Ask the owner only when the operation cannot wait, no non-conflicting work remains, and deferring and re-checking
have not cleared it, or when the risk model reserves the operation to the owner anyway. Ask once, with the evidence
lines, the operation and what you will do meanwhile: the holder's intent, agent and expiry, or the process and its
reason. Never ask about an idle terminal, an open agent session or read-only work: none is a conflict.

Routine read-only work stays available while coordination is resolved. Reading, inspecting, running the tests of your
own scope and preparing the next step need no claim and no check.

Agents that run without an owner at hand coordinate through claims: acquire before modifying, transfer instead of
abandoning, and treat another session's claim as a reason to wait or to choose other work, not to ask a person to
arbitrate. Re-check after a wait proportionate to the claim's expiry. An unattended agent that stays blocked records
the evidence in its handoff and stops the conflicting step; it never forces past it.

## Manual coordination fallback

Where the tool reports claims or process inspection as unavailable (Windows, network filesystems, missing `lsof` or
`ps`), ordinary non-conflicting work continues. For a genuinely disruptive operation:
1. State the operation, its scope and its expected duration to the owner (and in the PR or handoff if other agents
   read them).
2. Wait for the owner's confirmation that no other session is using the checkout. This is coordination, not a lock.
3. Rely on git's own refusals and never force past them.
4. Report what you did and that no automated mutual exclusion was available.

## Several machines

Local claims are invisible to other machines, and nothing is pushed to share them. Across machines the signals are the
remote's own: an open PR or a recently pushed branch belongs to whoever opened or pushed it. Fetch and compare
immediately before pushing to a branch you did not create. These are signals, not distributed locks.

## Composition with other skills

- **`workspace-housekeeping`** owns worktree policy and removal, deletion manifests, backups and the authoritative
  in-use check. This skill's `scripts/path_in_use.py` is a generated, byte-checked copy of that check.
- **`agent-handoff`** (Phase 1c) carries the claim ID, and whether a transfer is offered, across sessions (never a
  credential), and verifies authorization references before a receiving agent acts.
- **`instruction-governance`** (Phase 1d) carries this skill's consultation triggers into each agent's instruction file, in
  canonical blocks that the owner places, and holds any owner-approved standing exception.

## Limitations

- Claims bind only agents that use the tool; the registry is not a security boundary. The [gates](gates.md) make
  git and the agent runtimes ask on their own, and say what still gets past them.
- A race window remains between any check and the operation for processes that do not participate.
- Cross-machine coordination and network filesystems are out of scope for the lock.
- Process visibility is limited to what `lsof` can read; other users' processes need root.
- Tested on macOS and Linux only; the Windows behaviour is a documented fallback (unknown), not a tested feature. On
  Linux, CI exercises claims, transfer binding and the path where process visibility is partial (unknown); the full
  idle-check and guard path is verified on macOS.
- Agents in containers sharing the checkout see different PID namespaces: in an isolated PID namespace claims are
  unavailable and the check reports unknown (best-effort detection). Coordinate such setups manually.
- A shell that started two agents is recognised as shared only once one of them holds a claim; until then an explicit
  `--holder-pid` naming that shell would be accepted. Leave `--holder-pid` unset unless the automatic choice is wrong.
- A stray file in `.agent-state/claims/` other than a regular `.DS_Store` makes the registry uninspectable, so every
  acquisition reports unknown until the owner removes it. An unrecognized entry is never skipped silently.
