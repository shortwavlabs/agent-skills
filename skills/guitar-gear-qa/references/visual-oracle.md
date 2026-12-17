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
- [Matched comparisons](#matched-comparisons)
- [Comparison classes](#comparison-classes)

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
- **Frozen once.** `freeze` refuses an existing folder, writes the files read-only and prints the digest of its `SHA256SUMS`. Record that digest where the baseline cannot rewrite it: the [milestone manifest](runtime-pipeline.md#milestone-manifest)'s oracle entry and the owner's acceptance.
- **Never regenerate or update an accepted baseline.** A changed look is a new folder, a new digest and the owner's acceptance again. A baseline whose digest no longer matches is not evidence: `compare` reports it INCOMPLETE and compares nothing.

## Matched comparisons

A comparison is valid only when everything but the candidate is identical. Before capturing, `declare` writes the candidate's class and the assets it changes (or that it is a repeat) and prints the declaration's digest. **Record that digest before the capture where the run cannot rewrite it**: as file evidence in the phase's [milestone manifest](runtime-pipeline.md#milestone-manifest), or in a commit. The harness copies it into `captures.json`. `compare` takes the declaration and that digest, refuses a run that cites another, holds the run to the frozen plan, and requires the same evidence level, runtime, renderer and assets, except those declared changed:
- an asset that differs without being declared fails the comparison;
- a declared asset that is identical fails too: the candidate was not applied.

Lighting, environment and probes are matched through the page bundle's digest; session conditions (visible, unlocked, the same display) are the harness's to hold.

## Comparison classes

The class is the declaration's; there is no default. An edited declaration or an edited run record is detected or has no effect. The tool cannot know when a digest was recorded: a second declaration after a failed result is caught only by the place where the first was recorded, which is why it is recorded first:

| Class | For | Rule |
|---|---|---|
| **A** | a change that must not touch pixels (resource release, instrumentation, scheduling) | every view and region pixel-identical |
| **B** | a change that may move pixels (texture size, shadow resolution, transmission resolution) | the plan's thresholds, for the whole view and for each region alone: share of pixels over a code difference, largest connected patch of them, 99.9th percentile. Any view over the review threshold gets a 1:1 crop sheet (oracle / candidate / difference × 8), reviewed by eye |

- **Thresholds are a project decision made before the run** (Heuristic starting point, from one product: 0.1 % of pixels over 8 codes, patch 16 px, 99.9th percentile 8, review above 2). **Never loosen one to obtain a pass.**
- **A global score never excuses a local defect.** A class-B candidate inside its figures is still rejected if a crop shows flatter chrome, a lost highlight, blurred wear, a flatter LED, shallower engraving, shifted colour or changed lighting.
- **The verdict is numerical.** REVIEW (exit 3) means inside the figures with crop sheets still to look at; PASS means no view over the review threshold. **A materially visible change needs the owner**, however good the scores.
- **The background mask.** With `background` in the plan, the whole-view figures leave out pixels that are background in the baseline and in the candidate, so content that appears over the background is counted. Regions are judged whole, and a view with nothing left to count is INCOMPLETE. `"mask_from": "reference-only"` with a `reason` masks from the baseline alone and cannot see such content. Class A ignores the mask.
- **Self-test the thresholds** with a known small, real change that must fail (a moved probe, a halved map), in the region it touches.
- **Error against the master is a tuning aid, not acceptance.** An accepted refinement scored worse against the offline master than the unapproved checkpoint ([runtime lighting](../../guitar-product-render/references/runtime-lighting-and-probes.md#what-b3-changed)).
