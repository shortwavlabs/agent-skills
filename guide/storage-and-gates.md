# Storage budgets and mutation gates

What the storage and coordination revision added, how to adopt it, what it replaced, and what it still cannot
prevent. The procedures are in the skills; this page is the overview and the migration guide.

## What there is

| Tool | Does | Source |
|---|---|---|
| `storage_guard.py` (`resource-budgeting`) | Default storage budgets for every project; preflight; a runner that watches a command, stops it at the budget and fails it when the end is over; session scratch; cleanup of classified disposable artifacts; a scan for build trees, worktrees and stray unique files; shared-cache totals | [The storage guard](../skills/resource-budgeting/references/guard.md) |
| `coordination.py guard`, `gate`, `hook`, `install-hooks` (`development-coordination`) | Runs a command only when the check passes, so a failed check cannot be chained past; git hooks that refuse commits, ref updates and pushes under another session's claim | [Gates](../skills/development-coordination/references/gates.md) |
| `agent_gate.py` (`development-coordination`) | One `PreToolUse` handler for Claude Code and Codex: refuses bypass flags and mutations under another session's claim, judged by the branches and checkouts the command names, and sends builds it recognizes to the storage monitor | [Gates](../skills/development-coordination/references/gates.md#the-agent-command-gate) |

Guidance that changed with them: [development profiles](../skills/resource-budgeting/references/profiles.md),
[build storage by framework](../skills/workspace-housekeeping/references/build-storage.md),
[project retirement](../skills/workspace-housekeeping/references/retirement.md), and
[research that keeps numbers, not waveforms](../skills/research-provenance/references/methodology.md).

## Default budgets

Decimal units. Each can be changed; a project's relaxation needs a committed justification and the owner's authorization of it.

| Resource | Default |
|---|---:|
| Minimum free space of the workstation | 3 TB |
| Web or desktop project | 5 GB |
| Audio plug-in, prototype, maintenance | 10 GB |
| Complex modular instrument | 20 GB |
| Circuit research | 50 GB |
| Temporary artifacts of one agent session | 5 GB |
| Shared dependency and build caches | 30 GB |

## Routine, and reserved for the owner

| Routine: an agent does it without asking | Reserved: needs the owner |
|---|---|
| Reading, building, testing, running the tools, inside the budget | Raising a budget or relaxing the minimum free space (a committed override, authorized with `storage_guard.py authorize`) |
| Committing and pushing the assigned branch through the gates; opening a draft pull request | Merging, publishing, releasing |
| Creating and cleaning the session's own scratch | Removing anything unclassified, unique, or kept as evidence (a deletion manifest) |
| Cleaning folders the committed, authorized `ops/storage.json` lists as disposable | Declaring a folder disposable (the same authorization) |
| Archiving claims whose holder is provably dead | Taking over a live session's claim; stopping another session's process |
| Evicting a shared cache with its own tool, within its budget | Installing hooks, changing agent settings or global instructions |

The shared rule is in [the operational core](../operational/core.md).

## Adopting it

Nothing here installs itself, and nothing was installed by the change that added it.

1. **Install the revised skills** as [getting started](getting-started.md) describes, one revision for every agent
   that shares a project.
2. **Per project, optionally:** commit `ops/storage.json` with the profile and the disposable folders
   ([format](../skills/resource-budgeting/references/guard.md#the-project-file)), and have the owner authorize it.
   Without it the `audio-plugin` defaults apply and nothing is classified disposable. A project whose `budget.py`
   limit is more generous than its profile needs the same step once: that limit no longer relaxes the guard.
3. **Per checkout, optionally:** `coordination.py install-hooks` writes the git hooks into that checkout's hooks
   folder. It keeps hooks that are already there and refuses when `core.hooksPath` is set.
4. **Per runtime, by the owner:** register `agent_gate.py` as a `PreToolUse` hook for the shell tool, in Claude Code's
   settings and in Codex's hooks file. Both snippets are in
   [gates](../skills/development-coordination/references/gates.md#the-agent-command-gate). An agent does not edit
   these files.
5. **Per machine, optionally, by the owner:** `storage.json` beside the trust policy, for different machine-wide
   values ([where](../skills/resource-budgeting/references/guard.md#budgets)).
6. **Instructions:** the `operational-skills` block of the [canonical instructions](../operational/instructions.md)
   (revision 2) names the two runners. `policy_audit.py` proposes the diff for each agent's file; the owner applies it.

Existing project records keep working: limits declared with `budget.py project limit` apply where they are stricter
(a more generous one needs the authorization of step 2), claims written
by earlier revisions are read, renewed and released, and oversized ones are compacted when next written.

## A reversible pilot

Before anything is installed for every session, try it in one project, with files that are deleted afterwards. The
owner runs these; an agent prepares them. The flags are from each runtime's own `--help` (Claude Code 2.1, Codex
0.173); neither was driven end to end, so the pilot is the first real test.

| Step | Do | Undo |
|---|---|---|
| Git hooks, one checkout | `coordination.py install-hooks` | `coordination.py uninstall-hooks` |
| Claude Code, one session | Put the [hook entry](../skills/development-coordination/references/gates.md#the-agent-command-gate) in a file outside the project, such as `/tmp/pilot-claude.json`, and start `claude --settings /tmp/pilot-claude.json` in the pilot project | End the session; delete the file. No settings file of the owner was changed |
| Codex, one project | Put the same entry in the pilot project's `.codex/hooks.json`, start Codex there, trust the project and review the hook when asked (`/hooks`) | Delete `.codex/hooks.json`. Where Codex keeps the project's trust was not confirmed here: withdraw it as Codex's own documentation says, if it should not stay trusted |
| Storage budget, one project | Nothing: the defaults apply. Optionally commit `ops/storage.json` and authorize it | Delete `.agent-state/storage/approvals.json`; revert the commit |
| Machine values | Skip for the pilot unless the defaults refuse everything (3 TB free, 30 GB caches) | Delete the machine file |

Codex's default sandbox writes only to the working folder and temporary folders. The storage monitor keeps the
machine's shared state in `~/.local/state/agent-operations/storage/`, and answers unknown when it cannot write
there, so every monitored build is refused until the owner makes that folder writable for the pilot. Git commits
in that sandbox fail for the same kind of reason, before any gate.

What to try: a commit alone; a build without and with `storage_guard.py run --`; a second session holding a claim;
`clean --session` on scratch with a source file in it. What the tools leave behind is `.agent-state/` in the pilot
project (ignored by git) and `~/.local/state/agent-operations/storage/`: both can be deleted when no session runs.

## What was removed or replaced

| Before | Now |
|---|---|
| "There are no defaults: the owner declares the limits", so an unconfigured project had no storage limit | Default budgets apply to every project |
| `check ... && command` written by hand as the recommended gate, which `\| head` or `;` silently defeated | `guard ... -- command`: the command is started by the check itself |
| No gate on commits, ref updates and pushes; the claim was honoured from memory | Git hooks and the agent gate refuse them under another session's claim |
| `check --accept-passive` | Removed: presence was already not a conflict, and the switch did nothing |
| A claim listed every pre-existing path, without bound | At most 400 entries, collapsed to parent folders; no claim over 64 KiB is written |
| A short-lived subshell could become a claim's holder | A holder younger than ten seconds is refused unless named explicitly |
| Adoption replaced the session token silently | No claim has a token: the holder's process identity is the authority (a claim ID only names a claim), and a transfer's secret stays in `.agent-state/credentials/`. Adoption records the dead session's uncommitted work as earlier changes |
| `acquire`, `transfer` and `accept` printed session and transfer tokens, and handoff records held them | Nothing prints, takes or stores a credential an agent could copy; `--session` and `--transfer-token` are retired; `migrate` (both tools) upgrades earlier claims and records |
| Any session that knew a claim ID could accept an open transfer offer | An offer is addressed to one requesting process (`transfer --to`); the claim ID, a request ID and the agent label grant nothing |
| Every scratch removal needed the owner's words | Still so for `budget.py`'s registered run scratch; the session's own scratch and authorized disposable folders are cleaned without asking, under checks nothing switches off |
| "Nothing is cleaned automatically", every cleanup by manifest | Classified disposable artifacts are cleaned by the guard; everything else still by manifest |
| Superseded golden audio kept indefinitely; a raw waveform per simulated case | The manifest and statistics are the record; measurements are kept, raw output is session scratch |
| One research protocol for every project | Six profiles; the lighter ones drop the registers and manifests, never the tests |

## What it still cannot prevent

These are cooperative tools for agents that mean to follow them. They are not a sandbox.

- **Storage.** Only a command started through `storage_guard.py run` is watched and stopped. The agent gate sends
  common build commands on a command line there; a build inside a script, a Makefile target, an IDE or another
  program is not seen until the next check. Polling can be overshot by a burst: the final measurement then fails
  the command, it does not undo the write. Nothing here is a filesystem quota. An owner's authorization is a
  cooperative, auditable record of a quotation, not authenticated permission. Where the machine's shared state or a
  cache cannot be read, the answer is unknown and builds do not start: a sandbox without access to the home folder
  needs that access, not a workaround.
- **Git hooks.** `--no-verify` skips `pre-commit` and `pre-push`; the `reference-transaction` hook still refuses
  local ref updates, but not a push, whose refs change on the remote. `-c core.hooksPath=` and editing or deleting
  the hook files disable all of them. Git rewrites the working tree before it updates a ref, so a refused
  `reset --hard`, `checkout` or `stash` has already changed files: hooks protect refs, not files. Operations that
  touch no ref (`git clean`, `git checkout -- path`, plain `rm`) pass every hook.
- **The agent gate** reads a command line as text. It refuses the bypass flags it knows, and misses what is hidden
  in a script, an alias, a variable, `eval` or another tool. It runs only where the owner installed it, and only
  for the shell tool: file-editing tools are not gated.
- **Claims** are advisory. A process that never asks is seen only by the activity check.
- **Hook contracts** for both runtimes were read from their documentation and exercised with the documented
  payloads in the self-test. Neither runtime has run the hook end to end. On 2026-12-08 it was tried from temporary project-level files only: Claude Code's command line was not signed in, and Codex 0.173 ignores an untrusted project's hooks file (the commands ran ungated) until the owner trusts it. So the first use after the owner installs each entry is the test of the entry itself, and an entry that is not trusted gates nothing.
- **Windows** is unsupported.

What does hold against those: the host's branch protection, the runtime's own permission system, and the operating
system.
