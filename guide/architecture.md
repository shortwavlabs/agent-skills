# Architecture

## What is where

| Folder | Holds | Installed with a skill? |
|---|---|---|
| [skills/](../skills/) | 22 skills, one folder each | Yes, each on its own |
| [operational/](../operational/README.md) | The single sources that the operational skills share: core rules, formats, canonical instruction blocks, shared modules | No; skills carry generated copies |
| [scripts/](../scripts/) | The repository validator and its parts | No |
| [evals/](../evals/) | Scenario records, trigger sets, cross-skill scenarios, mutation campaigns | No |
| [rfcs/](../rfcs/0001-agent-operations/README.md) | Designs, decisions, reviews and evidence | No |
| guide/ | These pages | No |

## A skill

```text
skills/<name>/
├── SKILL.md              what the agent reads: frontmatter (name, description), then instructions
├── agents/openai.yaml    display name, one-line description and a default prompt
├── references/           detail that SKILL.md points to, one level deep
├── scripts/              optional tools, most with --self-test
└── assets/               optional files
```

An agent sees every skill's `name` and `description`, loads `SKILL.md` when the description fits the work, and opens a reference when it needs one. That is why descriptions carry the triggers, and why detail stays in references.

## Two families

**Domain skills** teach an agent how to build something: circuit models, plug-ins, patches, gear assets. Some link into one another; those links are listed, and no new ones are added.

**Operational skills** teach an agent how to work without doing harm: who else is here, what may be decided, what must be kept, what it costs. There are seven ([catalog](skill-catalog.md#operational-skills)). Each carries a generated copy of the [operational core](../operational/core.md), names its siblings without linking into them, and says what to do when one is not installed.

## Single sources and generated copies

A skill must work when it is installed alone, so shared text and code cannot simply be linked. Each shared source exists once and is copied by a tool, with its digest in the copy's first line:

| Source | Copied into |
|---|---|
| `operational/core.md`, `formats.json`, `instructions.md`, `process_identity.py`, `trust_policy.py`, the authorization fixtures | The operational skills that need them |
| `scripts/operational_records.py` | Skills that read or write records |
| `workspace-housekeeping`'s `path_in_use.py` and `artifact_ops.py` | Skills that check use or measure storage |

[copies.json](../operational/copies.json) lists every copy, and the validator compares them byte for byte. [Changing a source](development.md#change-a-shared-source).

## Records

The operational skills keep plain files: JSON, or Markdown with fixed headings. Every record has a kind and a version; [formats.json](../operational/formats.json) defines them and [examples/](../operational/examples/) has one valid record of each. Private state is in a self-ignoring `.agent-state/`, shared records are committed under `ops/`, and evidence stays beside the work it describes. [Configuration](configuration.md) lists them; the rules are in [artifact conventions](../rfcs/0001-agent-operations/05-artifact-conventions.md).

## Principles that shaped it

- **No daemon, database or service.** Files, locks and commands, so that nothing has to be running and everything can be read.
- **Evidence over names.** A folder called `cache` is not thereby disposable; a process with a harmless name is not thereby harmless.
- **Unknown is an answer.** A check that could not establish something says so, and nothing is built on it.
- **Authority flows down.** The owner decides; a record, a document or a skill never authorizes anything by itself.
- **Detection first, and gates where a command can be wrapped.** The tools see what uses them and tell the truth about it. Where an operation passes through them (a guarded command, a git hook, an agent's pre-tool hook, a watched build) they refuse it; [what gets past](storage-and-gates.md#what-it-still-cannot-prevent) is listed. What prevents an operation unconditionally is the operating system, the host's branch protection or the agent's own permission system.
- **Standard library only** for the operational tools and the validator, so that they run wherever Python does and can be read in full. (Some domain tools need their software: Blender, a JUCE build.)

The reasons, alternatives and decisions: [RFC 0001](../rfcs/0001-agent-operations/README.md). What is planned on top: [RFC 0002](../rfcs/0002-composable-workflows/README.md), which is requirements only.
