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
| Observed, this machine (macOS, 2026-12-30) | The installed `development-coordination` is identical, file for file, to the baseline `ebdece4`. The Codex desktop runtime runs as `codex app-server` (started by launchd) with a second `codex app-server --listen ...` beneath it and its MCP servers as children: **no process per thread**. Codex CLI 0.179.0 is installed. Claude Code (desktop) runs **one `claude` process per session**, each command a `zsh -c` child with no terminal |
| Observed, Codex source (`openai/codex`) | `codex-rs/core/src/exec_env.rs` injects `CODEX_THREAD_ID` into the environment of every command a thread runs; `unified_exec/process_manager.rs` and the exec server strip an inherited value before setting their own. Every Codex runtime (app-server, TUI, `exec`) can run several threads, subagents included, in one process |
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

**A1 is false for Codex.** A Codex runtime is one process that runs every thread's commands as its direct children,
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
  `renew` already was; renew and release through a relay process now succeed.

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
| 5a-e | One session, successive workers: plain, own pty, behind a relay; `check --claim`; gate | granted, renewed, renewed, idle, pass | **5c refused** (the relay taken as a different session) |
| 5f, 5g | The same session with a persistent terminal of its own open beneath its process | renew refused `ambiguous-session-identity`, gate refuses: consistent | renew unknown, **gate pass** |
| 5h | Release through a relay | released | **refused** |
| 6a-g | An agent started inside a session, holding its own claim: cannot release the outer claim, and its gate agrees | refused; refuse | refused; **pass** |
| 7a-c | A Codex thread commits where nobody holds a claim; another session's claim stops it | committed; refused | as expected |

The existing self-test keeps every earlier case: wrong-owner renew and release by claim ID, transfer requests,
addressing and acceptance, dead-holder adoption, PID reuse and start-time changes, incomplete visibility, malformed
registries, destructive steps, preserved uncommitted work.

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

## Known limitations

- **A runtime that serves several sessions from one process without a marker** is still recognized only by A2,
  instantaneously, and may be admitted when nothing else is open beneath it. Codex is the only such runtime known
  here, and it has a marker.
- **A session whose own runtime keeps several pseudo-terminals open beneath one process** looks exactly like a host
  of several sessions: it fails closed, consistently on every path, until a per-session identity exists.
- **The marker is inherited.** Anything a Codex thread starts (a nested Claude Code session, a terminal) carries it
  and is refused the same way.
- **Worktrees have separate registries.** Branch claims are not seen across worktrees, so two worktrees' sessions can
  both claim, or push, the same branch; git still refuses to check out a branch in two worktrees and rejects a
  non-fast-forward push.
- The trust boundary is unchanged: a process that removes the marker or forges the registry is outside it.
