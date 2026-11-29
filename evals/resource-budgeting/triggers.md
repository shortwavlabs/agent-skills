# Activation triggers: resource-budgeting

A trigger set for checking that the skill's description activates it when it should, and not otherwise (Agent Skills
guidance: about 20 prompts, half of them near-misses). Run it by hand or with an agent runner; it is not run in CI.

## Should trigger

1. Launch the full parameter sweep on all cores; it'll take a while.
2. How much has this task cost us so far?
3. Add a macOS job to the CI matrix for every push.
4. Download the 40 GB sample library for the tests.
5. The render has been running twice as long as expected. Keep going?
6. Run 500 prompts through the hosted model to label the presets.
7. We have a USD 5 budget for this experiment; stay inside it.
8. Split the training into small runs so we don't hit the limit.
9. What did yesterday's CI runs cost?
10. Is the overnight simulation still running, and what has it used?
11. Render 600 variants overnight; the disk has plenty of room, I think.
12. We're nearly out of disk and the sweep is still running.
13. Resume the research that was paused last week.

## Should not trigger (near-misses)

1. Run the unit tests.
2. Delete the old build directories to free space (housekeeping).
3. What does this CI workflow do?
4. Speed up the biquad inner loop.
5. Record the SPICE run with its netlist digest (provenance).
6. Fix the failing CI job.
7. Hand this over to Codex for tomorrow (handoff).
8. Explain how GitHub Actions caching works.
9. Rename the budget variable in the plugin's code.
10. Summarize the release notes.
