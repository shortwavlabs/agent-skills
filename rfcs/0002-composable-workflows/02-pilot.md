# The pilot

| | |
|---|---|
| **Status** | Owner requirements recorded (2026-11-28), generalized (2026-11-29). The product, its repository, its engineering decisions and its schedule are kept privately by the owner |
| **Part of** | [RFC 0002: Composable Workflows](README.md) |

## Purpose

One new audio plugin, chosen by the owner, is the supervised end-to-end qualification project for:
- the operational skills ([RFC 0001](../0001-agent-operations/README.md));
- the composable workflows of this RFC, including the [release workflows](01-release-workflows.md): it is their first
  new-product onboarding, and an already released product stays the working reference;
- the future skill-authoring capability (requirement 6).

The pilot produces both a qualified plugin and evidence-driven improvements to the engineering system.

## Engineering constraints

- Implementation starts from original circuit evidence, not from an earlier product's implementation.
- The DSP engine is independently reusable.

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
| **Project-specific defect** | A wrong component value in the product's model | A fix in the product repository |
| **Reusable skill deficiency** | A skill that missed a step every product needs | A proposed skill improvement |
| **Orchestration problem** | A workflow that composed skills in the wrong order, a lost handoff, a runtime difference | A proposed workflow or operational-skill improvement |

Improvements are proposals for owner review (requirement 6): agents never adopt them by themselves.

## Not part of this repository

Creating the product's repository, implementing the product, and the order of the owner's products.

## Proposed (not decided)

The measurements would use what RFC 0001's Phase 2 provides: `research-provenance` manifests, the `resource-budgeting`
ledger, and handoff records with their checks.
