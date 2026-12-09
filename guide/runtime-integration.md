# Runtime integration

The skills are plain files in the Agent Skills format, and the operational tools are Python programs that run the same wherever they are called from. What differs between agents is where they look for things.

## Where things are

| Runtime | Skills | Global instructions | Project instructions |
|---|---|---|---|
| Claude Code | `~/.claude/skills/` | `~/.claude/CLAUDE.md` | `CLAUDE.md`, and what it imports |
| Codex | `~/.agents/skills/`, `~/.codex/skills/` | `~/.codex/AGENTS.md` (`$CODEX_HOME/AGENTS.md` when set) | `AGENTS.md` |
| OpenCode | `~/.config/opencode/skills/`, and Claude-compatible folders | `~/.config/opencode/AGENTS.md` | `AGENTS.md` |

These are the conventions recorded in [instruction-governance](../skills/instruction-governance/references/governance.md#harness-conventions) when it was written; a runtime may have changed since. The audit tool reads the same paths from [adapters.json](../skills/instruction-governance/references/adapters.json).

## What differs

| Topic | Claude Code | Codex | OpenCode |
|---|---|---|---|
| Metadata | `SKILL.md` frontmatter | The same, and `agents/openai.yaml` (display name, default prompt) | `SKILL.md` frontmatter |
| Before context is compacted | A `PreCompact` hook can be configured by the owner | The same | None was established: handoffs rely on milestones |
| Before a shell command | A `PreToolUse` hook in its settings can run `agent_gate.py` | The same handler, from its hooks file, once the owner has reviewed and trusted it | Not established |
| A read-only `.git` in its sandbox | — | Possible by default; `.agent-state/` ignores itself, so nothing in `.git` needs writing | — |
| Naming a skill | As that runtime offers | `$skill-name` | As that runtime offers |

No skill changes a runtime's settings: the owner registers the [agent gate](storage-and-gates.md#adopting-it), and `coordination.py install-hooks` writes git hooks only into the checkout it is run in, when asked. The gate is one program for both runtimes, which share the hook's input and refusal format; only where it is registered differs. Handing work from one runtime to another is what [`agent-handoff`](../skills/agent-handoff/references/continuity.md) is for; commands are spelled out there, because the next agent does not share aliases or memory.

## What has been qualified

- **The tools,** by their self-tests, which no agent takes part in ([qualification](qualification.md)).
- **No runtime as such.** No scenario evaluation with an agent has been run, in any of the three. That an agent follows a skill well is not shown by the tools' tests.
- **One revision at a time.** Agents that share a project's records are expected to use the same revision of the operational skills.

## Operating systems

| | Operational tools | Why |
|---|---|---|
| macOS | Qualified locally | Every self-test and the cross-skill scenarios run there |
| Linux | Self-tests qualified on a hosted runner | Scratch removal is **not qualified**: processes are not all visible there, and it is refused |
| Windows | **Unsupported, untested** | Each command says so; `release.py` stops, claims answer unknown, and other commands lack the file lock |

This is about the tools in this repository. Which platforms an audio plug-in supports, and how that is tested, is a separate matter: see [`juce-plugin`](../skills/juce-plugin/SKILL.md) and the [product requirements](../rfcs/0002-composable-workflows/README.md#requirements-approved-by-the-owner). Nothing here says that a product passed its release gates.
