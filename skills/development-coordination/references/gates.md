# Gates: checks that run without being remembered

A rule that depends on an agent remembering it fails sooner or later. These three gates ask the coordination question
by themselves. Each is thin: it calls `coordination.py`, and adds no rule of its own.

## Contents
- [What each gate covers](#what-each-gate-covers)
- [The claims gate](#the-claims-gate)
- [Git hooks](#git-hooks)
- [The agent command gate](#the-agent-command-gate)
- [What still gets past](#what-still-gets-past)

## What each gate covers

| Gate | Runs when | Stops | Installed by |
|---|---|---|---|
| `guard ... -- COMMAND` | An agent runs a command through it | That command, when the full activity check is not idle | Nothing to install |
| Git hooks | git commits, merges, rebases, pushes or moves a branch, whoever asked | The ref update | `coordination.py install-hooks`, once per checkout |
| Agent command gate (`agent_gate.py`) | Claude Code or Codex is about to run a shell command | The command, before it starts | The owner, in the runtime's hook settings |

None of them needs a claim of your own, and a session working alone is never delayed.

## The claims gate

`coordination.py gate [--kind ref|destructive]` is the question the hooks and the agent gate ask. It reads the claims
and nothing else: no lock, no process scan. Exit 0 pass, 1 refuse, 2 unknown.

| Found | `ref` | `destructive` |
|---|---|---|
| No registry, or no claims | pass | pass |
| Your own claim (its holder is this process or an ancestor) | pass | pass |
| Another session's live claim on the checkout or on the current branch | refuse | refuse |
| Another session's claim on other paths, a resource or another branch | pass | refuse |
| A claim whose holder provably died | pass, with a note | refuse until `archive-stale --dead` |
| A holder that cannot be judged (another host, no identity), or an unreadable registry | unknown | unknown |

Unknown blocks like a refusal. The full `check` remains what decides a disruptive step: the gate is the fast floor
under it.

## Git hooks

```bash
python3 $C install-hooks        # pre-commit, pre-merge-commit, pre-rebase, pre-push, reference-transaction
```

It writes five small scripts into the checkout's own hooks folder, each calling this tool by its installed path. An
existing hook that is not this gate is kept and reported; a configured `core.hooksPath` is refused, and the owner adds
the one-line call to those hooks instead. Nothing is installed globally, and no checkout is touched until someone runs
the command in it.

- `reference-transaction` gates every update of `HEAD` or a branch: a commit, a soft reset, `update-ref`, a
  fast-forward, a branch rename. git does not skip it for `--no-verify`.
- Updates of other refs pass: fetches, remote-tracking refs, stashes, notes, `refs/backup/*`.
- While a rebase, merge, cherry-pick or revert is in progress it does not refuse: that operation was gated when it
  began, and stopping it half way would do more harm than letting it finish.
- **A hook protects refs, not files.** git rewrites the working tree before it updates the ref, so a refused
  `reset --hard`, branch switch or stash has already changed files (a refused stash keeps the work in its entry:
  `git stash pop`). Only `guard` and the agent command gate stop such a command before it starts.

## The agent command gate

`scripts/agent_gate.py` is one program for the `PreToolUse` hook of Claude Code and of Codex. Both pass the pending
shell command as JSON on standard input and accept the same refusal, so there is one implementation and two short
settings entries. It refuses commits and pushes under another session's claim, working-tree rewrites and recursive
deletions under any claim of another session, builds and installs that would pass a storage budget (through the
storage guard of `resource-budgeting`, when that skill is installed beside this one), and every bypass: `--no-verify`,
another hooks path, `git add -f`.

Claude Code, in the owner's `~/.claude/settings.json` or a project's `.claude/settings.json`:

```json
{ "hooks": { "PreToolUse": [ { "matcher": "Bash", "hooks": [
  { "type": "command", "command": "python3 \"$HOME/.claude/skills/development-coordination/scripts/agent_gate.py\"" } ] } ] } }
```

Codex, in `~/.codex/hooks.json` or a trusted project's `.codex/hooks.json`:

```json
{ "hooks": { "PreToolUse": [ { "matcher": "Bash", "hooks": [
  { "type": "command", "command": "python3 \"$HOME/.agents/skills/development-coordination/scripts/agent_gate.py\"" } ] } ] } }
```

Hook settings are the owner's to change: an agent proposes the entry and never installs it. Codex runs a new or
changed hook only after the owner has reviewed and trusted it (`/hooks`). The contracts were read from each runtime's
hook documentation on 2026-12-08; neither runtime was driven end to end here, so the first use in each is the test
of the entry itself.

| | Claude Code | Codex |
|---|---|---|
| Input | `tool_name`, `tool_input.command`, `cwd` | The same fields |
| Refusal | `permissionDecision: "deny"` with a reason, or exit 2 | The same |
| A warning that does not block | `additionalContext` | `additionalContext` |
| Trust | Settings files | Each hook reviewed and trusted by hash |
| Other tools (file edits, MCP) | Not gated here | Not gated here |

## What still gets past

Say this plainly whenever the gates are described as enforcement:

- A command inside a script, a Makefile, a package script, an alias, `eval` or another program. The agent gate reads
  the command line it is shown, one level into `sh -c`.
- git run with `-c core.hooksPath=...` or in a clone without the hooks: the agent gate refuses the first when it sees
  it; nothing sees the second.
- The working tree, from git itself (above), and anything that is not git: `rm`, a build, an editor.
- A terminal the owner or another tool uses, and any runtime without a hook: OpenCode had none established, and an
  orchestrator that starts agents has to call `gate` or `guard` itself.
- The time between a check and the operation, for whoever does not ask.

They are seat belts for cooperating agents. Operating-system permissions and the host's branch protection are the
only things that stop a process that does not cooperate.
