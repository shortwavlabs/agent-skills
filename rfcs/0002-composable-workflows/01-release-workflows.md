# Release workflows: signing onboarding, commercial release preparation and publication

| | |
|---|---|
| **Status** | Requirements recorded at the owner's request (2026-11-28; extended with the owner's decisions of the same day). Not designed, not implemented: the workflows are not implemented yet |
| **Part of** | [RFC 0002: Composable Workflows](README.md) |
| **Planned owners** | The workflows: this RFC. Release candidates, gates and publication approval: the `release-governance` skill (Phase 3a, accepted, not yet used; [RFC 0001](../0001-agent-operations/03-responsibility-matrix.md#release-governance)) |

Shortwav Labs needs reusable, agent-agnostic workflows that take a product from configured signing to a published
commercial release. This document records the owner's requirements so that the operational skills and
`release-governance` stay compatible with them. The design comes later, in the phases named under
[Phasing](#phasing).

## Contents
- [Commands](#commands)
- [Evidence and references](#evidence-and-references)
- [Requirements (approved by the owner)](#requirements-approved-by-the-owner)
  - [A. Signing and release onboarding](#a-signing-and-release-onboarding)
  - [B. Commercial release preparation](#b-commercial-release-preparation)
  - [C. Publication boundary](#c-publication-boundary)
  - [D. Pilot qualification](#d-pilot-qualification)
- [Phasing](#phasing)
- [Proposed placement (not decided)](#proposed-placement-not-decided)
- [Open design questions](#open-design-questions)

## Commands

Each workflow is defined once, independently of the agent runtime. Each runtime exposes it through its own command
mechanism.

| Command | Result |
|---|---|
| `/setup-signing` | Signing configured for one product repository, reusing existing identities and infrastructure |
| `/check-signing` | Diagnostics: credentials and infrastructure present, valid, unexpired and reachable, with actionable fixes |
| `/prepare-release` | A complete, reviewable commercial release candidate: signed artifacts, licensing, store product, visuals, copy, website changes |
| `/publish-release` | Executes the approved publication plan, and nothing else |

## Evidence and references

Implementation evidence, as named by the owner:
- **An already released product** (private repository), the existing working reference:
  - its macOS signed release workflow and its Windows release workflow, which the owner reports as successful;
  - its macOS signing, notarization and GitHub Actions runbook;
  - its licensing architecture: Gumroad licensing research, license activation design and plan.
- **The `juce-plugin` references:**
  - [signing and notarization](../../skills/juce-plugin/references/signing-and-notarization.md): Developer ID and
    notary credentials, Artifact Signing, GitHub OIDC federation, secrets on a free plan. Its second-product
    procedure (reusing the identities for another product) is implemented but **not yet qualified** in a signed
    run. It and the reference product's runbook share one Team notarization key across products; the owner's decision
    below (a dedicated key per product) supersedes that for new products, and the reference changes when the
    workflows are implemented;
  - [Gumroad licensing](../../skills/juce-plugin/references/gumroad-licensing.md): architecture, the Gumroad MCP
    server's tools, the entitlement table, activation accounting, tests and evidence.
- **The owner's content-production and outreach tool:** local, draft-only; it never sends.

## Requirements (approved by the owner)

### A. Signing and release onboarding

The workflows support:
1. Discovery and reuse of the existing Apple Developer ID identities, with a dedicated notarization key per product
   (below).
2. Discovery and reuse of Microsoft Artifact Signing infrastructure.
3. Automated, repository-specific Azure OIDC federation.
4. Secure GitHub Actions secret and variable provisioning.
5. Product-specific identifiers, packaging, installer branding and release workflows, generated for each product:
   its signing workflows and its installer packaging.
6. Credential expiration checks and actionable diagnostics.
7. Signed release rehearsals without publication.
8. Idempotent execution, dry runs, exact change previews and safe resumption.
9. Resource and CI cost awareness.
10. Explicit authorization for credential changes, trust expansion, signing access, paid operations and
    publication.

**Integrations.** Deterministic CLI and API integrations are preferred. Computer Use or browser automation is an
optional fallback, for dashboard operations that supported APIs do not offer.

**Owner-controlled.** Authentication, MFA, identity verification and account-level approvals stay with the owner.

**Secret values** never enter model context, logs, handoff records, committed files or screenshots; this includes
private keys and passwords. Deterministic scripts transfer credentials directly from approved secure storage to their
authorized destinations.

**Never automatic.** The workflows do not revoke or replace existing credentials, create paid Azure resources,
widen permissions or publish artifacts. No credential rotation, trust expansion, resource creation or expenditure
happens without authorization.

**Apple identities and per-product notarization keys** (owner's correction, 2026-11-28). Shortwav Labs reuses its
existing Developer ID Application and Developer ID Installer signing identities across products, and provisions a
dedicated App Store Connect notarization API key for each new product. `/setup-signing`:
1. discovers and validates the existing Developer ID signing identities;
2. discovers whether a dedicated notarization API key already exists for the current product;
3. if not, prepares the creation of a new Team API key with the minimum required role, using Computer Use in App
   Store Connect where necessary;
4. obtains the `.p8` file, Key ID and Issuer ID securely;
5. stores the private key in approved secure storage;
6. verifies the credentials with `xcrun notarytool history`;
7. provisions the corresponding GitHub repository secrets;
8. avoids duplicate key creation when resuming an interrupted workflow;
9. never revokes another product's notarization key.

Creating new API credentials requires the owner's explicit approval; authentication and MFA stay owner-controlled.
**Limitation:** per-product keys give operational separation and independent revocation, but Apple Team API keys are
not inherently restricted to individual products: any of them can notarize for the whole team.

### B. Commercial release preparation

`/prepare-release` prepares a complete commercial product release, not merely signed software artifacts. An already released product is the historical reference implementation for licensing, distribution, visual presentation and commercial
release.

**B0. Technical release.** The candidate includes:
- technical release qualification;
- signed and notarized distribution artifacts, generated after licensing is qualified (B2);
- installer validation.

**B1. Gumroad product onboarding.** The official Gumroad MCP server is a preferred external dependency. Support:
- MCP installation, connectivity and permission checks;
- discovery of existing products, to prevent duplicate creation;
- creation of an unpublished product;
- product name, pricing, description, summary and technical specifications;
- product cover, thumbnail and promotional media;
- retrieval and verification of the stable Gumroad product ID;
- upload of approved, signed distribution artifacts;
- verification of download contents and product configuration.

For operations the MCP server does not offer, including license-key configuration where necessary, the workflow
uses supported APIs, or Computer Use as an explicitly authorized fallback. Paid distribution artifacts are never
exposed through permanent public download URLs merely to satisfy MCP upload requirements.

**B2. Licensing integration.** Study and reuse the reference product's qualified licensing architecture where
appropriate. Support:
- product-specific Gumroad product IDs;
- license activation and verification;
- secure local persistence;
- offline and network-failure behavior;
- refund and revocation handling;
- product isolation;
- concurrent activation and verification tests;
- test-purchase and activation qualification.

The plugin does not depend on MCP at runtime and does not embed seller credentials. Licensing is qualified
**before** the final signed release artifacts are generated.

**B3. Marketing visual production.**
- **Compose:** the Blender Studio workflows, the Shortwav Labs Blender skills, Impeccable, and brand-specific
  marketing guidance.
- **Reuse:** the approved plugin UI's original Blender assets.
- **Generate:**
  - hero product renders and transparent product renders;
  - Gumroad covers and thumbnails, website banners, social media visuals and YouTube thumbnails;
  - actual plugin screenshots;
  - a downloadable press kit.
- **Establish reusable Shortwav Labs assets:** marketing scene templates, camera and lighting presets, typography
  and export profiles.
- **Preserve:** editable source assets, and a record of render provenance.
- **Never invent** controls, features or interface elements that are absent from the shipping product.

**B4. Marketing copy and communications.** Prepare:
- Gumroad sales-page copy and Shortwav Labs product-page copy;
- a website release announcement, a professional press release and a newsletter announcement;
- social media announcement variants and a YouTube description;
- media outreach email templates;
- a product fact sheet and the press kit documentation.

All claims are grounded in verified product capabilities and approved pricing. Integrate with the owner's
existing content-production and outreach tool where appropriate, without duplicating its outreach and campaign-management
responsibilities.

**B5. Website integration.**
- **Prepare** the Shortwav Labs product page, purchase links, product metadata, promotional assets, the release
  announcement and the relevant documentation.
- **Validate** links, responsive layouts, and consistency with the actual Gumroad product.
- **Leave** production deployment pending explicit approval.

### C. Publication boundary

- **Two separate workflows.**
  - `/prepare-release` produces a complete, reviewable commercial release candidate.
  - `/publish-release` executes the approved publication plan: Gumroad publication, website deployment and
    explicitly authorized marketing distribution.
- **Nothing automatic:** no publishing, mass email, social posting, advertising expenditure or pricing changes.
- **Approval is bound** to the exact artifacts, product ID, version, price, copy, assets and publication
  destinations.
- **Both workflows** are idempotent, resumable, evidence-driven and portable across agent runtimes.

### D. Pilot qualification

- **One new product** is the first end-to-end qualification project for these workflows, and the first new-product
  onboarding pilot for signing.
- **An already released product** stays the existing working reference.
- **The pilot measures:**
  - elapsed time;
  - inference costs and CI costs;
  - manual interventions;
  - failed attempts;
  - skill deficiencies.

Its full measurement list, and how its findings are classified: [the pilot](02-pilot.md).

## Phasing

The owner's instruction: record the requirements now, and implement them during the appropriate
`release-governance` and composable-workflows phases. Nothing here interrupts the current operational-skills work
or starts outside the approved phase sequence.

## Proposed placement (not decided)

| Responsibility | Proposed owner |
|---|---|
| Release candidates, gates and waivers, rehearsal versus publication, the publication plan and its approval binding, the release decision record | `release-governance` (RFC 0001, Phase 3a, accepted). Its publication plan carries the fields of open question 5 |
| Platform procedures: signing, notarization, installers, the licensing implementation | `juce-plugin` and other domain skills (unchanged) |
| Cost estimates and limits for CI, rehearsals and inference | `resource-budgeting` (RFC 0001, Phase 2b) |
| Verifying standing authorizations at the moment of use | `agent-handoff` (`verify-auth`) |
| Run records for the pilot's measurements | `research-provenance` (RFC 0001, Phase 2a) |
| Outreach and campaign management | The owner's outreach tool (unchanged) |
| The workflows that compose all of the above | This RFC, once designed |

## Open design questions

Recorded so that the design does not miss them. None is decided.

1. **Gumroad uploads.** The `juce-plugin` reference (tool list of 2026-11-08) says the MCP server's `add_file`
   takes a public URL, and that the server cannot set the license-key block. How do uploads satisfy "no permanent
   public download URL"? Candidates: an owner upload through the dashboard, an expiring and unguessable URL whose
   removal is verified, or a supported API. How is the license-key block set: an API, an authorized Computer Use
   step, or an owner step?
2. **Risk levels.** Map credential changes, trust expansion, signing access, paid operations and publication onto
   RFC 0001's levels. Most are at least R2; withdrawing a published release is R3. Which of them, if any, may ever
   be covered by a standing authorization, given that publication approval binds exact artifacts and copy?
3. **Secret transfer.**
   - Which secure stores count as approved?
   - How does a script move a value into `gh secret set` without echoing it?
   - How does a run show which credential it used without revealing it (fingerprints or digests only)?
4. **Screens.** Dashboard steps that would display a secret value: owner steps by rule? How are screenshots
   prevented or redacted during a Computer Use fallback?
5. **The approval record.** Extend the release decision record's Publication section with:
   - the Gumroad product ID, the price and the version;
   - the digests of the copy and the assets;
   - the destinations.
6. **One definition, several runtimes.** How is one canonical workflow definition generated into Claude Code,
   Codex and OpenCode commands, within the integration contract
   ([workflow integration](../../skills/instruction-governance/references/workflow-integration.md))?
7. **Costs.**
   - Rehearsal budgets: macOS runner minutes cost about ten times Linux minutes.
   - Artifact Signing is a paid service: reuse the existing account, never create one.
   - Inference cost per workflow run.
8. **Resumption.** Which checkpoints make each workflow safely resumable after an interruption? Each step needs an
   idempotence key, so that a resumed run never duplicates a product, a secret, an upload or a post.
9. **Per-product notarization keys.**
   - **Minimum role:** the `juce-plugin` reference says the Developer role is enough for `notarytool`, and that
     creating a Team key needs an Admin or Account Holder account. Re-check both against Apple's current
     documentation when implementing.
   - **Discovery:** App Store Connect shows each key's name and Key ID, but never the private key again. How is a
     product's key recognized: a naming convention in App Store Connect, its entry in secure storage, the
     repository's secrets, or all three agreeing?
   - **One-time download:** the `.p8` can be downloaded only once. If a run stops after the key is created but
     before the `.p8` is stored, what does resuming do? Not a second key silently: the owner decides, and only
     that product's own unusable key may be revoked, with approval.
   - **Shared reference:** the existing products share one Team key today. Whether they move to per-product keys
     is the owner's decision, not part of `/setup-signing`.
