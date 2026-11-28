# RFC 0002: Composable Workflows

| | |
|---|---|
| **Status** | Requirements recorded (2026-11-28; release workflows and the Hexblade pilot added the same day). Not designed, not implemented |
| **Depends on** | [RFC 0001: Operational Skills](../0001-agent-operations/README.md) |

Future workflows will compose skills and external tools (design, 3D, documentation) into repeatable procedures for
product work. This document records the owner-approved requirements so that the operational foundation stays
compatible with them; the design comes later.

## Requirements (approved by the owner)

1. **UI workflows:** Impeccable is an integral design-quality dependency for web applications, desktop applications
   and audio plugin interfaces.
2. **Audio plugin UI workflows** compose Impeccable, the Blender Studio workflows for Claude Code and Codex, the
   Shortwav Labs Blender skills, and platform-specific UI implementation and validation skills.
3. **External dependencies** have identifiable versions, installation verification and, where applicable, doctor or
   health checks.
4. External skills never override canonical operational or security policy.
5. **Agent portability:** workflows support different agent runtimes and inference providers without losing project
   state, evidence or operational constraints.
6. **Knowledge development:** future skill authoring lets verified lessons become proposed skill improvements. Agents
   cannot weaken acceptance criteria, amend their own authority or adopt unreviewed policy changes.
7. **Signing and release onboarding:** reusable, agent-agnostic `/setup-signing` and `/check-signing` workflows,
   exposed through runtime-specific commands. They reuse the existing Apple Developer ID identities and Microsoft
   signing infrastructure, provision a dedicated notarization API key per product (created only with the owner's
   approval), keep secret values out of model context, and need explicit authorization for credential changes,
   trust expansion, signing access, paid operations and publication.
8. **Commercial release:** `/prepare-release` prepares a complete, reviewable commercial release candidate:
   - technical release qualification, qualified licensing, then signed and notarized artifacts and a validated
     installer;
   - the unpublished Gumroad product;
   - marketing visuals and copy;
   - website changes.

   A separate `/publish-release` executes only the approved publication plan. Approval is bound to the exact
   artifacts, product ID, version, price, copy, assets and destinations.
9. **Pilot:** Hexblade (EQ-06), inspired by the 1977 MXR M109 six-band graphic equalizer, is the supervised
   end-to-end qualification project for the operational skills, these workflows and future skill authoring. Yellow
   Punch stays the working reference for releases.

In full:
- requirements 7 and 8, with evidence and open questions: [release workflows](01-release-workflows.md);
- requirement 9, with the product decisions, measurements and classification of findings:
  [the Hexblade pilot](02-hexblade-pilot.md).

The integration contract that workflows must honour (invocation, precedence, authority, records, portability,
evidence) is in [`skills/instruction-governance/references/workflow-integration.md`](../../skills/instruction-governance/references/workflow-integration.md).

## Out of scope until this RFC is designed

The design workflows themselves, the release workflows' design and implementation (in the phases their
[requirements](01-release-workflows.md#phasing) name), Paperclip integration, provider routing, the autonomous
product-development experiment, and skill authoring: later initiatives.
