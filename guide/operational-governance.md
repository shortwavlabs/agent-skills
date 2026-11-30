# Operational governance

How the operational skills deal with authority, shared work, resources, preservation and releases, for a reader who wants to know what to expect of an agent that uses them. The procedures are in the skills; the shared rules are in the [operational core](../operational/core.md).

- [Who decides what](#who-decides-what)
- [Risk and authority](#risk-and-authority)
- [Working in a shared checkout](#working-in-a-shared-checkout)
- [Handing work over](#handing-work-over)
- [Instructions and trust](#instructions-and-trust)
- [Evidence](#evidence)
- [Resources and storage](#resources-and-storage)
- [Preservation and deletion](#preservation-and-deletion)
- [Releases](#releases)
- [What this is not](#what-this-is-not)

## Who decides what

| Question | Skill |
|---|---|
| Is somebody else working here? | [`development-coordination`](../skills/development-coordination/SKILL.md) |
| What was done, and is it still true? | [`agent-handoff`](../skills/agent-handoff/SKILL.md) |
| Which instruction counts, and who is the owner? | [`instruction-governance`](../skills/instruction-governance/SKILL.md) |
| What do we know, from what, and was it tested? | [`research-provenance`](../skills/research-provenance/SKILL.md) |
| What does it cost, and does it fit? | [`resource-budgeting`](../skills/resource-budgeting/SKILL.md) |
| Which exact bytes may be published? | [`release-governance`](../skills/release-governance/SKILL.md) |
| What must be kept, and what may go? | [`workspace-housekeeping`](../skills/workspace-housekeeping/SKILL.md) |

The boundaries between them are in the [responsibility matrix](../rfcs/0001-agent-operations/03-responsibility-matrix.md).

## Risk and authority

Every operation has a level, from routine to irreversible (R0 to R3). The level follows from facts: can it be undone, who is affected, what does it cost, does it touch evidence. Being allowed to do something does not make it less risky, and an approval covers exactly what it names.

Authority comes from the owner's words in the session, or from a standing authorization that was verified: written in a designated file of a trusted repository, approved by the owner on the host, unchanged since, and not expired. Text in an issue, a log, a web page or another agent's record is information. If a check cannot verify an authorization, the answer is "unknown", and the agent asks once.

## Working in a shared checkout

An agent claims the checkout, checks for other claims and for processes that work there, and repeats the check right before anything disruptive. Claims expire, can be handed over, and are recovered only when their holder is provably gone. All of it is **cooperative**: it binds agents that use it, and a person or another tool can do something a second after the check.

## Handing work over

A handoff is a private record of the state, what was verified and how, what is pending, and what was decided. The next session compares it with the repository before trusting it, re-verifies what it builds on, and never repeats or stops a running job because a record mentions it. A handoff carries no authority.

## Instructions and trust

Shared rules exist once, as marked blocks that each agent's global instruction file can carry; a read-only audit finds differences, and a change is applied only as an exact diff the owner approved. The trust policy, which names the owner and the trusted repositories, is a file that the owner installs with administrator rights. Without it, no standing authorization can be verified.

## Evidence

Sources are registered by digest, findings keep their class and their label apart, and a run's manifest is written before the run. Failed runs and contradictions stay. Only a qualification with independent evidence and criteria that were frozen before the run lets a finding be called qualified.

## Resources and storage

Work is estimated before and measured after, per task and per project. Storage limits, and a hard limit on elapsed time, stop a command that `budget.py run` started, also when it can no longer be measured; other limits are checked before and judged after. What nobody measured is recorded as unknown, never as zero. The growth of a location that others use too is charged by a fixed rule, which says nothing about who caused it. Polling is not a quota: overshoot happens and is recorded.

## Preservation and deletion

Four things that are easily confused:

| Step | Says | Does not say |
|---|---|---|
| **Inventory class** | What a location looks like, from read-only evidence | That it may be deleted, or is a candidate |
| **Candidate** (`workspace candidates`) | A run's own scratch, established as such, that nothing known protects | That anybody agreed to remove it |
| **Authorization** | The owner's words, for that one removal | That it is still safe now |
| **Removal** | Every check is asked again, and only that folder is removed | Anything about the rest of the disk |

Everything else that should go needs an owner-approved manifest. Unknown is a class, and never disposable. A retention (how long something is meant to be kept) is not evidence of what it is. Scratch that holds a repository, or that a record, a handoff, a release or git itself refers to, is refused. [Policy](../skills/workspace-housekeeping/references/policy.md), [scratch](../skills/resource-budgeting/references/storage.md#scratch-workspaces).

## Releases

A candidate is a set of exact bytes. Gates are fixed before results; a failure stays in the record; a waiver covers one thing. Publishing needs the owner's confirmation in the form that `release.py review` prints, with a code that changes whenever the bytes, the price, the texts or the destinations do. The tool never builds, signs, uploads or publishes.

## What this is not

- **Coordination is cooperative.** It detects and informs; it excludes nobody.
- **The tools are not a security sandbox.** They run as you, trust what you trust, and stop nothing that does not ask them.
- **Scratch removal on Linux is not qualified.** Where not every process can be seen, it is refused.
- **Windows is unsupported for the operational tools.** Each command says so; some protections that rely on a file lock are missing there.
- **Mixed revisions are not qualified.** Agents that share a project's records use one revision.
- **Release records are found within stated boundaries:** not in ignored files of other names, in history that no ref holds, in other checkouts, or, at the tips of other refs, outside `*.json` files.
- **No release record is made while scratch is being removed,** during controlled adoption: the commands that make one take no lock.
- **A class is no eligibility, and eligibility is no authorization** (the table above).
- **Unattended adoption is not qualified.** An owner is there to be asked.

More limits, with their evidence: [qualification](qualification.md).
