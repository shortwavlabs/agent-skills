# Getting started

## What you need

- A coding agent that reads [Agent Skills](https://agentskills.io): a folder with a `SKILL.md`. See [runtime integration](runtime-integration.md) for Claude Code, Codex and OpenCode.
- For the operational skills' tools: Python 3 and `git`. They use the standard library only. CI runs the newest Python 3; the oldest version that works is not established.
- For process checks, `ps` and `lsof`; for a few commands that read GitHub, the `gh` command line. A tool that cannot find what it needs says so and answers "unknown".
- For the audio and Blender skills, the software they are about (JUCE, VCV Rack, ngspice, KiCad, Blender and so on), as each skill says.

## Install

```bash
npx skills add shortwavlabs/agent-skills
```

This runs an external installer, which puts skills where your agent reads them ([runtime integration](runtime-integration.md#where-things-are)). Every skill is its own folder and can be installed without the others; an operational skill says what to do when a sibling is missing. Links from one skill into another lead nowhere when the other is not installed. This repository's CI does not exercise the installer.

You can also read or run everything from a clone. The documents give repository paths, such as `skills/resource-budgeting/scripts/budget.py`; an installed skill has the same `scripts/` folder inside its own.

## Use a domain skill

Describe the work. The agent loads a skill when its description matches: "build a chorus with a bucket-brigade model", "add presets to my JUCE plugin", "audit this pedal scene". To name one yourself, use the skill's identifier from the [catalog](skill-catalog.md) in whatever way your agent offers.

## Use an operational skill

The [operational skills](skill-catalog.md#operational-skills) are about working safely: shared checkouts, handovers, instructions, evidence, resources, releases and storage. Their tools run in any git repository. These four only look, and are a good first try (from a clone of this repository, in the folder of a project of yours):

```bash
S=/path/to/agent-skills/skills
python3 $S/development-coordination/scripts/coordination.py check      # is somebody working in this checkout?
python3 $S/workspace-housekeeping/scripts/inventory.py .               # what exists already; private output, read-only
python3 $S/resource-budgeting/scripts/budget.py status                 # what a task has used
python3 $S/research-provenance/scripts/provenance.py check             # is the research record valid?
```

| Tool | Says | Exit status |
|---|---|---|
| `coordination.py check` | idle, busy or unknown, with the evidence | 0, 1, 2 |
| `inventory.py` | JSON: what was found, and what could not be established | 0, or 2 when not inspected |
| `budget.py status` | known, unknown, limits and a verdict per dimension | 0 within; the others are in the [skill](../skills/resource-budgeting/SKILL.md#the-tool) |
| `provenance.py check` | whether the record is valid, with every problem | 0 when valid |

"Unknown" is an answer, not an error: it means that a check could not establish something, and nothing should be built on it.

## What installing does not do

Installing makes skill files available. The skills themselves do not:

- change your agent's global instructions, settings, hooks or permissions;
- create a trust policy, a budget, or any project record;
- give an agent authority to do anything, or stop it from doing anything;
- make the operational skills active in a project. That is **adoption**, a decision of the project's owner, and what it needs is in [configuration](configuration.md).

## Keep one version

The operational skills share records, so agents that work on the same project should use the same revision of them. Mixed revisions are not qualified. `policy_audit.py audit`, of [instruction-governance](../skills/instruction-governance/SKILL.md), compares installed copies with a clone and changes nothing.

Next: [the skill catalog](skill-catalog.md), or [operational governance](operational-governance.md).
