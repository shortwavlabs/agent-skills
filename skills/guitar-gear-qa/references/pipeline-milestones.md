# Runtime pipeline: milestone manifests and what each verification establishes

Part of [the runtime pipeline](runtime-pipeline.md). Read when closing a phase, when relying on an earlier acceptance, and before stating what a result establishes.

## Milestone manifest

One small JSON file per completed phase, kept beside its evidence. [`milestone.py`](../scripts/milestone.py) writes an empty one and checks a filled one; its `--help` gives the fields, the rules for paths and captures, and the exit statuses.

```bash
python3 scripts/milestone.py new --phase A --out evidence/phase-a/milestone.json
python3 scripts/milestone.py check evidence/phase-a/milestone.json --root .
```

- **An exit check closes only as PASS with a file as evidence** (a report, a log, a written note, by digest), or as NOT APPLICABLE with its reason. A note closes nothing, NOT CHECKED leaves the phase incomplete, and what is not done goes under `limitations`.
- **A later phase inherits an earlier acceptance only for identities with the same digest.** A changed one (an optimized asset, a rebuilt page) is listed under `derived` with how it was accepted; a different product's manifest is not a dependency.
- **`check` follows `depends_on`**: a phase-C manifest is consistent only while phases A and B still are, and a phase-D manifest without a phase-C one gives its reason under `skips`. Phases A and D always need the owner's acceptance; B and C may record that none was needed, with the reason.

**The tool checks that evidence is present and consistent. It cannot know whether anyone accepted anything**, and it has no command that writes an acceptance. Fill `owner_acceptance` only from the owner's own statement, quoted, with its date and the digests it covered. If acceptance is required and absent, the phase is not accepted: report that, and do not start the next phase on your own authority.

**Work accepted before these manifests existed** is not restarted. Write the manifest for the phase as it stands, identify the accepted files, and quote the owner's acceptance from where it is recorded (a review, a release record, a project document), with that source as its evidence. Where no record of an acceptance can be found, ask the owner; do not reconstruct one.

## What each level of verification establishes

| Level | Establishes | Does not establish |
|---|---|---|
| Tool self-tests, repository CI | The tools run | Anything about the asset |
| Asset validators (contract, normals, bake report) | Structure, names, shading normals | Appearance |
| Browser-harness captures | Appearance and interaction of the scene code in that browser | The target WebView's rendering, memory or frame time |
| Target-WebView shell | Rendering, memory and pacing in that WebView | Host integration |
| Installed plug-in in a host | Automation, restore, lifecycle, instances, for the formats and hosts tested | Other hosts and formats |
| Owner review | Acceptance of what was shown | Anything not shown |

A CI job that builds a fallback or flat editor, because the production asset is private or large, validates the build and the fallback. It says nothing about the production renderer. State which editor every CI result covers.
