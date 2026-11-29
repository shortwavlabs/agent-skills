# Proposed change to the canonical instructions: discovery and housekeeping triggers

**A proposal, not applied** (U13, prepared with Phase 4c, 2026-11-29). [`operational/instructions.md`](../../operational/instructions.md), its generated copy and every
installed instruction file are unchanged by this document. Text in a repository grants nothing: the change needs its own reviewed PR, and then the owner's
approval of the exact diff per runtime ([governance](../../skills/instruction-governance/references/governance.md#updating-and-rolling-back)).

## What changes

Two blocks, revision 1 to 2. Nothing else in them, and no other block.

| Block | Line | Proposed |
|---|---|---|
| `workspace-housekeeping` | "Before any cleanup, ... consult the `workspace-housekeeping` skill" | Before any cleanup, deletion, archiving, backup, worktree or checkout operation, **before creating an environment, toolchain, dependency store, cache or another persistent build tree,** or before citing a binary or research result, consult the `workspace-housekeeping` skill and follow it. Project-specific preservation rules take precedence over it. |
| `workspace-housekeeping` | New, after it | **Discover before creating: look for what exists, reuse it only where its compatibility is established, isolate where it is unknown. Discovery authorizes no reuse, change or cleanup.** |
| `operational-skills` | `workspace-housekeeping` trigger | before any cleanup, deletion, archiving, backup, worktree or checkout operation**; before creating an environment, toolchain, dependency store, cache or another persistent build tree**. |

Digests of the proposed block texts, as `policy_audit.py` computes them (SHA-256): `workspace-housekeeping` `df143ea5cff0eab53accb1d5922453d8aaa02a0b2d639aa77ff3bfa69fdd564e`; `operational-skills` `0ebb90ad1dbc1467f1a59c0af07b5cbdb86912a4621490e0cd65aa9c53f1bf70`. With marked
adapters of a synthetic home, the audit tool proposes exactly these lines and the block markers for each of the three runtimes, and nothing outside the blocks.

## What does not change

- **The limit of three persistent build directories per project** stays in force, word for word. Its amendment (F4, [4.7](08-workspace-lifecycle.md#47-persistent-build-trees-f4)) is a separate
  proposal with its own review.
- No authority, risk level or approval rule. The triggers name when to consult a skill; what the skill may do is unchanged.
- Triggers of the other skills, and any condensing of the instructions: the later [global instruction revision](07-roadmap.md#later-global-instruction-revision).

## Why, and the cost

Without the trigger, the skill is consulted when something is removed and not when the duplicate is made. The cost is one read-only inventory when a task first needs something new; the
text excludes ordinary use of what a project already has by naming creation only. It is the same for every model and runtime: it is not weakened for a runtime that tends to ask too much, nor
for one that asks too little. Redundant confirmations and proportionality belong to that later revision.

## If it is accepted

1. A PR of its own edits the two blocks, raises their `rev`, and regenerates the copy. 2. `policy_audit.py audit` then reports drift. 3. `diff --harness ...` shows each change and its digest.
4. The owner approves each digest; `apply` writes it after a backup. 5. A fresh session of each runtime confirms it. Rollback is the kept backup. Adoption of the skill itself stays a separate decision.
