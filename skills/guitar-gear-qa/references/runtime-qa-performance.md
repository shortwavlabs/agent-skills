# Runtime QA: performance candidates and frame measurements

Part of [runtime QA](runtime-qa.md). Read at phase C, before any change made to lower a measured cost.

## Performance candidates that can change appearance

Judge candidates against a frozen, owner-approved [visual oracle](visual-oracle.md) with a declared comparison class. Lower pixel ratio, smaller shadow maps, smaller textures, a lower redraw rate and merged meshes are hypotheses. Each one must show **both** a measured benefit and no unacceptable visual loss; a downgrade that merely sounds cheaper is not shipped. Run the study in the real system WebView with the production asset.

1. Measure the candidate's benefit in the unit it claims, on the target hardware: frame time with the GPU forced to finish, draw calls and triangles per frame, decoded texture memory, load time, or CPU by process. Record which resource it actually saves.
2. Capture the candidate with the oracle's plan and compare it with `oracle_check.py compare` ([matched comparisons](oracle-comparisons.md#matched-comparisons)). The plan must hold the view where the candidate fails first: for a smaller map, the largest editor size at the closest zoom, with a region on the surface it touches. A pass at the default size alone proves nothing about it.
3. Review the crop sheets at 1:1 device pixels, and the views at delivery scale. Do not judge across sessions from memory.
4. Record each candidate: benefit measured, views compared, **ACCEPT** or **REJECT**, and why. Keep rejected candidates in the report.

A comparison is only valid when the candidate was actually applied. When a texture is swapped at runtime for the study, release the GPU texture first so storage is re-allocated at the new size, and confirm the result looks like a softer version of the original, not a displaced or tiled one. For a texture candidate, compare texel density with screen density before rendering anything (budget from pixels: `guitar-gear-materials`' runtime texture budget reference).

The matched snapshots above judge **static image candidates** (pixel ratio, texture resolution, shadow-map resolution, geometry). **Temporal candidates** (a redraw cap for host automation, animation cadence, damping duration, meter update rate) change a motion sequence, and one final screenshot cannot validate a cadence. Check them with event and state counters, by watching the motion, by asserting the final value, the trailing update and the return to idle, and with a recorded frame sequence only where that is useful; video infrastructure is not required.

Two accepted changes that are easy to misclassify:

- **Cached shadow maps** are pixel-identical while their stated preconditions hold. Verify that the shadow result matches the uncached one and that a moving caster invalidates the cache.
- **Coalesced host-driven redraws** are visual-equivalent and temporally coalesced, not pixel-identical as a motion sequence: fewer intermediate frames are drawn. Verify that every state update is applied and the latest value wins; that the motion is acceptably smooth and no transition the product needs shown is skipped; that a trailing frame is drawn and the final pose matches the authoritative state; and that the scheduler returns to idle.

Record the class of each accepted change (the equivalence classes of `juce-plugin`'s performance investigation reference). A worked set of rejected candidates (texture resolution, shadow maps, transmission resolution, geometry reduction that kept positions but broke shading normals, a timing harness artefact) is recorded in the rejected-approaches section of `juce-plugin`'s WebView memory reference.

## Asset totals versus frame measurements

| Kind | Suggested method and scope |
|---|---|
| Static asset | Parse the GLB JSON chunk: count `nodes`, `meshes`, material definitions, textures/images and primitive/accessor references. For triangle-list primitives use index accessor `count / 3`, or POSITION accessor `count / 3` when nonindexed; handle strip/fan modes explicitly and exclude points/lines. Report unique mesh totals separately from scene-instance-expanded totals: count each referenced mesh primitive once per rendered scene-node instance, including repeated mesh references under different node transforms. State the selected scene and visibility policy before frame-specific culling; transforms alone do not change triangle counts. Decode/inspect image dimensions separately. |
| Specific rendered frame | Read `renderer.info.render.calls` and `renderer.info.render.triangles` after rendering a named camera at recorded size/DPR/visibility. For multiple passes, control/reset statistics explicitly and report per-pass or full-frame totals. Culling, instances, material groups and shadows affect these values. Draw calls are not an intrinsic GLB property. |
| Runtime allocation | `renderer.info.memory` counts tracked geometries/textures, not complete GPU bytes. Estimate image storage separately; use platform instrumentation for actual memory/GPU measurements and disclose its scope. |
