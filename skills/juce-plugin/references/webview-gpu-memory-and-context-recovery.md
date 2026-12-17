# WebView GPU Memory, Renderer Lifetime and Context Recovery

How to measure what a WebGL editor costs in the target WebView, who owns and frees each GPU resource, how to release CPU copies of data the GPU already holds, and how to stay recoverable after a context loss. **Measure at the first WebView integration**, against a per-editor budget the owner states for the product, and again around every change made here. Memory found late is found at its largest: one editor held nearly 3 GB before anyone measured it. Establish the measurement before choosing a technique.

**Evidence.** Two three.js editors in JUCE 9 WKWebViews on macOS, one machine each: case study B (0.185; the releases and the recovery, qualified with byte-identical views and host tests) and case study D (0.187; attribution and probe targets). WebView2 and WebKitGTK were not measured. A statement is Measured there unless marked **Version-dependent**, **Heuristic**, **Project decision** or **Untested**. Figures and rejected experiments are in the [case studies](performance-and-memory-case-studies.md), which are optional reading.

## Contents

- [Measure memory the way WebKit spends it](#measure-memory-the-way-webkit-spends-it)
- [Who owns what](#who-owns-what)
- [What a probe bake leaves behind](#what-a-probe-bake-leaves-behind)
- [Create, destroy, create again](#create-destroy-create-again)
- [Release decoded images after upload](#release-decoded-images-after-upload)
- [Release vertex arrays after upload](#release-vertex-arrays-after-upload)
- [WebGL context loss and recovery](#webgl-context-loss-and-recovery)
- [Separate phenomena](#separate-phenomena)
- [Rejected approaches and attribution lessons](#rejected-approaches-and-attribution-lessons)
- [Acceptance checklist](#acceptance-checklist)

## Measure memory the way WebKit spends it

**RSS is not enough.** A WebGL page's largest allocations are GPU-private surfaces (textures, render targets, shadow maps). On macOS they are charged to the physical footprint's graphics line and barely move RSS.

`scripts/process_footprint.py sample` writes a time-stamped footprint series of the processes a test host starts, with the machine's load beside each row and the host's `MARK` lines as marks. `scripts/renderer_check.py` judges the report built from it (memory, cycles, start-up, pacing) against a plan, and refuses short, unsettled or hidden-session measurements. `--help` gives each format.

1. **Write the plan and the owner's limits first**, from the product's contract: instance counts, open/close and context-loss cycles, start-up stages, interactions. Several instances and context loss are left out only with a recorded reason. The limits are yours to obtain from the owner: one editor, several editors together per count, growth per cycle (0 is a limit), start-up, the longest stall. The tools state no ceiling. Without its limits a report is MEASURED: complete, not accepted, and a non-zero exit.
2. **Sum the footprint of every process the editor owns** (WebContent, GPU and Networking helpers, by process id). One surface can be charged to both the WebContent and the GPU process: never add the two halves as separate savings. Count the Networking helper without attributing it to the page. The sampler selects by name and start time, which does not prove the host owns a process: close other WebView applications and check each row's process list against what the host created.
3. **Take a series, not a snapshot**, from ready until settled, and report the settled figure and the transient apart. A load or a reload peaks well above steady state for seconds.
4. **Measure an instance ladder** (1, 2, 4 where a host opens several). Each editor can have its own content process; do not assume WebViews share textures.
5. **Estimate, then free and read.** List what the page holds (the census below) and estimate each class: width × height × bytes per texel × 4/3 with mipmaps, × samples for a multisampled target. Then, in the living page, free one class at a time, hold each step for seconds, mark it, and read the step. What nobody listed is the finding: in case study D it was over a quarter of the editor ([probe bake](#what-a-probe-bake-leaves-behind)). A second bake or rebuild is not a neutral probe: it leaves its own residue.
6. **Compare builds alternately in one session** (A, B, A, B; a fresh host process each; same window size and sampling time). Cross-session figures drift.
7. **Measure in a visible, unlocked session** with the windows unoccluded, recorded per row ([windowed lifecycle testing](webview-ui.md#windowed-lifecycle-and-visible-window-testing)).
8. **Keep outliers and repeat them.** Garbage collection alone moved other content memory by up to 190 MB between identical variants.

```js
// The census: what three.js says it holds, from its public API. Call it from the test tool, not in the product.
function census(renderer, scene) {
  const sources = new Map();
  scene.traverse((o) => { for (const m of [].concat(o.material ?? [])) for (const v of Object.values(m))
    if (v?.isTexture) sources.set(v.source.uuid, { w: v.image?.width, h: v.image?.height, image: v.source.data?.constructor.name }); });
  return { ...renderer.info.memory, programs: renderer.info.programs.length, sceneTextures: [...sources.values()] };
}
```

- `renderer.info.memory.textures` above the number of scene textures means textures the scene does not reference: environments, probes, shadow maps, targets. three.js keeps no list of render targets, so they are found by step 5.
- `image` is the decoded class the WebView kept. three.js chooses its image path from the user agent, and an embedded WKWebView is not "Safari" to it (**Version-dependent**): read it in the target WebView instead of assuming.
- Memory and start-up measured in a desktop browser do not carry over to the WebView.

Start-up by stage and frame pacing are measured the same way: [performance investigation](performance-investigation.md#start-up-and-frame-pacing).

## Who owns what

Every GPU resource has one owner with a dispose path. After teardown in a living page the census returns to its floor; if it does not, an owner is missing.

| Resource | Made by | Freed by |
|---|---|---|
| Model geometry, materials, textures | the loader | the page: `geometry.dispose()`, `material.dispose()` and each `texture.dispose()`. Disposing a material leaves its textures |
| Cloned or patched materials, canvas textures | the page | the page, once per clone. A resource shared by several owners is freed by the last |
| Environment | `PMREMGenerator` | the page disposes the returned target; the generator's `dispose()` frees only its own internals. The source image, and any GPU copy three.js made of it, can go once the bake is done |
| Reflection probes, other render targets | the page | the page: the target's `dispose()` also frees its textures |
| Shadow maps | each shadow light | `light.shadow.dispose()` |
| Transmission target, one per camera | the renderer | `renderer.dispose()` only, as measured ([below](#what-a-probe-bake-leaves-behind)) |
| Renderer, programs, context | the page | `renderer.dispose()`, then drop the canvas |
| Listeners, timers, pending frames, open gestures | the page | one idempotent teardown ([rendering and lifetime](threejs-rendering-lifetime.md#rendering-threading-and-lifetime)) |

Decoded images and vertex arrays are CPU copies the loader keeps for the editor's whole life; releasing them early is optional and has preconditions (below).

## What a probe bake leaves behind

**Measured once, Version-dependent (three.js 0.187).** With any transmissive material in the scene, the renderer keeps one transmission target (multisampled, half float, sized by the drawing buffer) for every camera that has rendered. `PMREMGenerator.fromScene` makes a new camera per call, so every baked probe leaves a target that is never used again and that only `renderer.dispose()` frees. In case study D these were about a fifth of one editor's memory, absent from any texture inventory.

- **Detect it**: the remainder of step 5; `renderer.info.memory.textures` rising with each bake; a second bake in a living page raising the footprint.
- **Release the targets made during the bake**, afterwards. Pixels do not change (byte-identical views), but it leans on three.js internals: have the page report how many it released, and fail the test on zero after an upgrade.
- **Or hide transmissive meshes from the probe passes.** Public API only, but the probes' content changes: a thresholded comparison and the owner's decision.
- **A setting whose change is byte-identical was not applied.** `PMREMGenerator` bakes 256 px at least whatever is asked (**Version-dependent**), and a probe size was documented wrongly for two phases because nobody saw that reducing it changed nothing.

## Create, destroy, create again

- **One idempotent teardown**, reached from page hide, editor destruction and failure: cancel frames and timers, end open gestures, remove listeners, dispose what the page owns, dispose the renderer.
- **Repeat it in one living host process** (the plan's cycles): footprint and helper count after each settled close. The first cycle pays for caches; growth after the second is kept per cycle. Close during a load, a loss and a recovery too.
- **A context-loss cycle is judged on what came back**, not on its footprint: after each loss, views compared with the same views before it, and parameter values read from the host compared with those before it. `renderer_check.py` needs both counts per cycle.
- **A loss that nobody observed is not a recovery.** An editor that was never interrupted matches itself. The measuring code puts its own `webglcontextlost` and `webglcontextrestored` listeners on the canvas and reports, per cycle, how many of each it received (`losses_observed`, `restorations_observed`); the editor's own word does not count. `renderer_check.py` refuses a report without them, answers INSUFFICIENT for a cycle with no observed loss or with counts that are not one loss and its restoration, and FAIL when the context was not restored.
- **Set-up must survive being run twice.** Code that patches shared library state (shader chunks, prototypes) and then refuses its own patch stops a second editor in the same page, and stopped a measurement.
- **Check the harness before the product.** A test host that creates WebViews in a loop without draining an autorelease pool per iteration keeps every closed WKWebView alive, and measures its own leak ([lifecycle controls](webview-ui.md#windowed-lifecycle-and-visible-window-testing)).
- **Idle draws nothing.** On-demand rendering is part of the lifecycle: count frames while nothing changes (the `frames` section of `interaction_check.py`, `guitar-gear-qa`).

## Release decoded images after upload

**Problem.** After three.js uploads a texture, the decoded image stays referenced by `texture.source.data` for the editor's whole life.

**Conditions.** The decoded image is an `ImageBitmap` (check `image` in the census). Where it is an `HTMLImageElement`, `close` does not exist and nothing is freed.

**Mechanism (Version-dependent, 0.185).** three.js keeps one WebGL texture per `Source` **and texture-parameter cache key** (wrap, filters, anisotropy, formats, mipmaps, premultiply, flip-Y, colour space). It uploads from `source.data` when the source version changes or a new cache key appears, then calls `texture.onUpdate(texture)`. GLTFLoader clones a texture (same `Source`) for another sampler, `texCoord > 0` or a texture transform, and a clone with another cache key needs a second upload from the same `Source`.

**Preconditions:**
- each `Source` reaches the GPU under exactly one cache key (audit the GLB: images, textures, samplers, `texCoord`, transforms);
- every cache-key field is set before the first render and never changed;
- nothing sets `texture.needsUpdate` or `source.needsUpdate` later, and nothing else reads the pixels;
- a recovery that does not need three.js to re-upload exists ([below](#webgl-context-loss-and-recovery)).

```ts
// Shipped in the case study (three 0.185.1), run on the loaded glTF scene before the first render.
// Valid there: 15 images, 24 glTF textures, 1 sampler, no texCoord > 0, no texture transforms,
// so GLTFLoader returns one Texture (one Source, one cache key) per image.
gltf.scene.traverse((node) => {
  if (!(node instanceof Mesh)) return;
  for (const material of Array.isArray(node.material) ? node.material : [node.material])
    for (const value of Object.values(material))
      if ((value as Texture)?.isTexture)
        (value as Texture).onUpdate = (t: Texture) => (t.source.data as { close?: () => void })?.close?.();
});
```

For a `Source` under several cache keys (**Untested**), close only after the last has uploaded, or leave it open.

**Verify:** the audit, recorded with the asset hash; the footprint, alternating with and without the release (the graphics line falls by about the decoded size); byte-identical views in the real WebView at the closest zoom and largest size, covering every material; `renderer.info.memory.textures` unchanged; no console errors.

**Failure modes.** A texture closed before its upload renders black. A second cache key, a later `needsUpdate` or a changed sampler re-uploads from a closed bitmap. A context restore makes three.js re-upload everything.

**Not when** the editor relies on three.js's in-place context restore, textures are updated or re-parameterised at run time, or several renderers share a texture.

## Release vertex arrays after upload

**Problem.** GLTFLoader builds each `BufferAttribute` as a typed-array **view** into the GLB's single binary `ArrayBuffer`. One surviving view keeps the whole buffer alive.

**In this order:**
1. Compute what needs CPU positions **first**: bounding boxes and spheres.
2. Give every mesh that is raycast against (hit proxies, picking targets) an **independent** copy: `attribute.array = attribute.array.slice()`.
3. For every other non-interleaved attribute and index, drop the array once three.js has uploaded it (`onUpload`).

```ts
// Shipped in the case study (three 0.185.1), before the first render. Interleaved attributes are
// skipped (they share one InterleavedBuffer); morph targets and skinning were not present.
gltf.scene.traverse((node) => {
  if (!(node instanceof Mesh)) return;
  const g = node.geometry as BufferGeometry;
  g.computeBoundingBox(); g.computeBoundingSphere();
  const attributes = [...Object.values(g.attributes), ...(g.index ? [g.index] : [])]
    .filter((a) => !(a as InterleavedBufferAttribute).isInterleavedBufferAttribute) as BufferAttribute[];
  if (node.name.startsWith('HIT_')) for (const a of attributes) a.array = a.array.slice();
  else for (const a of attributes) a.onUpload(function (this: BufferAttribute) { (this as { array: unknown }).array = null; });
});
```

**What breaks after release:** raycasting and CPU picking on released meshes; `computeBoundingBox`/`computeBoundingSphere`, `computeVertexNormals` and tangents; `clone`, `toJSON`, merging; any later `needsUpdate` on the attribute; CPU morph or skinning work; and a context restore (`TypeError: null is not an object (evaluating 'c.byteLength')` in WKWebView).

**Verify:** the footprint, alternating; hit-testing on every proxy; no geometry missing at any camera preset. Interleaved, morphed and skinned attributes were not exercised. Both releases remove what three.js needs to restore a context in place: use them only with a recovery that rebuilds from the original assets, or document the editor as unrecoverable after a loss.

## WebGL context loss and recovery

**Do not assume three.js recovers in place.** With nothing released, a forced loss left the environment and probe reflections black: three.js re-initialised its GL state and did not rebuild the PMREM environment, the probes or the cached shadow maps. With the CPU copies released, its restore path threw on the freed data. A page that pre-renders derived GPU state needs its own rebuild; the one qualified here is a **guarded page reload**, which reuses the start-up path that is already qualified ([options considered](performance-and-memory-case-studies.md#recovery-options-considered)).

**The sequence** (the values are project decisions):
1. Listen for `webglcontextlost` on the canvas and call `event.preventDefault()`, which tells the browser a restore is wanted.
2. Enter a `lost` state and stop scheduling frames (no render touches the invalid context). Show a short status.
3. Start a timeout (10 s in the case study). Whichever comes first, `webglcontextrestored` or the timeout, leaves `lost`; the other becomes a no-op. One recovery per loss.
4. Check the reload guard (below). If it refuses, show a manual instruction and stop.
5. Save transient presentation state, such as the camera, to `sessionStorage`. It is not plug-in state; never add it to the serialized processor state.
6. `location.reload()`. The old document's `pagehide` disposes its subscriptions, ends open gestures and stops timers.
7. The new document starts exactly like a freshly opened editor: assets load, the environment, probes and shadows are rebuilt, the decoded images and vertex arrays are released again.
8. It asks the processor for every value (for example a native `requestParameterSync` that calls each attachment's `sendInitialUpdate()`; [state ownership](threejs-webview-ui.md#state-ownership-and-runtime-structure)), the preset list and current program, and the meter status.
9. It restores the saved camera once and deletes it.

```ts
// Case-study guard: at most 3 reloads in 60 s per WebView session. No sessionStorage means no guard,
// so no reload: the editor shows the manual instruction instead of risking a loop.
const RECOVERY_KEY = 'app.graphicsRecovery', CAMERA_KEY = 'app.camera';
function guardedReload(scene: Scene) {
  try {
    const now = Date.now();
    const log = (JSON.parse(sessionStorage.getItem(RECOVERY_KEY) || '[]') as number[]).filter((t) => now - t < 60000);
    if (log.length >= 3) { scene.fail(); return; }        // 'Graphics context lost. Close and reopen this editor.'
    sessionStorage.setItem(RECOVERY_KEY, JSON.stringify([...log, now]));
    sessionStorage.setItem(CAMERA_KEY, JSON.stringify(scene.cameraState()));
  } catch { scene.fail(); return; }
  location.reload();
}
```

**States.** `initializing → ready → lost → recovering → (reload)`, plus `failed` (manual reopen) and `disposed` (page hide or editor close). The loss handler ignores events in `disposed` and `failed`; recovery acts only from `lost`; disposal clears the timer and removes the listeners. A reload discards the old document, so no old callback can reach a new renderer.

**Host safety.** The processor stays authoritative:
- **The reload must send nothing.** The new page reads values; it never writes defaults or remembered values. Verify that the host's end state equals what the host set, with non-default values, through two losses.
- **Automation during recovery.** Drive every parameter from the host through the losses; after recovery, page = host for every parameter.
- **Presets.** Read the current program from the host after the reload; a host program change during a loss must show up.
- **Gestures.** A gesture open at the loss must end exactly once. In the case study the page's `pagehide` disposal ended it: the host saw 1 begin and 1 end, the end at the reload. `pagehide` is a page event, so test it on every backend; keep the [native gesture cleanup](webview-ui.md#gesture-cleanup-on-editor-destruction) for editor destruction as well.
- **Several editors.** Each WebView has its own `sessionStorage` and guard; every editor recovered independently with 2 and 4 instances open.
- **Closing during a loss or a reload.** 20 / 20 closes in each phase left no WebContent process alive.
- **Reopen after `failed`.** A reopened editor is a new WebView session with a clean guard.

**Adapting it.** Choose the timeout, guard counts and message for the product. Carry only presentation state. If start-up is slow the reload is a visible blank for that long, and its memory transient adds up when several editors recover at once: measure both.

**Limitations.** Only forced losses were tested: a real GPU reset was not produced, and WebKit helper processes must never be killed to provoke one. The forced losses ran in debug builds. A lock of several minutes with the display asleep, and display disconnect, were not covered.

## Separate phenomena

Keep these apart in reports and fixes:
- **[Locked-screen WebKit helper accumulation](webview-ui.md#windowed-lifecycle-and-visible-window-testing):** WebKit keeps closed views' WebContent processes while the display is asleep and the screen locked. Releasing decoded images does not touch it, and context recovery does not fix it.
- **[JUCE 9.0.3 native-integration retention](webview-ui.md#wkwebview-teardown-on-macos-juce-903):** a small in-process leak per closed editor, fixed by removing the script handler. Context recovery does not fix it.
- **Resource retention (this reference):** CPU copies of uploaded data held for an open editor's lifetime.

## Rejected approaches and attribution lessons

The experiments and their figures are in the [case studies](performance-and-memory-case-studies.md#rejected-approaches). What they taught:

- **Separate work eliminated from work moved.** Removing a start-up stage that was mostly first-use shader compilation and upload moved that work to the first frame.
- **Region close-ups at the largest size and closest zoom** catch what full views miss; a normal map can carry a highlight no base-colour check sees; a weak light can still own the contact shadows.
- **Half-resolution maps, a half-resolution transmission target and a dropped fill-light shadow were each rejected on pixels**, as was a geometry reduction that passed position audits: audit shading normals inside faces, per part family.
- **Measure before keeping even an obviously redundant step's removal.**
- **Synchronous GPU waits distort the frames that follow them**: a "first orbit stall" was the harness's own.
- **Transmission and GPU-compressed textures are owner decisions**, not optimizations: each trades the approved look or the architecture for memory.

## Acceptance checklist

- [ ] A plan with the owner's limits, for one editor and for several together; `renderer_check.py` PASS (MEASURED is not acceptance) for memory, cycles, start-up and pacing in the target WebView, visible session.
- [ ] Footprint summed over the editor's processes, as a series, per instance count, alternating builds.
- [ ] Each class of resource freed and read against its estimate; the remainder explained.
- [ ] Every resource in the ownership table has its dispose path; census back to its floor after teardown; repeated cycles flat.
- [ ] GLB audited for shared sources and cache keys before releasing images; hit and picking meshes identified before releasing arrays.
- [ ] Byte-identical (or thresholded) views in the real WebView before and after each change, at the closest zoom and largest size.
- [ ] Forced context loss with the releases in place: recovery or a documented manual fallback; no loop; camera, parameters, preset, meter and gestures checked against the host; close during loss and recovery, reopen after failure, several editors, automation through the loss; repeated recovery with a footprint series.
- [ ] Real-time and host gates unchanged; failed and harness-fault runs preserved and classified.
