# Runtime graphics pipeline: phases, gates and evidence

The one order of work for taking an accepted Blender master to an interactive real-time editor in a plug-in WebView. This reference owns the **order, the gates and the evidence**. Techniques stay in their own references, named here in words because each skill can be installed alone: runtime export and geometry fidelity (`guitar-gear-modeling`), runtime PBR (`guitar-gear-materials`), runtime presentation and lighting (`guitar-product-render`), the Three.js/WebView editor and WebView memory (`juce-plugin`), and, in this skill, [runtime QA](runtime-qa.md) and the [visual oracle](visual-oracle.md).

## Rules

1. **Fidelity before optimization.** Never optimize an export whose appearance has not been accepted.
2. **One phase at a time.** A phase ends with its exit evidence, recorded in a [milestone manifest](#milestone-manifest).
3. **Acceptance belongs to the owner.** Record their words. Never infer it from silence, a passing check or an earlier phase.
4. **A different architecture is a proposal, not a fix.** Pre-rendered frames, sprites, a 2D fallback or another renderer change the product. Put the evidence and the options to the owner, and keep working inside the approved architecture until they decide.
5. **Reuse before writing.** Start from the skills' maintained tools and from accepted implementations you are allowed to read. Take their method, not their constants.
6. **Diagnose by measurement, one variable at a time.** A feature missing from the export is a suspect, not a cause.
7. **Evidence holds for the runtime it came from.** A desktop browser is not the target WebView, and neither is the installed plug-in in its host ([verification levels](#what-each-level-of-verification-establishes)).
8. **Keep what failed.** Rejected candidates and disproved explanations stay in the record with their evidence.

## The four phases

| Phase | Goal | Enter when | Exit evidence | Acceptance |
|---|---|---|---|---|
| **A** Full-quality GLB and visual acceptance | The best real-time rendering of the master, unoptimized: full visible geometry, adequate texel density, lighting calibrated to the master's intent | The master is accepted and identified by digest | Asset validators pass; the page renders in a browser harness with the production scene code; the browser oracle is frozen; the [early target-runtime check](#early-target-runtime-check) is recorded | Owner, of the look. Say which runtime they saw |
| **B** Interaction and dynamic displays | Controls, hit targets, states, and displays that belong to the model | A is accepted | Every control and state exercised; `interaction_check.py` passes, with displays checked in an oblique view and during orbit; the oracle extended with the state views | Owner, where the result is visible |
| **C** Controlled optimization | Lower measured cost with the accepted look intact | A and B are accepted; the oracle is frozen; a profile **on the target WebView** names a cost worth reducing | A ledger: one change per candidate, comparison class declared first, measured benefit, comparison result, ACCEPT or REJECT | Owner, for any visible change |
| **D** Production integration and qualification | The editor in the real plug-in, in its hosts | A and B are accepted, and C is done or skipped with the reason recorded | The target-WebView oracle frozen from the plug-in; automation, state restore, offline loading; open/close and multi-instance lifecycle; memory per instance | Owner, in the plug-in |

The path is A → B → C → D. Only C may be skipped, with the reason recorded (the accepted asset already meets its measured budgets in the target WebView): A → B → D. Phase D's full integration is not needed for the early check below.

## Early target-runtime check

Do this during phase A, as soon as a page renders, and before any iteration aimed at production performance:

- load the phase-A page in the **target platform's WebView** (a minimal shell is enough);
- confirm that it renders, and that every glTF extension and image format the asset needs is supported there;
- record the WebView and OS versions, and the web-content process's physical memory footprint after load and after it settles.

It is a smoke test and a first baseline, not a qualification. Its purpose is to meet an order-of-magnitude problem (memory, an unsupported feature, a different image-decoding path) while it is cheap to change course. **A measurement made in a desktop browser supports no claim about the target WebView's memory or frame time.** How to measure a WebView is in `juce-plugin`'s WebView memory reference.

## Two oracles

| Oracle | Frozen at | Used for |
|---|---|---|
| **Browser harness** | A, extended at B | Comparing phase-C candidates rendered in the same harness |
| **Target WebView** | D (earlier if the early check can capture repeatably) | Qualification, and any later change judged in the plug-in |

Each records its own provenance: runtime and version, machine and OS, canvas size and pixel ratio, the digests of the asset and of the page bundle, the capture tool, and proof that the capture repeats. Captures from different runtimes are never compared as identical: antialiasing, colour handling and image decoding differ between them. The [visual oracle](visual-oracle.md) reference says what to freeze and how to compare.

## Entering a later phase

The four phases are the route for a **new** pipeline. A narrow change does not restart them. Enter at the phase the change belongs to when the earlier phases have milestone manifests (or [acceptance recorded before them](#milestone-manifest)), their recorded inputs still have the recorded digests (`milestone.py check` says so), and the change leaves those inputs alone. What a change invalidates:

| Change | Invalidates | Repeat |
|---|---|---|
| Interface outside the 3D scene (a tooltip, a menu, text) | Nothing in A to C | The function changed. No new export |
| Shader, material, light, probe, tone mapping, renderer setting, renderer version | Visual acceptance and both oracles | Capture again and compare with the oracle; a visible difference goes to the owner |
| Geometry or export of the asset | The asset checks and the views that show it; B when nodes, pivots or names changed | Validators, the affected views, the affected controls |
| Texture size, format or compression | Nothing, if a thresholded comparison passes and the crops were reviewed | Comparison with the accepted look, owner for a visible change, memory measured again |
| Control binding, hit target, display logic | B for that control | Its states and views |
| Resource release, scheduling, lifecycle, memory | Nothing visual, if every view stays identical | Identical-view comparison, then profiling **in the target WebView** |
| WebView, OS or host update | The target-WebView oracle's provenance | Capture again in the target, thresholded comparison, the early check's baseline |
| The master | Everything after it | From A |

## Milestone manifest

One small JSON file per completed phase, kept beside its evidence. [`milestone.py`](../scripts/milestone.py) writes an empty one and checks a filled one:

```bash
python3 scripts/milestone.py new --phase A --out evidence/phase-a/milestone.json
python3 scripts/milestone.py check evidence/phase-a/milestone.json --root .
```

It records the phase, the identities of the source, asset and page (path and SHA-256), the oracles (runtime, version, checksum file), tool and runtime versions, the verifications, the outstanding limitations, the owner's acceptance, and the earlier phases it depends on (their manifests, by digest).

- **Exit checks and optional checks.** `new` lists the phase's exit checks by `id`; they are this page's exit evidence. An exit check counts only as PASS with a file as evidence (a report, a log, a written note, identified by digest) or as NOT APPLICABLE with its reason. NOT CHECKED leaves the phase incomplete. Any other check you add is optional, and what is not done belongs under `limitations`.
- **File evidence and notes.** `{"file", "sha256"}` is verified to exist with that digest. `{"note"}` is a remark or a command description; nothing can verify it, so it cannot close an exit check.
- **Captures.** A full check hashes every capture in each oracle's checksum list. `--shallow` reads the lists without hashing, for a quick look, and never exits 0.
- **Paths** stay inside the evidence root, also through links.
- **The same asset and renderer.** A later phase inherits an earlier acceptance only for identities with the same digest. A changed one (an optimized asset, a rebuilt page) is listed under `derived` with how it was accepted; a different product's manifest is not a dependency.

`check` exits 0 when the record is complete and every digest still matches, 1 when something is missing, stale, failed, not checked or not accepted, and 2 when the file is invalid. It follows `depends_on`, so a phase-C manifest is consistent only while phases A and B still are, and a phase-D manifest without a phase-C one must give its reason under `skips`. All of a product's manifests share one `--root`. Phases A and D always need the owner's acceptance; B and C may record that none was needed, with the reason.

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

## Older orderings

The six phases of the [visual oracle](visual-oracle.md#the-six-steps-inside-the-phases) reference are steps inside these phases, and the numbered implementation sequence in `juce-plugin`'s Three.js reference lists the engineering tasks of A, B and D. Its early steps that embed the page and connect one parameter in a host are a thin slice made to learn early; they serve the early target-runtime check and are not phase D. Where either seems to disagree with this page about order or gates, this page decides.
