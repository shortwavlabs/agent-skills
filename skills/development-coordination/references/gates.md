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

`coordination.py gate [--kind ref|destructive] [--branch NAME]...` is the question the hooks and the agent gate ask.
It reads the claims and nothing else: no lock, no process scan. Exit 0 pass, 1 refuse, 2 unknown.

It judges what the operation changes, not where the caller stands: the branches named with `--branch`, which the
hooks take from git itself (the refs of the transaction, the remote refs of a push) and the agent gate from the
command line. Without a name it is the current branch; a target that cannot be named is stopped by every branch
claim.

| Found | `ref` | `destructive` |
|---|---|---|
| No registry, or no claims | pass | pass |
| Your own claim, by [delegated authority](protocol.md#holder-identity): its holder is an ancestor, no other claim's holder in between, and your thread ID matches a thread-bound holder, or a process-based holder is still one session's process | pass | pass |
| A claim whose holder is your ancestor but fails that (another thread's, a legacy claim of the runtime process, a holder now hosting another terminal, a nested session's) | refuse, with the cause | refuse |
| Another session's live claim on the checkout or on a branch the operation changes | refuse | refuse |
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
the one-line call to those hooks instead. `uninstall-hooks` is the rollback: it removes the hooks that carry this
gate's mark and nothing else. Nothing is installed globally, and no checkout is touched until someone runs
the command in it.

- `reference-transaction` gates every update of a protected ref, whoever asked and from whichever branch: a commit,
  a soft reset, `update-ref`, a fast-forward, `branch -f`, a branch rename or deletion. git does not skip it for
  `--no-verify`. `pre-push` judges the remote branches being pushed to.

  | Namespace | Protected by |
  |---|---|
  | `HEAD` | Claims on the checkout and on the current branch; when detached, on the branch a rebase in progress is rewriting |
  | `refs/heads/NAME` | Claims on the checkout and on branch `NAME` |
  | `refs/tags/` | Claims on the checkout only |
  | `refs/remotes/`, `refs/stash`, `refs/notes/`, `refs/original/`, `refs/bisect/`, pseudo-refs such as `ORIG_HEAD` | Exempt: a fetch or a stash moves no branch |

- An operation in progress is no exemption. A rebase or merge under way is gated at each ref update like anything
  else, so a leftover `MERGE_HEAD` opens nothing. If another session claims the branch while yours is half way
  through a rebase, the rebase stops there: `git rebase --abort` is refused too until the claim is settled, so
  resolve the claim first (wait, or transfer and accept).
- Recovery commands do not go round a live claim: `archive-stale --dead` moves only claims whose holder provably
  died; `release` and `renew` need the holder's own process identity, and `adopt` a holder that provably died.
- **A hook protects refs, not files.** git rewrites the working tree before it updates the ref, so a refused
  `reset --hard`, branch switch or stash has already changed files (a refused stash keeps the work in its entry:
  `git stash pop`). Only `guard` and the agent command gate stop such a command before it starts.

## The agent command gate

`scripts/agent_gate.py` is one program for the `PreToolUse` hook of Claude Code and of Codex. Both pass the pending
shell command as JSON on standard input and accept the same refusal, so there is one implementation and two short
settings entries. It refuses:

- commits, pushes and branch changes under another session's claim, judged by the branches the command names
  (`git push origin x`, `git branch -f x`, `git update-ref refs/heads/x`), else the current one;
- working-tree rewrites and recursive deletions under any claim of another session, in the checkout that is changed:
  git's `-C`, or the checkout each `rm -r` target lies in, wherever the command is run from;
- builds, installs, simulations and renders it recognizes inside a project, unless they run under
  `storage_guard.py run -- COMMAND` (of `resource-budgeting`): the refusal gives the command to put in front. Only
  the monitor installed beside this skill counts, by its resolved path; another file of that name is refused like
  no wrapper at all. If that skill is not installed the build is refused, not waved through;
- every bypass: `--no-verify`, another hooks path, `git add -f`.

It reads the words of the command line; it does not interpret the shell. A variable or a glob in a target is treated
as a target that cannot be named, and the wider rule applies.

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
hook documentation on 2026-12-08, and the self-test answers both documented payloads. Neither runtime has run the hook end to end here. Codex ignores an untrusted project's hooks file: until the owner trusts the entry, commands run ungated. The first use after the owner installs each entry is the test of the entry itself.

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
- The time between a check and the operation. `guard` and the agent gate check before the command starts; a claim
  taken after that is seen only by git's own hooks, at the ref update, where they are installed. Without the hooks
  nothing sees it. Nothing closes this window for files: no gate holds a lock while a command runs.

They are seat belts for cooperating agents. Operating-system permissions and the host's branch protection are the
only things that stop a process that does not cooperate.
