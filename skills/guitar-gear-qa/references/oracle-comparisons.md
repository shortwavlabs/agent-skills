# Visual oracle: matched comparisons and comparison classes

Part of [the visual oracle](visual-oracle.md). Read when a candidate is compared with a frozen baseline: a phase-C change, a regression check, a renderer or WebView update.

## Matched comparisons

A comparison is valid only when everything but the candidate is identical. Before capturing, `declare` writes the candidate's class and the assets it changes (or that it is a repeat) and prints the declaration's digest. **Record that digest before the capture where the run cannot rewrite it**: as file evidence in the phase's [milestone manifest](pipeline-milestones.md#milestone-manifest), or in a commit. The harness copies it into `captures.json`. `compare` takes the declaration and that digest, refuses a run that cites another, holds the run to the frozen plan, and requires the same evidence level, runtime, renderer and assets, except those declared changed:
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
- **Error against the master is a tuning aid, not acceptance.** An accepted refinement scored worse against the offline master than the unapproved checkpoint (the B3 section of `guitar-product-render`'s runtime lighting reference).
