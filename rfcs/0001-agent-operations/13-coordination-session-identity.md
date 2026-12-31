# 13. Coordination: session identity under shared runtime hosts (issue 83)

Part of [RFC 0001: Operational Skills](README.md). Status: **in review** (revision 34). Remediation of
[issue 83](https://github.com/shortwavlabs/agent-skills/issues/83), authorized by the owner on 2026-12-30 as a separate
assignment; the GitHub project coordination work (GPC2) is suspended meanwhile. Nothing here is installed.

## Contents
- [The assignment](#the-assignment)
- [Evidence](#evidence)
- [Original design assumptions](#original-design-assumptions)
- [Root cause](#root-cause)
- [Corrected identity model](#corrected-identity-model)
- [Conflict model](#conflict-model)
- [Compatibility and recovery](#compatibility-and-recovery)
- [Regression register](#regression-register)
- [Runtime qualification](#runtime-qualification)
- [Qualification](#qualification)
- [Phase 2: proposed, not implemented](#phase-2-proposed-not-implemented)
- [Resource use](#resource-use)
- [Known limitations](#known-limitations)

## The assignment

Two failures were reported with Codex sessions that share a parent process:

- **Regression A, release.** Two Codex threads worked in separate worktrees on separate branches. The feature thread
  could not release its own claims "because another thread's terminal shared the same parent process", leaving an
  expired-held branch claim and a live worktree claim that only the owner could clear.
- **Regression B, acquisition.** During GPC2's preflight, on a clean checkout with no claims, `acquire --scope
  checkout` returned exit 2, and an explicit probe said `--holder-pid <pid> is not a session boundary: it hosts
  another terminal`. The issue's second comment adds that the same runtime parent was **granted** a claim once the
  sibling terminal had gone, and that successive commands ran as short-lived workers beneath that parent.

The owner asked for the root cause, not a way past the current refusal: which session asks, whether it owns the claim,
what the claim covers, whether the operation conflicts with other work, and whether the evidence suffices, each
established on its own. The trust boundary stays as it is: the tool protects cooperating agents against accidents,
not against a hostile process of the same OS user.

## Evidence

Kept apart by how it was obtained. No process identifiers, arguments or thread identifiers are recorded here.

| Kind | Evidence |
|---|---|
| Reported (issue 83) | Regressions A and B above; the grant once no sibling terminal was open; short-lived workers beneath one runtime parent |
| Observed, this machine (macOS, 2026-12-30) | The installed `development-coordination` is identical, file for file, to the baseline `ebdece4`. The Codex desktop runtime ran as `codex app-server` (started by launchd) with a second `codex app-server --listen ...` beneath it and its MCP servers as children, and no other process beneath them while idle. Codex CLI 0.179.0 is installed. This Claude Code session (desktop) has its own `claude` process, each command a `zsh -c` child with no terminal |
| Read, Codex source at `rust-v0.179.0` | `codex-rs/core/src/exec_env.rs` injects `CODEX_THREAD_ID` into a command's environment "when a thread id is provided" (and a `CODEX_SESSION_ID` naming the shared root session) |
| Found by code search, default branch (not read at the tag) | `unified_exec/process_manager.rs` and the exec server strip an inherited `CODEX_THREAD_ID` before setting their own |
| Inferred, not verified | That every command of a thread carries the marker; that each Codex runtime (app-server, TUI, `exec`) runs several threads, subagents included, from one process; that each Claude Code session has its own process (one session seen); that this topology is the one behind the reported failures. The owner's probe decides these |
| Not observed | The ancestry of a Codex command worker during a live run with two threads. The owner is asked to run the read-only probe in [Runtime qualification](#runtime-qualification) |
| Synthetic, real processes | The fixtures of `shared_host_self_test` ([register](#regression-register)): a real long-lived host process runs each command of one or several sessions as a fresh worker that resolves its holder automatically, with real pseudo-terminals, real git worktrees and hooks. A Codex-like host marks each session's workers with its own `CODEX_THREAD_ID`. This is not a Codex or Claude Code run |

## Original design assumptions

From [protocol: holder identity](../../skills/development-coordination/references/protocol.md#holder-identity):

1. **A1.** The nearest long-lived ancestor of a command that is not a `sh -c`-style wrapper stands for exactly one
   session ("under Claude Code or Codex that is the agent process").
2. **A2.** Whether that process hosts several sessions shows in the process tree at the moment of the call: another
   controlling terminal beneath it, or another registered claim holder beneath it.
3. **A3.** A holder's descendants are its session: the activity check excludes them as "this session's own", and the
   git hook gate counts a claim as the caller's own whenever its holder is anywhere in the caller's ancestry.

## Root cause

**A1 is false for Codex** (reproduced synthetically; the topology is reported and inferred until the owner's probe). A Codex runtime is one process that runs every thread's commands as its direct children,
so the nearest long-lived ancestor of a thread's command is a process all its threads share. A2 then decides, from
whatever happens to be open at that instant, whether that shared process may stand for "the session":

- When any other pseudo-terminal is open beneath it, another thread's or a persistent one of the same thread, the
  host is refused: **Regression B** for acquisition, and **Regression A** for a claim it already holds, since
  renew and release re-run the same test on every call.
- When none is open, the host is accepted, and **every thread of that runtime is the same holder.** Any of them
  renews, releases or transfers the others' claims (the grant reported in the issue's second comment is this case).

The three consumers of identity then diverge (A3):

| Consumer | Behaviour under a shared host | Defect |
|---|---|---|
| `renew`, `release`, `transfer`, `check --claim` | Re-run A2 on every call | Ownership comes and goes with sibling terminals (A); granted to every thread when none is open |
| `claims_gate` (git hooks, agent gate) | Ancestry only, no boundary test | Every thread's commit, push or rebase passes under any thread's claim; the gate disagrees with `release` |
| `activity_check` | Excludes the admitted holder's whole process tree | Another thread's writer in the checkout is invisible: a disruptive step proceeds over it |

The same disagreement exists without Codex: a command run through a relay process (a script, `make`, `timeout`) is
refused by `renew` (the relay is the nearest candidate) but passes the gate; an agent started inside a session that
holds its own claim is refused by `release` but passes the gate under the outer session's claim. The
[register](#regression-register) reproduces each of these against the unchanged tool.

## Corrected identity model

The tests stay name-free and the claim format is unchanged. Four rules:

1. **A runtime that serves several sessions from one process is recognized by its own marker, and refused.** A
   command whose environment carries `CODEX_THREAD_ID` was started by a Codex runtime, whose process is shared by its
   threads. No process then stands for the session alone, so the tool records no holder for it and treats no claim as
   its own, whatever terminals happen to be open (cause `unsupported-runtime-topology`). The marker only ever refuses:
   its value is never read, compared or recorded, and it grants nothing. Read-only `check` and `status` keep working.
2. **Admission, when a holder is recorded** (`acquire`, `accept` and its request, `adopt`): the nearest long-lived
   non-wrapper ancestor, as before, provided rule 1 does not apply, it hosts no other terminal and contains no other
   session's claim holder (cause `ambiguous-session-identity`), and it has run for ten seconds
   (`short-lived-process`). A refusal states its cause and reason.
3. **Ownership, one test for every path that asks whose a claim is** (`renew`, `release`, `transfer`,
   `check --claim` and the activity check's own claims, `claims_gate` and the git hooks): the caller belongs to the
   recorded holder's session when rule 1 does not apply; the recorded holder (PID, start time, host, boot) is in the
   caller's ancestry; no other claim's live holder lies between them (a nested agent with its own claim is its own
   session); and the recorded holder still passes the boundary test of rule 2, judged with the caller's own chain.
   Otherwise the cause is `not-holder`, `ambiguous-session-identity` or `unsupported-runtime-topology`. A relay
   process between the session and the tool no longer changes the session's identity; a sibling terminal under the
   holder makes every path refuse alike, never one path grant what another refuses. `--holder-pid` still names the
   caller's session process explicitly, and is refused under rule 1.
4. **The activity check excludes only this session's processes**: its ancestry, and the admitted holder with its
   descendants. Under rule 1 there is no admitted holder, so another thread's writer is seen as such.

A session refused by rule 1 or 2 still runs `check`, `status` and `gate`, and routine git work where no other
session's claim applies: the hooks pass. What it cannot do is hold a claim; a disruptive step, which needs an
exclusive claim of its own, stays refused.

## Conflict model

Unchanged ([document 12](12-coordination-idle-terminals.md)): presence is not a conflict; writing conflicts; working
delays a branch switch or reset; anything unattributable is busy or unknown. What changes is the diagnosis of a
refusal, which now names one cause: `unsupported-runtime-topology` (rule 1), `ambiguous-session-identity` (a holder
that hosts another terminal or contains another session's claim holder), `short-lived-process`,
`missing-process-evidence` (an age or start time that cannot be read, or no candidate at all), `not-holder`. Conflicts
keep their existing per-claim states (`live`, `expired-held`, `transfer-pending`, `holder-dead-unexpired`, `unknown`),
and activity lines keep theirs (`writing`, `working`, `unidentified`, git operations in progress).

## Compatibility and recovery

- **No format change.** Claims are written exactly as before; earlier revisions read them as before.
- **A claim an earlier revision granted to a shared host is never reinterpreted.** Nothing records which thread took
  it, so no thread is treated as its owner: renew, release and the gate refuse it for every thread of that runtime
  (`unsupported-runtime-topology`), and other sessions see it held (`live` or `expired-held`), as before. It clears by
  the ordinary rules once its holder process ends (quitting the Codex runtime ends it): expired, it is stale and
  `archive-stale` moves it; unexpired, `adopt` or `archive-stale --dead` recover it. While the runtime keeps running,
  only the owner may move its file to `claims/stale/` after expiry, as for an unknown holder. Uncommitted work is
  untouched either way, and the next claim records it as present before it.
- **Behaviour that changes for existing sessions:** a Codex thread can no longer acquire a claim at all (it could
  sometimes, unsafely); a Codex thread's commit under a claim its own runtime holds is now refused by the hooks; a
  session's own commit is refused by the hooks while its holder hosts a terminal outside the command's chain, as
  `renew` already was; renew and release through a relay process now succeed. **A relaxation for the owner to
  decide:** any process beneath the holder with no claim of its own (an agent started inside the session, for
  example) now passes `renew`, `release`, `transfer`, `check --claim` and a disruptive check under the holder's claim.
  Before, only the hooks treated it so (the activity check excluded its processes but did not count the claim as its
  own). It is the price of one test on every path: the hooks cannot use the nearest-process rule, since git sits
  between the session and them. Case 6h pins it. With a claim of its own, such an agent is its own session on every
  path; and while it holds one, the outer session's `renew` and, newly, its hooks refuse the outer claim, because
  the outer process then contains another session's holder (case 6b2). That is a new commit block for the outer
  session until the inner claim ends.

## Regression register

Each case runs in `shared_host_self_test`, against real processes in temporary repositories. Expected outcomes were
fixed before the change, at the registration commit; "Baseline" is the unchanged tool at `ebdece4`, run with the same
fixtures (`shared_host_self_test(<folder of the baseline scripts>)`).

| Case | Required negative control or matrix row | Expected | Baseline |
|---|---|---|---|
| 1a | Initial acquisition, candidate hosts a sibling terminal (B) | unknown, `unsupported-runtime-topology` | unknown, undiagnosed ("hosts other sessions, or started less than 0 s ago") |
| 1b | The same with no other terminal | unknown, `unsupported-runtime-topology`; no claim written | **granted to the shared host** |
| 2a | The taker's release of a shared-host claim, beside a sibling terminal (A) | refused, `unsupported-runtime-topology` | unknown, undiagnosed |
| 2b | A sibling thread's renewal, in its own pty, beside its terminal | refused, `unsupported-runtime-topology` | unknown, undiagnosed |
| 2c | A sibling thread's git hook gate under that claim | refuse, naming the shared host | **pass** |
| 2d | A sibling thread's release once no other terminal is open | refused, `unsupported-runtime-topology` | **released by the sibling** |
| 2e | Another session's view of that claim | `expired-held` | (gone, released in 2d) |
| 2f | Recovery once the shared host ends | archived as stale | (nothing left to archive) |
| 3 | A sibling thread's writer, seen from another thread | busy, `writing` | **idle: excluded as "own"** |
| 4a-c | Two worktrees sharing git metadata; git refuses a branch checked out elsewhere | as named | as expected |
| 4d, 4e | LIMITATION, pinned: a branch claim in one worktree is not seen from another (gate pass, second grant) | pass, granted | as expected |
| 4f-m | Concurrent routine commits, pushes of different refs, a stacked branch rebased onto its moving parent, another session's commit refused | as named | as expected |

On Linux (CI), cases 4h and 5d first answered unknown: two processes of the runner, owned by the job's user, cannot be inspected, so every full check there has partial visibility. That is the existing conservative rule, and the existing self-test already treats such a machine apart (idle checks asserted as unknown with only that evidence). The issue-83 cases now do the same, and there commit without the activity check, so the hooks alone gate the concurrent commits, pushes and rebase. Two corrections that addressed the wrong cause (a retry, then starting the hosts as the self-test's children) preceded this; the second was kept, since it matches an agent's ancestry better.
| 5a-e | One session, successive workers: plain, own pty, behind a relay; `check --claim`; gate | granted, renewed, renewed, idle, pass | **5c refused** (the relay taken as a different session) |
| 5f, 5g | The same session with a persistent terminal of its own open beneath its process | renew refused `ambiguous-session-identity`, gate refuses: consistent | renew unknown, **gate pass** |
| 5h | Release through a relay | released | **refused** |
| 6a-g | An agent started inside a session, holding its own claim: cannot release the outer claim, and its gate agrees | refused; refuse | refused; **pass** |
| 6b2, 6h | Added after review: while the inner agent holds a claim, the outer session's renew and gate refuse its own claim (6b2); once it holds none, the inner agent renews the outer claim (6h, the relaxation above) | refused, refuse; renewed | refused, **pass**; **refused** |
| 7a-c | A Codex thread commits where nobody holds a claim; another session's claim stops it | committed; refused | as expected |
| 8a-h | Added after registration, as coverage: a claim handed between two sessions (offer, request, address, accept, release through a relay); a Codex thread requests it | as named; the thread refused, `unsupported-runtime-topology` | **8d: the thread's request recorded** (the holder could have addressed the offer to the shared process); **8h refused** |

The existing self-test keeps every earlier case: wrong-owner renew and release by claim ID, transfer requests,
addressing and acceptance, dead-holder adoption, PID reuse and start-time changes, incomplete visibility, malformed
registries, destructive steps, preserved uncommitted work.

### P2a register (frozen 2026-12-31, before the implementation)

Owner decisions of 2026-12-31: the descendant relaxation is rejected; runtime-bound identity is the direction for P2a;
P2b is approved in principle, design only. Cases 5c, 5h, 6h and 8h are **revised by owner decision 1**, not by a
result: renew and release through a relay process, or by an agent started beneath the holder, are refused, because
nothing in the process tree tells a relay from an independent agent. 5i and 8i (release by the session itself) are
added. Owner decision 2 **supersedes** cases 1a and 1b (a thread is now granted a claim bound to it, version 3) and 8d (its transfer request is recorded); 2a, 2b and 2d stay refused, with cause `not-holder` (a legacy claim of the runtime process belongs to no thread). Case 9, with a Codex-like runtime host serving threads a, b and c:

| Case | Expected | Pre-P2a candidate (`6d17145`) |
|---|---|---|
| 9a-c | A thread's claim is granted as version 3 with no raw thread ID stored or printed; another thread's independent claim is granted; a conflicting one is refused | refused (`unsupported-runtime-topology`) |
| 9d | Renew from a plain worker, from its own pty, and beside another thread's terminal | refused |
| 9e | The other thread's renew, release and transfer: refused, `not-holder` | refused, other cause |
| 9f | A relay process inside the thread carries the inherited marker: refused, `inherited-runtime-marker` | other cause |
| 9g | Thread-bound branch claim: own gate passes and commits; the other thread's gate and commit refused | not granted |
| 9h | An agent started inside the thread inherits its marker: cannot claim or renew (`inherited-runtime-marker`); LIMITATION, pinned: its git operations pass the gate on the thread's behalf | other cause |
| 9i, 9j | The runtime's session marker without a thread ID, and an unmarked command beneath a runtime whose thread commands run: `missing-runtime-identity` | other cause; 9j **granted to the runtime** |
| 9k | This thread's own writer is its own (its environment carries the same marker); the other thread sees it writing | **writer counted as a conflict for its own thread** |
| 9l | A marker the runtime process itself carries is stale: `inherited-runtime-marker`; a fresh thread ID it supplies: granted | refused |
| 9m | A legacy claim of the runtime process belongs to no thread: release and gate refuse | as expected |
| 9n | An idle terminal sits in the checkout, outside the runtime: a thread claims and commits | refused |
| 9o | A version 3 claim whose recorded start time differs: holder dead, no thread renews it | registry uninspectable |
| 9q | After a runtime restart the same thread is not the holder; the ordinary recovery (`adopt`) then release | refused |
| 9r | A version 2 claim carrying a runtime identity, a version 3 claim without one, and a version 4 claim make the registry uninspectable; the gate fails closed | **version 2 with a runtime identity accepted** (an earlier reader ignores it); versions 3 and 4 refused |

## Runtime qualification

The fixtures are synthetic process topologies built from real processes; they are not a Codex or Claude Code run,
and they say nothing about Linux until they run there (CI runs them on Ubuntu). Actual runtime evidence needs the
owner, because this session may not start another agent runtime. The probe is read-only and prints no process
identifier, argument or thread identifier:

1. In one Codex runtime, open two threads on this repository (any checkout; nothing is written).
2. In each thread, run both, as ordinary commands:
   `python3 evals/development-coordination/runtime_probe.py ~/.agents/skills/development-coordination/scripts/coordination.py`
   (the installed revision) and `python3 evals/development-coordination/runtime_probe.py` (this branch).
3. Once with a long-running command left open in the other thread (a pseudo-terminal of its own), once without.
4. Do the same from two Claude Code sessions, as the control.

Expected, and what each result would show: with the installed revision, both Codex threads print the **same**
`holder_digest` when nothing else is open (one identity for two sessions), and none with a refusal when the other
thread's command is open; this branch prints `unsupported-runtime-topology` in every Codex run, and two **different**
digests for the two Claude Code sessions. Paste the two JSON outputs per run into the issue.

## Qualification

At `fix/83-coordination-session-identity`; exact revision, CI and resource figures in the pull request. What each
row's evidence is: **S** synthetic topology with real processes (`shared_host_self_test`), **E** an existing self-test
case kept unchanged, **O** observed on this machine, **P** needs the owner's [probe](#runtime-qualification).

| Matrix row | Evidence | Result |
|---|---|---|
| Independent Claude Code sessions | S (per-session hosts, case 4), O (this session's holder is its own process), P | distinct identities |
| Independent Codex sessions | S (cases 1-3, 7, 8d), P | refused, `unsupported-runtime-topology`; never one identity for two threads |
| Siblings sharing a parent; a shared ancestor | S (1-3), E (synthetic tables, a real shared ancestor) | refused; never impersonated (marked runtimes) |
| One session, several workers or pseudo-terminals | S (5) | stable across workers, its own pty and a relay; with a persistent terminal of its own open, refused on every path alike |
| Terminal multiplexers, IDEs, idle sibling terminals | E, S (1a, 2a) | unchanged |
| No existing claims; same agent label in different sessions | S (1, 7a; every fixture uses one label), E | as before |
| Resumed sessions, interrupted workers | E (adopt, `archive-stale --dead`), S (2f, every worker ends) | as before |
| Acquire, renew, verify, release, transfer and acceptance, adoption | S (5, 6, 8), E | as before; renew and release through a relay now succeed |
| Expired-held, PID reuse, start-time changes, incomplete visibility, malformed registries | S (2e), E | as before |
| Independent worktrees and branches, concurrent commits, pushes of different refs, stacked rebase | S (4) | proceed concurrently |
| Overlapping claims, writers, detached workers | E, S (3) | conflicts; a sibling thread's writer is now seen |
| Shared git metadata across worktrees | S (4b, 4d, 4e) | git's own protections only; branch claims not shared (limitation, phase 2) |
| A session cannot renew or release another's claim; a claim ID is no ownership | S (2, 5f, 6c, 8g), E | refused |
| Hooks and lifecycle agree | S (2c, 5g, 6d) | agree |
| A failed identity check is never a grant | S (1, 2, 8d), E | refused, with its cause |
| Destructive steps, uncommitted work of others | E | unchanged |
| Linux | CI (Ubuntu) runs the same self-test | see the pull request |
| Actual Codex and Claude Code runtimes | P | **not yet qualified** |

## Phase 2: proposed, not implemented

Both changes alter the claim format or the registry architecture, so the assignment reserves them to the owner.

**P2a. A claim bound to the runtime's thread.** Under a marker, the holder becomes the runtime process **and** the
thread: `holder.runtime = {"marker": "CODEX_THREAD_ID", "thread_sha256": SHA-256 of the marker, its value and the
runtime process's identity}`. Admission no longer counts terminals beneath the runtime process (they belong to its
threads, now told apart), and treats claims held by that process for another thread as another session's. Ownership
adds equality of the digest; a claim held by the runtime process without one (an earlier revision's grant) stays
nobody's. The activity check would exclude only the command's own chain and the runtime process itself, so the
thread's own background workers count as others' (conservative), unless reading each process's environment is
accepted as evidence. Claims become version 3, so that an earlier revision, which would ignore the digest and let
every thread match, fails closed on them instead (one revision per project, as now). `operational/formats.json`,
`agent-handoff` and their copies follow. Trust: the thread ID is runtime-provided and scoped to the thread's
commands, never a secret, never printed or stored except as the digest, and grants nothing outside the verified
runtime process; a session that exports another thread's ID deliberately is outside the trust boundary, like one
that edits the registry. **Decision needed:** whether a runtime-provided thread identifier bound to the verified
runtime process is acceptable evidence of a session.

**P2b. Branch claims seen across worktrees.** Claims on a branch, and a new repository-wide scope for operations on
git's common metadata (`gc`, `worktree prune`, remote configuration), would live in one registry shared by every
worktree of a repository, under one lock: the main worktree's `.agent-state/`, found with `git rev-parse
--git-common-dir`, so nothing is written into `.git`. Checkout, paths and resource claims stay per worktree, so
unrelated work in separate worktrees is never serialized. The gate and `acquire` consult that registry for branch
and repository scopes. **Decision needed:** a shared registry across worktrees.

## Resource use

Ceilings: 60 cumulative CPU minutes, 100 MB peak incremental project storage. Locally, measured with `/usr/bin/time` under the storage guard: about 9.5 CPU minutes, mostly full self-tests (about 70 CPU seconds each) and one full validation (346 CPU seconds); fixture processes the timer does not capture add at most a few minutes. Separately, five CI runs of `validate-skills` and `security` on GitHub's Ubuntu runners (unmetered locally; existing workflows, unchanged). Project storage grew by 0.000 GB in every guarded run.

## Known limitations

- **A runtime that serves several sessions from one process without a marker** is still recognized only by A2,
  instantaneously, and may be admitted when nothing else is open beneath it. Codex is the only such runtime known
  here, and it has a marker.
- **A session whose own runtime keeps several pseudo-terminals open beneath one process** looks exactly like a host
  of several sessions: it fails closed, consistently on every path, until a per-session identity exists.
- **A command started without a thread ID carries no marker** (the source injects it "when a thread id is
  provided"): such a command falls back to the instantaneous test.
- **The marker is inherited, and only commands carry it.** Anything a Codex thread starts (a nested Claude Code
  session, a terminal) carries it and is refused the same way. A process the runtime starts outside a thread's
  commands (a hook of the runtime's own) may lack it: there a claim an earlier revision granted to the runtime
  process can still pass as the caller's own while nothing else is open beneath it. New claims can no longer be
  granted to that process.
- **Worktrees have separate registries.** Branch claims are not seen across worktrees, so two worktrees' sessions can
  both claim, or push, the same branch; git still refuses to check out a branch in two worktrees and rejects a
  non-fast-forward push.
- The trust boundary is unchanged: a process that removes the marker or forges the registry is outside it.
