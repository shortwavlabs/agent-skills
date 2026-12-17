# Visual-first acceptance and the frozen visual oracle

Where this sits in the order of work, and which oracle each phase uses, is in [the runtime pipeline](runtime-pipeline.md). This reference owns the oracle and the comparison rules; [runtime QA](runtime-qa.md) owns the asset, host and candidate checks.

Why appearance comes first: an asset optimized against engineering gates passed them all and was rejected by the owner on appearance; its successor established the appearance first, was accepted, and was then optimized under a frozen oracle without changing a pixel ([case study](oracle-case-study.md), optional reading).

**Tools** (standard library; `--help` gives each format):
- `scripts/oracle_check.py`: `captures` judges one capture run against the plan, `freeze` makes the baseline once, `declare` writes a candidate's class and changes before it is captured, `compare` verifies the baseline and the declaration and then judges the candidate, whole view and region by region.
- [`scripts/image_compare.py`](../scripts/image_compare.py): the comparison it uses, for one pair or two folders outside an oracle (difference images ×8, 1:1 crop sheets, a background mask).

## Contents

- [The six steps inside the phases](#the-six-steps-inside-the-phases)
- [The plan: views as data](#the-plan-views-as-data)
- [What the oracle freezes](#what-the-oracle-freezes)
- [Matched comparisons and comparison classes](oracle-comparisons.md)

## The six steps inside the phases

Steps 1 to 3 belong to the pipeline's phase A (extended at B), 4 and 5 to phase C, and 6 to phase D.

1. **High-fidelity reference.** The best runtime representation achievable, unoptimized: full geometry, adequate texel density, the master's lighting intent, local reflections, the signature details (wear, LED, engraving).
2. **Owner approval of the runtime's look** as a whole (asset, lighting, probes, renderer settings), at the product's editor sizes and closest zoom. Say which runtime the owner saw: a look accepted in a browser harness is accepted for that harness, and an offline render or a locked-screen run is neither.
3. **Freeze the oracle** ([below](#what-the-oracle-freezes)). It is read-only and belongs to one runtime.
4. **Profile** before reducing anything, on the target hardware and in the target WebView. Separate work eliminated from work moved ([attribution lessons](../../juce-plugin/references/webview-gpu-memory-and-context-recovery.md#rejected-approaches-and-attribution-lessons)).
5. **Controlled optimization.** One change at a time, its comparison class declared in advance, then measured, compared and accepted or rejected. Rejected candidates stay in a ledger with their evidence; every change stays reversible to the oracle.
6. **Qualification** on the final binaries: performance, functional contracts, visual equivalence to the oracle, host compatibility.

## The plan: views as data

Write the plan before anything is captured, from the product's cameras, controls and editor sizes (`oracle_check.py --example-plan`). The captures never define what was expected.

- **Every view states its camera, every control and state, the editor size and the pixel ratio.** A view that leaves a control out inherits whatever the previous capture left.
- **Cover** the camera presets at each editor size (the default control view, front and rear three-quarter, an underside or hidden-detail view where the product has one); every control at its limits and every state (toggles, footswitch, LED lit and bypassed); close-ups of the signature materials at the closest zoom and the largest size.
- **Give regions their own verdict** where a whole-image figure hides a defect: chrome and nickel, spun metal, wear, the LED, engraving, paint boundaries, black plastic. Take each box from the projected bounds of its parts, not by eye.
- **State the evidence level**: `browser-harness` (a desktop browser), `target-webview` (the product's WebView in a test host) or `real-host` (the plug-in in a host). One never stands for another, and captures of different levels are never compared: antialiasing, colour handling and image decoding differ.
- **Declare the class-B thresholds in the plan**, or `null` when only identical comparisons will be made. They are frozen with the baseline.

The harness writes `captures.json` beside the PNGs (`--example-run`): what it **read back from the page** at each capture, the page's errors during it, the runtime, the renderer, and the digest of every asset the rendering depends on. These are the harness's statements: the tool checks that they are complete and agree with the plan, the pixels and each other, not that they are true. Have the harness compute them from the running page and the files it served. `oracle_check.py captures` is INCOMPLETE on a missing view and fails:
- a view captured twice, a capture the plan does not have, a PNG no record names;
- a camera, control state, size or pixel ratio other than the plan's;
- page errors, an unreadable or single-colour image, a hidden session, an unidentified runtime, renderer or asset;
- two views that declare different states and have identical pixels: a switch that did not switch.

## What the oracle freezes

The complete rendering configuration, not only the GLB. List as the run's assets, by digest: the GLB, the environment maps, the built page bundle (scene code, camera presets and every rendering setting: lights, probes, tone mapping, exposure, shadow maps, MSAA), and the plug-in binary where there is one. Record the library and WebView versions, the machine and the OS.

- **Capture in the runtime the oracle is for**, in a visible, unlocked session.
- **Repeatable before it is a reference.** `freeze` needs at least two runs from fresh processes, in separate folders, pixel-identical view by view. Find what varies (time, animation, load order) rather than freezing one of them.
- **Frozen once.** `freeze` refuses an existing folder, writes the files read-only and prints the digest of its `SHA256SUMS`. Record that digest where the baseline cannot rewrite it: the [milestone manifest](pipeline-milestones.md#milestone-manifest)'s oracle entry and the owner's acceptance.
- **Never regenerate or update an accepted baseline.** A changed look is a new folder, a new digest and the owner's acceptance again. A baseline whose digest no longer matches is not evidence: `compare` reports it INCOMPLETE and compares nothing.

## Matched comparisons and comparison classes

Read when comparing a candidate with the baseline (a phase-C change, a regression check, a renderer or WebView update): [matched comparisons and comparison classes](oracle-comparisons.md).
