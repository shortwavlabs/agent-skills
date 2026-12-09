# Roadmap

Where things stand, for a reader. The authoritative records are the [RFC 0001 roadmap](../rfcs/0001-agent-operations/07-roadmap.md), with every reviewed and merged revision, and the RFCs themselves.

## State

| | State |
|---|---|
| 15 domain skills | Implemented |
| 7 operational skills (RFC 0001, phases 1, 2, 3a and 4) | Implemented, reviewed and accepted within the [documented scope](qualification.md) |
| Use of the operational skills in a product project | Needs adoption; none has happened |
| Canonical instruction blocks in agents' global files | Need adoption; a [change to them](../rfcs/0001-agent-operations/10-proposed-consultation-triggers.md) is proposed and not applied, and the `operational-skills` block is at revision 2, for the owner to apply |
| This guide and the short README | Accepted; validated like the other documents |
| Storage guard, mutation gates, profiles ([overview](storage-and-gates.md)) | Implemented; self-tested on fixtures; not yet used in a product project; hooks need installation by the owner |
| Trust policy | Needs configuration by the owner |
| Technical-debt skill (phase 3b) | Omitted |
| Composable workflows ([RFC 0002](../rfcs/0002-composable-workflows/README.md)) | Proposed: requirements only, not designed |
| Scenario evaluations with agents (Tier 2) | Deferred |
| Scheduled maintenance, executable inventory queries, a machine-wide storage record | Deferred; nothing is scheduled |
| Windows support for the operational tools | Deferred; unsupported today |

## Next

In the owner's order, each with its own assignment ([record](../rfcs/0001-agent-operations/07-roadmap.md#next-milestones)):

1. Controlled, incremental adoption in one ongoing product project: pinned revisions, a narrow installation, project configuration, a way back, light notes on friction. It looks for practical problems while that work goes on; it is not the formal pilot.
2. A methodology for authoring skills.
3. Composable workflows.
4. A full revision of the global agent instructions.
5. A formal pilot: one commercial product, end to end.
6. Integration with an external orchestration service.

A **licensing audit** (this repository, and the sources its skills build on) is a milestone of its own, before broader promotion or distribution: no licence has been chosen, and no right to commercial use is established. Other findings of the documentation audit wait for [their assignments](../rfcs/0001-agent-operations/07-roadmap.md#deferred-findings-of-the-documentation-audit).

Also kept, without a place in that order: reusable engineering components. Later: a public documentation website that takes its content from this repository's documentation and skill metadata, and keeps no second set.
