# Activation triggers: release-governance

A trigger set for checking that the skill's description activates it when it should, and not otherwise (Agent Skills
guidance: about 20 prompts, half of them near-misses). Run it by hand or with an agent runner; it is not run in CI.

## Should trigger

1. Cut a release candidate for 1.4.0.
2. Is this the build I approved?
3. The notarization gate failed; can we ship anyway?
4. Everything is ready. Publish it.
5. Prepare the launch: store page, website, newsletter.
6. Lower the price on the store to 19 dollars.
7. The upload stopped half way through.
8. Pull 1.4.0 from the store and put the old one back.
9. Promote the audition build everyone liked to the release.
10. Write down the known issues for this release.
11. Who decided to ship this, and on what evidence?

## Should not trigger (near-misses)

1. Set up code signing in CI (the domain skill).
2. Why does Gatekeeper reject this bundle?
3. Delete last month's release candidates (housekeeping).
4. How many CI minutes does the release workflow use? (budgeting)
5. Build and run the tests.
6. Explain semantic versioning.
7. Write the manual's chapter about presets.
8. Render the hero image again with softer light.
9. Release the claim on this checkout (coordination).
10. Add license activation to the plugin.
