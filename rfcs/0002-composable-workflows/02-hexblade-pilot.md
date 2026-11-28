# The Hexblade pilot

| | |
|---|---|
| **Status** | Owner decisions recorded (2026-11-28). The repository is not created and product work has not started |
| **Part of** | [RFC 0002: Composable Workflows](README.md) |

## Product and engineering decisions (approved by the owner)

| | |
|---|---|
| **Product name** | Hexblade |
| **Model designation** | EQ-06 |
| **Intended repository** | `shortwavlabs/hexblade` (not created yet) |
| **Circuit inspiration** | The original 1977 MXR M109 six-band graphic equalizer |
| **Starting point** | Original circuit evidence, not the HellStack V1 DSP |
| **DSP engine** | Independently reusable, for eventual integration into HellStack V2 |

## Purpose

Hexblade is the supervised end-to-end qualification project for:
- the operational skills ([RFC 0001](../0001-agent-operations/README.md));
- the composable workflows of this RFC, including the [release workflows](01-release-workflows.md): it is their
  first new-product onboarding pilot, and Yellow Punch stays the existing working reference;
- the future skill-authoring capability (requirement 6).

The pilot produces both a qualified plugin and evidence-driven improvements to the engineering system.

## Measurements

- Engineering time.
- Inference and CI expenditure.
- Manual interventions.
- Skill activation and completeness.
- Handoff reliability.
- Failed attempts and repeated work.
- Resource consumption.
- Quality and qualification results.
- Skill and workflow deficiencies.

## Classifying what the pilot finds

Every defect or deficiency is one of three kinds:

| Kind | Example | Becomes |
|---|---|---|
| **Project-specific defect** | A wrong component value in Hexblade's model | A fix in the product repository |
| **Reusable skill deficiency** | A skill that missed a step every product needs | A proposed skill improvement |
| **Orchestration problem** | A workflow that composed skills in the wrong order, a lost handoff, a runtime difference | A proposed workflow or operational-skill improvement |

Improvements are proposals for owner review (requirement 6): agents never adopt them by themselves.

## Sequence

- HellStack V2 remains the subsequent Paperclip flagship experiment.
- Blood Oath is deferred.
- **Not now:** creating the Hexblade repository, or starting product implementation.

## Proposed (not decided)

The measurements would use what RFC 0001's Phase 2 provides:
- `research-provenance` manifests for the circuit research and qualification runs;
- the `resource-budgeting` ledger for time, compute, CI and inference spending;
- handoff records, with their checks, for handoff reliability.
