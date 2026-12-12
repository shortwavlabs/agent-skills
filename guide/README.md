# Guide

Documentation for people who use, evaluate or work on this repository. It explains; it instructs no agent. Agents follow each skill's `SKILL.md`, and where a page here and its source differ, the source is right.

## Pages

| Page | Answers |
|---|---|
| [Getting started](getting-started.md) | How do I install the skills and use one? What does installing not do? |
| [Skill catalog](skill-catalog.md) | Which skills exist, what is each responsible for, which work together? |
| [Architecture](architecture.md) | How is the repository organized, and why? |
| [Operational governance](operational-governance.md) | How do the operational skills handle authority, shared checkouts, resources, preservation and releases? |
| [Storage budgets and mutation gates](storage-and-gates.md) | What are the default budgets and gates, how do I adopt them, what did they replace, and what can they not prevent? |
| [Runtime integration](runtime-integration.md) | What is different in Claude Code, Codex and OpenCode, and on each operating system? |
| [Configuration](configuration.md) | Which files and records exist, where, and who writes them? |
| [Development](development.md) | How do I change a skill, a shared source or a document, and check it? |
| [Qualification](qualification.md) | What has been tested, on what, and what has not? |
| [Security qualification](security-qualification.md) | What is checked before a change is merged, how is a finding settled, and what can the checks not see? |
| [Security audits](security-audits.md) | What did the public audits report, what was fixed, and which warnings describe intended capabilities, under which limits? |
| [Roadmap](roadmap.md) | What is done, what comes next, and what is only proposed? |

## Where each kind of information lives

| Information | Its one source |
|---|---|
| What an agent does, step by step | `skills/<name>/SKILL.md` and its `references/` |
| The rules all operational skills share | [operational/core.md](../operational/core.md); skills carry generated copies |
| What a tool actually does | The script itself, and its `--help` or self-test |
| The form of every record | [operational/formats.json](../operational/formats.json) |
| Why something was decided, and the evidence at the time | [rfcs/](../rfcs/0001-agent-operations/README.md): design, reviews, exact revisions |
| How the parts fit together, for a reader | This guide |

## Words used for status

| Word | Means |
|---|---|
| **Implemented** | The code or text is in this repository, and its self-tests pass |
| **Qualified** | Tested as the [qualification page](qualification.md) says, within the stated limits, and reviewed |
| **Needs configuration or adoption** | Implemented, but does nothing for a project until its owner sets it up |
| **Proposed** | Described or required in an RFC; not built |
| **Deferred** | Deliberately left for later |
| **Limitation** | Known, accepted, and not hidden |
