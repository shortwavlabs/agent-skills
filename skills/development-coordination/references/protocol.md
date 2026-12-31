# Claim protocol

## Contents
- [Registry layout](#registry-layout)
- [Claim record](#claim-record)
- [Holder identity](#holder-identity)
- [Holder states and claim lifetime](#holder-states-and-claim-lifetime)
- [Acquisition](#acquisition)
- [Ownership lifecycle](#ownership-lifecycle)
- [Trust boundary](#trust-boundary)
- [Migration from version 1 claims](#migration-from-version-1-claims)
- [Overlap rules](#overlap-rules)
- [When the registry cannot be trusted](#when-the-registry-cannot-be-trusted)
- [What the lock guarantees](#what-the-lock-guarantees)

## Registry layout

```text
<checkout>/.agent-state/
  .gitignore        "*": the directory ignores itself; no write to .git and no tracked-file change is needed
  claims.lock       the registry lock; created once, never deleted or replaced
  claims/<id>.json  active claims, each published atomically
  claims/stale/     claims archived because they expired and their holder is dead; kept for review
  claims/.tmp-*     an interrupted publication; ignored by readers, reported by `status`
  claims/.DS_Store  if Finder wrote one: reported by `status` and `check`, ignored, never deleted
  credentials/      mode 0700: one file per open transfer offer, <id>.transfer (mode 0600), read only by the tool
```

The registry is per checkout. Every directory must be a real directory inside the checkout (no symlinks), and git
must ignore it: the tool refuses a registry git would track rather than risk committing coordination records.
`.agent-state/` may also hold handoff records (`agent-handoff`): ignored is not disposable, so never run `git clean -x`
in a checkout that may hold them.

## Claim record

The format is `claim` version 2 (RFC 0001, document 05). The tool writes it; you do not.

```json
{
  "kind": "claim",
  "version": 2,
  "id": "20261127T184000Z-7f3a1c2b",
  "holder": { "agent": "claude-code", "host": "<host name>", "pid": 41237,
              "process_start": "lstart:Fri Nov 27 18:02:11 2026", "boot": "bsd:1764200000" },
  "scope": { "type": "checkout", "value": "." },
  "mode": "exclusive",
  "intent": "Refactor the parser",
  "created": "2026-11-27T18:40:00Z",
  "expires": "2026-11-27T20:40:00Z"
}
```

`preexisting` lists the uncommitted paths present when the claim was taken. **The record is bounded:** beyond 400
entries the deepest paths are replaced by their directory, which then stands for everything beneath it (`.` for the
whole checkout), so it only ever covers more than was there. A path under such a directory counts as an earlier change
until it is declared with `--own-preexisting`. No claim larger than 64 KiB is written; a larger one written by an
earlier revision is still read, and shrinks at its next renewal. An earlier revision reads a directory entry as one
path and misses what lies beneath it: use one revision per project.

Two optional fields record ownership changes. `transfer` is a pending offer: the SHA-256 of its secret (the secret
itself is in `credentials/`, never in the claim or in any output), when it was offered and when it lapses, the request
it is addressed to (`recipient`, absent until the holder addresses it), and the open requests (`requests`: at most 8,
each a request ID such as `r-1a2b3c4d`, when it was made, a self-declared agent label and the requesting process's
host, boot, PID and start time). `history`
lists each change of holder (`transferred` or `recovered`), when, and the public identities of the former and new
holders.

The record holds no credential. Version 1, written by an earlier revision, also had `holder.session`, a token that
revision printed; see [migration](#migration-from-version-1-claims). The tool refuses a version 2 record that has one.
Every output (`acquire`, `renew`, `accept`, `adopt`, `status`, conflicts) shows a claim through an allowlist of its
public fields: ID, scope, mode, intent, times, the record of earlier changes, the holders' public identities and, for
an offer, when it was made and lapses, the request it is addressed to and the open requests (ID, time, label, host,
PID). None of these is a credential.

**Version 3** is written exactly when the claim records a thread's identity (the holder's, or a transfer request's):
`holder.runtime = {"marker": "CODEX_THREAD_ID", "digest": "<64 hex>"}`, where the digest is SHA-256 over a
domain-separated JSON prefix (`agent-skills.development-coordination.runtime-session.v3`, the marker, host, boot,
runtime PID and start time), a NUL, then the thread ID. It binds the thread to that one runtime process: the same
thread under a restarted runtime is another identity, and two threads of one runtime are two. It is no secret and
authenticates nothing; the thread ID itself is never stored or printed, and output shows only `thread_bound`.
Process-based claims stay version 2. A thread identity in a version 1 or 2 claim, or a version 3 claim without one,
makes the registry uninspectable: an earlier revision, which reads versions 1 and 2 and would ignore the identity
(letting every thread of the runtime match), refuses a version 3 registry instead; a rolled-back tool never reads a
thread's claim as an older, less restrictive one. A runtime process that ends ends its threads' claims' holders
(dead, then the ordinary recovery); a thread that ends while its runtime runs cannot be seen, so its claim stays held
until it expires and the owner decides, or the runtime ends. Nothing is released automatically.

## Holder identity

- **The holder is the session's long-lived process**, not the command that ran the tool. The tool walks up its own
  ancestry and takes the nearest ancestor that is not a `sh -c`, `bash -lc`, `zsh -c` or `env` wrapper. Under Claude
  Code that is the session's own `claude` process.
- **A thread of a runtime that runs several sessions from one process is held as that thread.** Codex runs its
  threads' commands (subagents included) as children of one process and names each command's thread with
  `CODEX_THREAD_ID`. With that variable set, the holder is the nearest non-wrapper ancestor **provided it supplied the
  marker**: its own environment, read exactly (`/proc/PID/environ`, or `sysctl KERN_PROCARGS2` on macOS, never
  `ps`), must not carry the same thread ID (if it does, the marker was inherited: an agent or a relay started inside
  the thread, or a runtime holding a stale ID: `inherited-runtime-marker`), and unreadable is unknown. Terminals
  beneath that runtime belong to its threads and do not count against it. The claim records the runtime process and a
  digest of the thread ([claim record](#claim-record)), never the thread ID. A command carrying the runtime's other
  markers (`CODEX_SESSION_ID`, `CODEX_TOOL_CALL_ID`) without a thread ID, an empty or malformed one, or a command with
  no marker beneath a process that positively runs thread-marked commands, fails closed (`missing-runtime-identity`).
  A claim an earlier revision recorded for the runtime process itself belongs to no thread (below).
- **It must be a session boundary.** A candidate is rejected if a process beneath it has a controlling terminal other
  than its own and those of this session's own process chain (a terminal multiplexer, IDE or terminal application
  hosts several; an agent that runs each command in a fresh pty does not count against itself), or if a process
  beneath it holds another registered claim (a shell that started two agents). These tests use the process tree, terminals and the registry;
  no process name is consulted. If the nearest candidate is not a boundary, there is no holder: the tool does not
  climb further, because anything higher is broader still.
- **It must have been running for ten seconds.** A `timeout`, a `make`, a script or a backgrounded subshell between
  the session and the tool would otherwise become the holder and end at once, leaving a claim that looks abandoned
  and that nobody can renew. A younger candidate, or one whose age cannot be read, is refused: run the command
  directly from the session, wait a moment in a session that has just started, or name the process with
  `--holder-pid`, which is accepted at any age.
- **`--holder-pid`** overrides the choice, but only with this process or one of its ancestors, and only if it passes
  the same boundary test. A claim can never be made on behalf of an unrelated or shared process.
- **Process identity** is read by `scripts/process_identity.py`, a generated copy of `operational/process_identity.py`
  that `agent-handoff` shares, so both skills judge a process the same way.
- **Process start time** defends against PID reuse: `/proc/<pid>/stat` on Linux, `ps -o lstart=` (C locale, UTC)
  elsewhere. A holder is alive only if its PID exists **and** its start time matches.
- **Boot identity** (`/proc/sys/kernel/random/boot_id`, or `kern.boottime`) shows that a same-host holder predates a
  reboot, and therefore cannot be running.
- **Fail closed.** If no holder can be established, `acquire` reports unknown instead of writing a claim that could
  never be verified, renewed or released, with one cause: `missing-runtime-identity` or `inherited-runtime-marker`
  (above), `ambiguous-session-identity` (the candidate hosts another terminal or another session's claim holder),
  `short-lived-process`, or `missing-process-evidence` (an age or start time that cannot be read). A claim with
  `pid` and `process_start` null (written by another tool) is treated as unknown, never dead.
- **One identity, two authorities.** A claim ID is public: it names a claim in output, handoff records and PR text.
  Every check resolves the caller's identity the same way; what it may do depends on the operation:
  - **Holder authority** (`renew`, `release`, `transfer`, accepting an addressed offer, `check --claim` and the
    activity check's own claims, so every disruptive or commit check): the caller's own identity, resolved as above,
    must be exactly the recorded holder: process (PID, start time, host, boot) and, for a thread, its digest. A relay
    process (a script, `make`, `timeout`) or an agent started beneath the holder is not the holder: the process tree
    cannot tell one from the other, so neither is given the holder's authority.
  - **Delegated authority** (`gate`, the git hooks, the agent gate, where git sits between the session and the
    check): a claim counts as the caller's own when the recorded holder is an ancestor, no other claim's live holder
    lies between, and either the caller's thread ID gives the recorded digest with that runtime process, or the
    process-based holder still passes the boundary test, judged with the caller's chain. It lets a session's own git
    commands through; it never renews, releases or transfers. Its limit: an agent started inside the session without
    a claim of its own (under a runtime, inheriting the thread's marker) passes it too.

  With `--holder-pid` the named process must be the holder itself; it cannot name a thread's runtime. Naming the ID
  adds only what the [ownership lifecycle](#ownership-lifecycle) allows anyone in the checkout: requesting an open
  offer, which takes nothing, and recovering a claim whose holder provably died. See the [trust boundary](#trust-boundary).

Limitations remain: a shell that started two agents is recognised as shared only once the other agent holds a
claim; a runtime that serves several sessions from one process is recognised without its markers only while one of
its thread-marked commands runs beneath it (otherwise its unmarked commands, such as those of an API or an MCP server,
look like one session's); the thread binding shows only that the nearest long-lived process did not carry the thread
ID itself, so a command that sets one deliberately is outside the [trust boundary](#trust-boundary); a session whose runtime keeps several terminals of its own open beneath one process
looks like such a host and fails closed. Leave `--holder-pid` unset unless the automatic choice is wrong, and never
point it at a shell other sessions run in.

**A claim an earlier revision granted to a shared runtime process** (a Codex runtime admitted while nothing else was
open beneath it) records no thread, so no thread is its owner: renew, release and the gate refuse it for every
thread of that runtime, and other sessions see it held as before. It clears by the ordinary rules once that process
ends (quitting the runtime ends it): `archive-stale` when expired, `adopt` or `archive-stale --dead` before. While it
runs, only the owner may move the file to `claims/stale/` after expiry.

## Holder states and claim lifetime

| State | Established when | Effect on an overlapping request |
|---|---|---|
| live | Same host and boot; the PID exists with the recorded start time | Conflict |
| expired-held | Live, but past `expires` | Conflict: an expired claim is not abandoned while its holder runs |
| holder-dead-unexpired | The holder is provably dead, but the claim has not expired | Conflict until expiry |
| transfer-pending | The holder is not live, but its transfer offer has not lapsed | Conflict: the claim waits for its successor |
| stale | Expired **and** the holder is provably dead (PID gone, PID reused, or host rebooted) and no offer is open | Archived to `claims/stale/` under the lock; no conflict |
| unknown / expired-unknown | Another host, no recorded identity, or the process table cannot be read | Conflict; after expiry the owner may decide to move the file to `claims/stale/` by hand |

## Acquisition

1. Resolve the checkout root with git. Coordination must be available: `fcntl` exists, the filesystem is identified and
   local, and the tool does not run in an isolated PID namespace (a container). Otherwise: unknown.
2. Make sure the registry exists, is real directories and is ignored by git.
3. Determine the holder identity and validate it as a session boundary (outside the lock). None: unknown.
4. **Enter the critical section:** open `claims.lock` (no symlinks followed) and take `fcntl.flock(LOCK_EX | LOCK_NB)`,
   retried every 20 ms until the timeout (10 s by default). Timeout: "registry busy", status unknown.
5. Read every entry in `claims/`. Any malformed record, unexpected or hidden file (other than a regular `.DS_Store`),
   symlink or oversized file stops the acquisition with status unknown: nothing is granted.
6. Determine each holder's state; archive stale claims; collect every overlapping claim in an incompatible mode.
7. If there is any conflict, return it (status conflict) with each holder's state, reason, intent and expiry.
8. Otherwise write the new claim to a temporary file, flush it, rename it into place, flush the directory, and leave
   the critical section. The lock is held for milliseconds, never for the work.

The activity check treats a claim as this session's own only with holder authority (above); `--claim ID` additionally insists that this one claim is active and held by this session, and the check is
busy otherwise. For a disruptive check, the session's claim must also be exclusive, live and **cover** the checked
scope (see [activity check](activity-check.md#disruptive-and-destructive-checks)). `acquire` counts the session's own
overlapping claims as conflicts: renew a claim rather than acquire it again, or your own edits are recorded as
earlier changes.

## Ownership lifecycle

Every operation below runs inside the critical section. Ownership is holder authority ([holder
identity](#holder-identity)): the recorded identity (host, boot, PID, start time, and a thread's digest) is the caller's. A claim ID only selects the claim.

| Operation | Command | Who may | Effect |
|---|---|---|---|
| Renew | `renew --id I` | The current holder | New expiry |
| Release | `release --id I` | The current holder | Claim deleted, with any offer's credential |
| Offer a transfer | `transfer --id I [--ttl M]` | The current holder | An offer addressed to nobody: it only invites requests. A one-time secret is written to `credentials/I.transfer` and its digest to the claim; nothing secret is printed. The claim stays the holder's |
| Request a transfer | `accept --id I` against an unaddressed offer | A session other than the holder, while the offer is open and its holder lives | Records the caller's request: a public request ID and its verified process identity (exit 1, `requested`). Changes neither the offer's times nor the claim's, and takes nothing |
| Address the offer | `transfer --id I --to R [--ttl M]` | The current holder | A fresh offer, addressed to the process that made request R while it still runs. Any offer replaces the previous one and rotates its secret, so re-addressing, or offering again unaddressed, withdraws the earlier recipient's authority. Open requests carry over |
| Accept a transfer | `accept --id I` against an offer addressed to the caller | Only the addressed process, before the offer lapses | The tool checks the caller's identity against the recipient and the private secret against the claim's digest, then consumes the offer. One atomic replacement: the caller becomes holder, the offer, its requests and its secret are removed, `history` records `transferred` |
| Recover | `adopt --id I` | Any session, once the holder is provably dead, unless an offer addressed to a successor, or an earlier revision's offer, is still open | The caller becomes holder; an open offer the dead holder never addressed is removed with its requests and secret in the same locked update; what the dead session left uncommitted is added to the record of earlier changes; `history` records `recovered` |

- **A claim ID is not ownership.** `renew`, `release`, `transfer` and `--claim` refuse a caller whose identity is not
  the holder's, whatever ID it names; `accept` takes over nothing unless the open offer is addressed to the caller's
  process, and refuses when its secret is missing or does not match. The activity check reports another session's
  claim as someone else's, never as this session's.
- **How the intended successor gets authority, without a secret in its context.** The holder runs `transfer --id I`
  and writes the handoff record naming claim `I` (`handoff.py new --claim I`). The successor, given that handoff and
  started whenever it is, runs `accept --id I`, which records its request and prints a request ID. That ID reaches the
  holder's session the way the handoff reached the successor, through the owner (or the successor's report), and the
  holder runs `transfer --id I --to R`. The successor runs `accept --id I` again and takes over. What decides is the
  successor's process identity, which the tool resolves itself (`--holder-pid` names only the calling process or an
  ancestor): never the claim ID, the request ID or the `--agent` label, so a second session that knows all three still
  cannot accept. The secret in `credentials/` is read by the tool alone, so no credential appears in a command line,
  an output, a log, a transcript or a record. After the takeover the successor's process is the holder: it renews,
  checks and releases by the claim ID, and the former holder's process no longer can.
- **Single use, expiry and rotation.** An offer works once, for its recipient, before it lapses (`--ttl`, 30 minutes
  by default). Its secret is deleted when the offer is accepted, the claim is released or archived; every new offer,
  addressed or not, rotates it. A recipient that ends before accepting cannot be replaced by a later process with its
  PID: the start time differs. A takeover changes the holder identity, which is the only thing that authorizes
  anything afterwards. Requests are bounded: one per running session, at most 8, and a request from a process that
  has ended is dropped.
- **A transfer leaves no window.** The registry never shows the claim as released between holders, so a third agent
  cannot acquire in between. An addressed offer also protects the claim if the former holder dies before the
  recipient accepts: the recipient can still accept, and the claim is neither recovered by `adopt` nor archived as
  stale until the offer lapses.
- **The holder must address the offer.** A successor that has not started yet has no identity to bind an offer to,
  and an agent name is self-declared, so the binding waits for the successor's request, and only the holder makes it.
  If the holder ends before addressing its offer, nobody can accept it, so the offer no longer holds off recovery:
  `adopt` (any session, first come) takes the claim over at once, removing the offer, its requests and its secret in
  the same locked update and recording what the dead session left as earlier changes. Sessions that requested the
  offer can no longer accept it. `archive-stale --dead` still waits for the offer to lapse. Report the gap.
  A holder that hands over at a context limit should therefore stay until it has addressed the request, or say
  in the handoff record that recovery will be needed. `accept` is a deliberate takeover, never a way to get past a
  conflict: request only the handoff you were given.
- **Recovery never displaces a live or unknown holder.** A holder on another host, or one whose identity was never
  recorded, stays until it releases, its claim expires and the owner moves it, or the owner decides otherwise.
- A renewal that loses the race with a release finds no claim and reports `missing`: a released claim is never
  resurrected. `archive-stale` moves every stale claim to `claims/stale/`.
- **After an interrupted session,** `archive-stale --dead` also moves unexpired claims whose holder has provably died
  and that no successor was offered. It never touches a live or unknown holder, and loses no work: what the dead
  session left uncommitted is recorded as present before the next claim.

## Trust boundary

What this protects against: one cooperating agent renewing, releasing, recovering or accepting another's claim by
mistake or because it read a claim ID, a request ID or a handoff record somewhere, including an offer meant for
another successor; and a credential leaking through agent transcripts, tool logs,
command lines (visible in `ps`), handoff records or PR text, none of which ever holds one.

What it does not protect against: another process running as the same OS user. Such a process can read
`.agent-state/credentials/` exactly as the tool does, or edit the registry, for example to address an offer to
itself; it can also read the agents' files and transcripts, and act inside another process of that user. The
recipient check binds an offer to one process as this tool resolves it, which stops a cooperating session that runs
the tool normally, not one that forges the record. Separating agents that must not trust each other needs separate OS users or
machines, outside this skill. The tool checks that `credentials/` is a real directory owned by the user with no group
or other permissions, and that each credential file is a regular file, owned by the user, mode 0600, never followed
through a symlink; anything else is unknown and nothing is accepted. Claims are per checkout and per machine: a
claim ID copied to another machine or checkout names nothing there.

## Migration from version 1 claims

An earlier revision gave each claim a session token and printed it, and printed a transfer token for each offer. Both
may survive in transcripts, logs and older handoff records. This revision never accepts either:

- **Claims.** Version 1 claims stay readable and are honoured by holder identity, so a live holder keeps its claim and
  can renew, release and transfer it by ID. The token is never printed, compared or accepted; the next write drops
  it. `migrate` upgrades every active claim at once and lists the IDs it upgraded. Archived claims under
  `claims/stale/` are kept as they are for review.
- **Pending offers.** An offer made by the earlier revision has no secret in `credentials/`, and its token was
  printed, so it is never accepted. It still protects the claim until it lapses (`migrate` lists each with its lapse
  time). To replace it, the holder runs `transfer --id I` again: a fresh secret goes to `credentials/` and the old
  token is worthless. Nobody copies the old token into a new record or command. If the holder has died, the offer
  lapses and the claim is then recovered with `adopt` or archived.
- **Handoff records.** Run `handoff.py migrate` first (see `agent-handoff`), while the registry still knows the old
  tokens, then `coordination.py migrate`. The handoff migration keeps each original record privately under
  `history/` and replaces the current one with a copy whose Transfer header and known tokens are withdrawn.
- **Callers.** `--session` and `--transfer-token` are retired: either one fails with exit status 2 and a message that
  does not repeat its value. Scripts drop `--session T` (identity is automatic), use `--claim ID` with `check` and
  `guard`, and `accept --id ID` without a token. Use one revision of the operational skills per project: an earlier
  revision cannot read version 2 claims and reports them as unknown, which fails closed.

## Overlap rules

| | `checkout` | `branch` X | `paths` P | `resource` R |
|---|---|---|---|---|
| **`checkout`** | overlap | overlap | overlap | overlap |
| **`branch` Y** | overlap | if X = Y | no | no |
| **`paths` Q** | overlap | no | if any prefix of P is equal to, a parent of, or a child of a prefix of Q | if R's path is related to a prefix of Q |
| **`resource` S** | overlap | no | if S's path is related to a prefix of P | if R = S, or their paths are related |

- Exclusive conflicts with every overlapping claim; shared conflicts only with overlapping exclusive claims. Shared
  claims never authorize writes.
- Paths must be canonical, relative and inside the checkout (`..`, `./`, `//`, backslashes and absolute paths are
  rejected). Each glob's literal prefix (the part before the first `*`, `?` or `[`) is resolved, following symlinks, so
  aliases compare as the same path. On a case-insensitive filesystem, prefixes are compared case-folded and
  NFC-normalized.
- A prefix that resolves outside the checkout cannot be compared reliably and counts as a conflict.
- A branch claim is not a claim on the working tree: an agent holding `branch=X` still needs a checkout or paths claim
  to edit files.

## When the registry cannot be trusted

| Condition | Result |
|---|---|
| `.agent-state`, `claims/` or `claims/stale/` is a symlink, not a directory, or resolves outside the checkout | Unknown: unsafe registry location |
| git would track `.agent-state` | Unknown: refusing to use it |
| A malformed, symlinked, unexpected or hidden entry in `claims/` (a regular `.DS_Store` excepted), or one over 16 MiB | Unknown: registry cannot be inspected |
| The lock stays busy beyond the timeout | Unknown: try again later |
| `fcntl` is missing (Windows) or `flock` fails on this filesystem | Unknown: claims unavailable |
| The checkout is on a network filesystem, or its filesystem cannot be identified | Unknown: advisory claims are unreliable there |
| The tool runs in a Linux PID namespace other than the initial one (most containers) | Unknown: processes and holders outside it cannot be verified |
| This session's holder cannot be established as a long-lived session boundary | Unknown: no claim is written |

None of these is ever reported as a grant, as "no conflict" or as "idle". The read-only `check` reports the same
conditions as coordination being unavailable.

## What the lock guarantees

- **Guaranteed among cooperating agents on one machine and a local filesystem:** acquire, renew, release, transfer,
  recovery and archival never interleave, so two overlapping claims are never both granted. A crashed holder releases
  the lock with its file descriptor; only its claim remains, and it follows the lifetime rules above.
- **Not guaranteed:** anything about processes that do not use the tool; anything across machines; anything on a
  filesystem where advisory locks are not shared between clients.
