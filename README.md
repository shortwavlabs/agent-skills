# agent-skills

Skills for AI coding agents: how to build audio software, and how to work on any project without losing evidence, stepping on others or spending more than agreed.

A skill is a folder of instructions, references and sometimes tools that an agent loads when the work calls for it. There are 23, in two families:

- **Domain skills** (16): firmware analysis, circuit models from SPICE to real-time DSP, JUCE and VCV Rack plug-ins, plugdata, Faust and Vult, and guitar gear in Blender.
- **Operational skills** (7): shared checkouts, handovers, instructions, research evidence, resources, releases, storage.

## Who it is for

Developers of audio plug-ins, circuit models and their interfaces who work with coding agents; and anyone who lets agents work in real repositories and wants to know what they did, what it cost, and what must not be deleted.

## What it addresses

- Agents know general programming, and not the details that decide whether a filter is stable in real time or a plug-in survives a host.
- Several agents, or an agent and a person, work in one checkout.
- Work outlives a session, and the next one trusts a summary too much.
- Results are cited that nobody can trace to a source or a run.
- Disks fill up, and the cleanup deletes the one thing that could not be made again.
- The file that was tested is not the file that was published.

## Get started

```bash
npx skills add shortwavlabs/agent-skills
```

Then describe the work; the agent picks the skill. The skills themselves change no settings, install no hooks and grant no authority. [Getting started](guide/getting-started.md) has the details, a first look at the operational tools, and what adoption would need.

## Find your way

| You want | Look at |
|---|---|
| A skill | [Skill catalog](guide/skill-catalog.md) |
| How the operational skills work | [Operational governance](guide/operational-governance.md) |
| Your agent, your system | [Runtime integration](guide/runtime-integration.md) |
| Files and records | [Configuration](guide/configuration.md) |
| What was tested, and what was not | [Qualification](guide/qualification.md) |
| Everything | [The guide](guide/README.md) |

## Runtimes and platforms

| | |
|---|---|
| **Agents** | Claude Code, Codex and OpenCode are described. Other agents that read Agent Skills may work. No agent's behaviour has been evaluated |
| **macOS** | Operational tools qualified locally |
| **Linux** | Their self-tests pass on a hosted runner; **scratch removal is not qualified** |
| **Windows** | **Unsupported** for the operational tools |

This is about the tools here. The platforms an audio plug-in supports are a separate question, answered by that product's own tests.

The operational skills are cooperative: they detect and inform, and are no sandbox. They have been used to develop this repository and on no product, and are **not qualified to run unattended**. Agents that share a project use one revision of them. [All known limits](guide/qualification.md#known-limits).

## Validate and contribute

```bash
python3 scripts/validate_skills.py
```

It needs Python 3 and `git`, installs nothing, takes a few minutes, and is what CI runs on every pull request. [Development](guide/development.md) explains the checks, shared sources and their copies, and how changes are reviewed.

## Architecture and roadmap

- [Architecture](guide/architecture.md): how the repository is organized, and why.
- [Roadmap](guide/roadmap.md): what is done, what comes next, what is only proposed.
- [RFC 0001: Operational Skills](rfcs/0001-agent-operations/README.md): the design, its decisions and evidence. Implemented and accepted within its documented scope; adopted nowhere yet.
- [RFC 0002: Composable Workflows](rfcs/0002-composable-workflows/README.md): requirements only.

## Where the truth is

Agents follow each skill's `SKILL.md`. The tools do what their code does. Decisions and evidence are in the RFCs. The guide explains all of it to people, and instructs no agent.
