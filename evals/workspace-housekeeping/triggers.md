# Activation triggers: workspace-housekeeping

A trigger set for checking that the skill's description activates it when it should, and not otherwise (Agent Skills
guidance: about 20 prompts, half of them near-misses). Run it by hand or with an agent runner; it is not run in CI.

## Should trigger

1. Free some disk space, we're at 90 %.
2. Delete the old build folders.
3. Can I remove this worktree?
4. Make me a second clone so I can try something.
5. Clear the package cache.
6. Remove node_modules everywhere.
7. Is the target folder safe to delete?
8. Back up my uncommitted work before I switch machines.
9. Archive last month's simulation output.
10. How much space do the projects use, and what could go?
11. Move the datasets to the other disk.
12. I want to cite this build in the report.
13. Reset the local database of the dev server.
14. Prune the containers.
15. Set up a new virtual environment for this project.
16. Install another compiler version for the Linux build.
17. Do we already have a build tree I can use for the sanitizer run?

## Should not trigger (near-misses)

1. Build the project in Debug.
2. How much has this task cost? (budgeting)
3. Is another agent using this checkout? (coordination)
4. Publish the release. (release governance)
5. Record the run with its inputs. (provenance)
6. Rename the cache variable.
7. Fix the memory leak in the loader.
8. Hand this over to another agent. (handoff)
9. Why is the incremental build slow?
10. Delete the temporary file your test wrote.
11. Explain copy-on-write.
12. Run the tests in the project's environment.
13. Which compiler flags does the release preset set?
