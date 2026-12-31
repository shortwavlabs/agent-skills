# 13. Coordination: session identity under shared runtime hosts (issue 83)

Part of [RFC 0001: Operational Skills](README.md). Status: **in review** (revisions 34 and 35: phase 2a). Remediation of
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
- [Phase 2a: runtime-bound session identity](#phase-2a-runtime-bound-session-identity)
- [Phase 2b: a repository registry shared across worktrees (contract, not implemented)](#phase-2b-a-repository-registry-shared-across-worktrees-contract-not-implemented)
- [Owner-operated qualification procedure](#owner-operated-qualification-procedure)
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
added. Two existing tests changed with the format contract, recorded here: the output allowlist of the adoption
test admits the new boolean `thread_bound` (and now also asserts that no `runtime` or `digest` is printed), and
`operational_records.py` treats version 3 as valid (with a thread identity) and version 4 as the unknown version.
Cases 9s-9u were added after review, before their implementation (9s failed until the runtime-host test was
narrowed). Owner decision 2 **supersedes** cases 1a and 1b (a thread is now granted a claim bound to it, version 3) and 8d (its transfer request is recorded); 2a, 2b and 2d stay refused, with cause `not-holder` (a legacy claim of the runtime process belongs to no thread). Case 9, with a Codex-like runtime host serving threads a, b and c:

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

The fixtures are synthetic process topologies built from real processes: not a Codex or Claude Code run. Actual
runtime qualification is the owner's, by the [procedure](#owner-operated-qualification-procedure) below, with
`evals/development-coordination/runtime_probe.py` (probe version 2). The probe prints booleans, depths, cause codes
from a fixed list, and tags: HMAC-SHA256 under a random salt kept only on the machine
(`~/.local/state/agent-skills-probe/salt`, mode 0600), 12 hex digits. `anchor_tag` names the nearest long-lived
process, `thread_tag` the thread ID, `holder_tag` the identity the tool would record. Equal tags mean the same on that
machine; nothing can be recovered from them without the salt. It prints no tool path, process ID, argument,
environment value or free-text reason (the first probe did print a path and reasons, and was never run by the owner).

## Qualification

At `fix/83-coordination-session-identity`; exact revision, CI and resource figures in the pull request. What each
row's evidence is: **S** synthetic topology with real processes (`shared_host_self_test`), **E** an existing self-test
case kept unchanged, **O** observed on this machine, **P** needs the owner's [probe](#runtime-qualification).

| Matrix row | Evidence | Result |
|---|---|---|
| Independent Claude Code sessions | S (per-session hosts, case 4), O (this session's holder is its own process), P | distinct identities |
| Independent Codex sessions | S (cases 1, 9a-e, 9g), P | phase 2a: distinct thread-bound holders beneath one runtime; wrong-thread renew, release, transfer and hooks refused |
| Siblings sharing a parent; a shared ancestor | S (1-3), E (synthetic tables, a real shared ancestor) | refused; never impersonated (marked runtimes) |
| One session, several workers or pseudo-terminals | S (5, 9d) | stable across workers and its own pty; a relay is refused (owner decision 1); a thread stays stable beside other terminals; a process-based session with a persistent terminal of its own open fails closed |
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
| Stripped, malformed, inherited and stale markers; restart; PID reuse; legacy and format compatibility; nested agents; sibling writers; idle Ghostty-like terminal | S (9f, 9h-r) | fail closed, or as named |
| Actual Codex and Claude Code runtimes | P | **not yet qualified** |

## Phase 2a: runtime-bound session identity

Owner decisions of 2026-12-31: (1) the descendant relaxation of the phase 1 candidate is **rejected**; (2) runtime-bound
logical session identity is **approved** as the direction, subject to the verification below; (3) a repository-level
registry (P2b) is approved in principle, **design only**; (4) actual Codex and Claude Code qualification remains
mandatory; (5) GPC2 stays suspended and issue 83 open. The phase 1 sections above describe `6d17145`; where they say
that a Codex thread cannot hold a claim, or that one ownership test serves every path, this section supersedes them.

### The runtime contract, and how far it is verified

Codex `rust-v0.179.0` (tag `d870139`), read through the GitHub API, file by file:

| Question | Evidence | Status |
|---|---|---|
| Model commands (unified exec) carry the thread | `core/src/unified_exec/process_manager.rs`: the environment is the runtime's own (`create_env(policy, None)`), then `CODEX_THREAD_ID` is **overwritten** with the session's thread, and `CODEX_SESSION_ID` (the root session) and `CODEX_TOOL_CALL_ID` are added | read |
| Exec-server launches | `exec-server/src/local_process.rs`: with request metadata, the thread is set, or removed when the metadata has none; without metadata the environment passes as given | read |
| User shell commands | `core/src/tasks/user_shell.rs`: `create_env(policy, Some(thread_id))` | read |
| Commands with no thread | `app-server/.../command_exec_processor.rs` (the app-server's command API) builds the environment with no thread: an inherited `CODEX_THREAD_ID` survives there | read |
| MCP servers | `rmcp-client` clears the environment, then applies `create_env_for_mcp_server`, whose contents were not read | partly read |
| `core/src/tools/runtimes/mod.rs` (other tool runtimes) | Not read | **unread** |
| Codex's own hooks | `hooks/src/engine/command_runner.rs`: cleared environment, then a replayed session snapshot (whether it holds a thread ID was not established) | read, partly |
| Subagents | `core/src/thread_spawn.rs`: a spawned agent has its own thread ID and the same root session | read |
| Distinct between threads; stable across a thread's commands | Thread IDs are per thread (UUIDs) and inserted on every unified-exec command | read; **runtime unverified** |
| Propagation into ordinary subprocesses and git hooks | Ordinary process inheritance; the fixtures verify it for git hooks | synthetic |
| Resumption | A resumed thread keeps its ID (thread state is keyed by it) | inferred |
| Runtime restart | A new runtime process, so a new PID and start time | inferred, and so the digest changes by design |
| Which process is the nearest long-lived ancestor of a command (app-server, a separate exec server, a persistent shell) | Not established | **needs the owner's probe** |

### Identity contract

- **Process-based** (Claude Code, a terminal): unchanged. The holder is the nearest long-lived non-wrapper ancestor
  that passes the boundary test; the claim stays version 2.
- **Thread-bound** (a command carrying `CODEX_THREAD_ID`): the holder is the nearest long-lived non-wrapper ancestor
  **that did not carry the same thread ID itself**, its environment read exactly (`/proc/PID/environ`;
  `sysctl KERN_PROCARGS2` on macOS, which separates arguments from environment; `ps -E` does not, and was shown to
  match a command's own text). The claim records that runtime process (host, boot, PID, start time) and
  `runtime = {"marker", "digest"}`, version 3. Terminals beneath the runtime do not count against it.
- **Fails closed**: a malformed or empty thread ID, the runtime's session or tool-call marker without a thread ID, or
  an unmarked command beneath a process that positively runs thread-marked commands (`missing-runtime-identity`); the
  nearest process carrying the same ID (`inherited-runtime-marker`: a nested agent, a relay, a stale ID the runtime
  inherited); an unreadable environment, age or start time (`missing-process-evidence`).
- **The digest** is SHA-256 over `json.dumps([domain, marker, host, boot, pid, start])`, a NUL, then the thread ID;
  the JSON prefix is self-delimiting and the domain `agent-skills.development-coordination.runtime-session.v3` separates
  it from any other use. **It establishes** that the claim was taken by a command that presented this thread ID while
  running directly under this runtime process instance, so that two threads of one runtime, and one thread under a
  restarted runtime, are different holders. **It does not establish** that the thread ID was not copied: it is no
  secret (Codex keeps it in its session files), and a same-user process that sets it, or runs under the runtime with a
  copied ID, passes. Thread IDs look like UUIDs (in upstream test fixtures; how they are generated was not read), so the stored digest is not expected to reveal them; it is never printed.

### Authority

One resolution, two authorities ([protocol](../../skills/development-coordination/references/protocol.md#holder-identity)).
**Holder authority** (renew, release, transfer, accept, `check --claim`, own claims in disruptive and commit checks)
needs the exact holder identity; relays and agents started beneath the holder are refused (cases 5c, 5h, 6h, 8h, 9f,
9h). **Delegated authority** (gate, hooks, agent gate) lets the holder's own git commands through. Its limit, which the
process tree cannot remove: an agent started inside a session without a claim of its own, or inside a thread
inheriting its marker (9h, pinned), passes the gate on that session's behalf, though it cannot renew, release or
transfer. **Proposed, not implemented (needs the owner):** a bounded delegation, `transfer`-like: the holder issues
`delegate --id I --to R --ttl M` for a request R a nested agent made, recording the delegate's identity in the claim
with a lapse time and commit-only scope; the gate would then refuse undelegated nested agents, at the cost of a
nearest-process test in the hooks that git's own process complicates. It belongs to the operational governance
review before any implementation.

### Activity attribution

The runtime's tree is never excluded as a whole. For a thread-bound caller, only processes whose exact environment
carries its thread ID are its own (9k): its own writer does not block it, another thread's writer conflicts (3, 9k),
an unreadable process is judged like any other, and an idle terminal outside the runtime (a Ghostty tab) is present,
no conflict (9n). Positive evidence only includes a process; it never excludes one on absence.

### Claim format, compatibility and migration

| Reader | Version 2 claim | Version 3 claim |
|---|---|---|
| Earlier revisions (`ebdece4`, `6d17145`) | as before | registry uninspectable: every operation unknown (fails closed); an earlier revision **would** ignore a runtime identity in a version 2 claim, which is why one is invalid (9r) |
| This revision | as before; a runtime identity in it makes the registry uninspectable | read; holder authority needs the digest |

Process-based claims keep their meaning and version. Nothing migrates a claim into version 3: a legacy claim the
runtime process holds records no thread, so it belongs to none (9m) and clears when that process ends or by the
owner. `migrate` still upgrades only version 1. Rollback to an earlier revision leaves version 3 claims unreadable to
it (fail closed), never less restrictive; to roll back cleanly, release thread claims first. Mixed revisions in one
checkout fail closed the same way. **Runtime death** ends every thread claim's holder (dead: the ordinary recovery,
9q); a **thread's end** while the runtime runs cannot be observed, so its claim stays held until released, expired
and decided by the owner, or the runtime ends; expiry alone never releases it. No automatic force-release exists.

Format consumers reviewed: `coordination.py` (validation, publication, output allowlist), `operational/formats.json`
and its four generated copies (claim version 3, `runtime-identity`, optional on holders and requests),
`scripts/operational_records.py` and its four copies (self-test: version 3 valid, version 4 refused),
`agent-handoff/scripts/handoff.py` (its claim note says when a holder is thread-bound; it reads no digest).

### Security assessment

- No raw thread ID is stored or printed; output shows `thread_bound` only (allowlist test). The probe prints tags under
  a private local salt, no PIDs, paths or free text.
- Exact environment reads are used only to positively include (own processes) or to refuse (an inherited marker, a
  runtime running marked commands); unreadable never grants.
- A thread-bound identity cannot be smuggled into a version 2 claim (refused), and a version 3 registry is refused by
  earlier readers.
- Within the cooperative trust boundary only: a same-user process can set `CODEX_THREAD_ID` itself (even in a
  process-based session, which then gets a thread-bound identity under its own process), copy another thread's ID, or
  edit the registry. None of that is defended against, as before.
- **Residual, for the owner to decide:** a command without any Codex marker started directly by the runtime (its
  command API, an MCP server's child) while none of its thread commands runs is indistinguishable from one session's
  process without consulting executable names, which the protocol forbids. Options: accept it as documented; allow a
  narrowly scoped check of the runtime's executable; or require such clients to set the session marker.

## Phase 2b: a repository registry shared across worktrees (contract, not implemented)

- **Identity.** The repository is `git rev-parse --path-format=absolute --git-common-dir`, resolved (symlinks and
  aliases followed, case-folded on case-insensitive filesystems). Every worktree of it, linked or main, bare or not,
  agrees on that path.
- **Location.** `<common-dir>/agent-state/` would be the first write into `.git`; the alternative, the main worktree's
  `.agent-state/`, fails when the main worktree is absent, relocated or bare. Proposed: `<common-dir>/agent-state/`,
  created with the same checks (real directories, private credentials), ignored by construction since git never
  tracks its own directory. The owner decides whether writing there is acceptable.
- **Scopes.** Branch claims and a new `repository` scope (gc, `worktree prune`, remote and config changes, packed refs)
  live there; checkout, paths and resource claims stay per worktree, so independent worktrees never serialize.
- **Overlap across registries.** A checkout claim in a worktree overlaps a branch claim only for the branch that
  worktree has checked out, read from git, not from the claim; a repository claim overlaps every branch claim and every
  worktree's checkout claim that would run a ref-changing operation.
- **Locking.** One fixed order: the repository lock, then the worktree lock, never the reverse; operations that need
  one registry take only it. Both are flock'd, bounded, released with their descriptors.
- **Older clients.** Moving branch claims out of `.agent-state/` would let an older client acquire a branch claim
  locally while a newer one holds it in the repository registry. So every worktree registry that a newer revision
  touches gets a **sentinel claim** (version 4, refused by every earlier reader), keeping older clients fail-closed in
  that checkout; newer clients read both registries during migration and refuse duplicates.
- **Migration.** Under both locks, each local branch claim moves to the repository registry with its holder and
  history unchanged, or stays and blocks if a conflicting one exists there; nothing is reassigned. Rollback: release
  repository claims first; the sentinel remains until removed by the owner, so an older client never silently ignores
  them.

## Owner-operated qualification procedure

Nothing here starts an agent runtime; the owner does. The probe is read-only and prints no identifier
([runtime qualification](#runtime-qualification) explains the tags). In this repository, on this branch:

1. **Codex, one runtime.** Open thread A and thread B. In each, run twice, as ordinary commands:
   `python3 evals/development-coordination/runtime_probe.py`. Then in A, start a long-running command (`sleep 600`) and
   run the probe from B again.
2. **Persistent worker.** In A, run the probe once more after A has run several other commands.
3. **Subagent.** Ask A to spawn a subagent that runs the probe.
4. **Restart.** Quit and reopen the Codex app; resume A; run the probe.
5. **Claude Code.** Two sessions, one probe each; one session runs it twice.
6. **Ghostty.** Run the probe in a Ghostty tab, with Codex open.
7. **Through git.** In thread A: `git -c alias.probe='!python3 evals/development-coordination/runtime_probe.py' probe`:
   `markers.CODEX_THREAD_ID` must be true and `thread_tag` equal to A's (propagation into git's children, as hooks are).
8. Paste the outputs (they hold no identifiers) into issue 83. The probe writes one file, a random salt in your home
   folder (`~/.local/state/agent-skills-probe/salt`); delete it afterwards.

Expected: A's two runs share `anchor_tag`, `thread_tag` and `holder_tag`, with `thread_bound: true`; A and B share
`anchor_tag` but differ in `thread_tag` and `holder_tag`; the subagent differs from A in `thread_tag`; after the restart
A keeps `thread_tag` and changes `anchor_tag` and `holder_tag`; the Claude Code sessions differ in `holder_tag` and are
not thread-bound; Ghostty resolves to its own shell. Any `anchor_depth` that changes within one thread, or a `cause`, is
a finding that stops qualification.

## Resource use

Phase 1 (ceiling 60 CPU minutes, 100 MB): about 12 CPU minutes measured locally with `/usr/bin/time` under the storage guard, plus fixture processes the timer does not capture (a few minutes at most), and seven CI runs. Phase 2a (a separate 60 CPU minutes, 100 MB): figures in the pull request. Project storage grew by 0.000 GB in every guarded run; fixtures live in temporary directories removed at the end.

## Known limitations

Of the phase 2a candidate (the phase 1 list it replaces is in the pull request's history):

- **Not run on a real runtime.** Thread-bound granting rests on the pinned source and synthetic fixtures. If a Codex
  command's nearest long-lived ancestor carries the marker itself, or its environment cannot be read (as this
  machine's `claude` process could not), every Codex command is refused: fail closed, but no claims. The owner's probe
  decides it; **do not install before its results.**
- **Unmarked commands of a runtime** (its command API, an MCP server's child) are refused while the runtime holds a
  thread's claim or runs thread commands; otherwise they get a process-based claim for the runtime process (9t,
  pinned). This does not fully meet the owner's requirement that a known shared-host runtime fail closed without its
  marker; closing it needs the executable's name, which the protocol forbids ([options](#security-assessment)).
- **Nested agents and the gate.** An agent started inside a session without a claim of its own, or inside a thread
  inheriting its marker, passes the hooks on that session's behalf (9h, pinned), though it cannot renew, release or
  transfer. A bounded delegation is proposed, not implemented.
- **The runtime process is excluded from activity checks** as an ancestor of every thread's command, so a write it
  makes in-process for another thread is not seen; writes by its child processes are.
- **A thread that ends while its runtime runs** keeps its claim held, expired-held after expiry, until the owner decides
  or the runtime ends.
- **The shared format validator** (`operational_records.py`) cannot express that a runtime identity is invalid in a
  version 1 or 2 claim; `coordination.py`, which reads the registry, refuses it.
- **A process-based session with several terminals of its own open** beneath its process fails closed (5f).
- **Worktrees have separate registries** until P2b; git still refuses a branch checked out twice and a
  non-fast-forward push.
- The trust boundary is unchanged: a same-user process that sets or copies a thread ID, or edits the registry, is
  outside it.
