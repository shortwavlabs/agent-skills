# Performance and Memory: Case Studies

Optional reading for [GPU memory, renderer lifetime and context recovery](webview-gpu-memory-and-context-recovery.md) and [performance investigation](performance-investigation.md): the figures behind their rules and the experiments that were turned down. One machine each, macOS on Apple silicon, WKWebView; not expectations for another plug-in, and no figure here is a limit or a recommended size.

## Case study B: releases and recovery

A three.js 0.185.1 pedal editor in a JUCE 9 WKWebView, debug and release VST3/AU builds. Context losses were forced with `WEBGL_lose_context`.

| Finding | Result |
|---|---|
| Approved page, 1 editor (summed helper footprint) | about 1.33 GB |
| Both releases below plus recovery, 1 editor, same session | about 1.04 GB (median 1,037 vs 1,331 MB) |
| Net saving | about 294 MB (22 %) |
| 8 editors, the same two releases without recovery | 8,435 / 8,397 → 6,065 / 6,090 MB (about −28 %) |
| Recovery reload transient | about +600 MB for under 2.5 s, then about +150–270 MB (mostly the GPU process) for about 10 s |
| Repeated recovery | no accumulation over 5 cycles and two 8 s losses, same WebContent process |
| Visual fidelity | 45 / 45 WKWebView views byte-identical to the approved page |

- Removing two 32 MB shadow maps moved helper RSS by about 10 MB and the footprint by 80 MB.
- Freeing the decoded images lowered the WebContent and the GPU process by about 174 MB each, the size of the decoded copies.
- The GPU process held about 480 MB for about 10 s after a load, then trimmed to about 275 MB: a snapshot inside that window reads 200 MB high.
- Between two sessions the host's callback p50 rose by about 1.3 points for both builds alike, which is why builds are compared alternately in one session.
- One four-editor run measured the GPU process at 779 MB against 315 to 329 MB in the other three. Four further runs did not reproduce it; it stays unexplained.
- Decoded images: footprint 1,320–1,333 → 1,026–1,037 MB per editor (−296 MB median); graphics −349 MB; 45 / 45 views byte-identical; load time unchanged. The asset had 15 images, 24 glTF textures, 1 sampler, no `texCoord > 0` and no texture transforms.
- Vertex arrays: −40 MB alone; the GLB's 39 MB buffer no longer pinned.
- Without the releases and without the reload, three.js's own restore left 8 forced views differing from the approved image on 86–98 % of pixels.
- Recovery: every forced loss recovered without reopening the editor; 45 / 45 views byte-identical afterwards; camera exact; 10.0 s timeout reload; the guard stopped at the fourth loss inside 60 s; meter and preset resumed; 20 / 20 closes during a loss and during a reload left no WebContent process; the reload transient was about +600 MB for under 2.5 s; four editors recovering at once peaked at 3,867 MB helper RSS against 3,435–3,535 MB idle. Minimize, hide, display sleep and a lock / unlock caused no loss.

### Recovery options considered

| Option | Decision |
|---|---|
| Rebuild renderer and assets in place | **Rejected:** costs the same as a reload (GLB and HDRI fetch, decode, upload, environment, probes, shadows), and every subsystem holding scene references (controls, hit-testing, meter, camera UI) must be re-wired and guarded |
| Keep the CPU sources so three can restore | **Rejected:** gives back the memory saving, and three still does not rebuild derived state |
| **Guarded page reload** | **Validated:** reuses the page's own startup path, which is already the qualified path |

### Rejected approaches

Each was judged against byte-identical or thresholded WKWebView views.

| Candidate | Outcome | Lesson |
|---|---|---|
| Remove reflection probes (attribution) | load 672 → 358 ms, but the first render was only ~118 ms earlier | The first probe bake (314–326 ms) was mostly first-use shader compilation and upload; a second bake took 22–24 ms. Separate work **eliminated** from work **moved** to the first frame |
| Half-size base colour and normal maps for four low-information images | **Rejected:** the ivory stripe's edge where it wraps onto the sides softened (13 views) | Region-specific close-ups at the largest size and closest zoom catch what full views miss |
| The same without the enclosure base colour | **Rejected:** the enclosure normal shapes the knob top-edge highlight band; the ivory diagonal moved (3 views) | A normal map can carry a highlight no base-colour check sees |
| No shadow map for a 0.06-intensity fill light | **Rejected:** contact shadows around raised details at the closest zoom (4 views) | A weak light can still own the contact shadows |
| Half-resolution transmission target for the LED glass | **Rejected:** LED lens and nearby views (27 views) | — |
| Build the studio environment once instead of twice; ask for host values during the GLB load | **Rejected:** no measured gain (the first frame was not earlier) | Measure before keeping even an obviously redundant step's removal |
| Geometry reduction (an earlier asset) | **Rejected** after it passed position audits within 11 µm | Edge collapse minimises positional error and ignores shading normals: interpolated fillet tilt across large triangles left a dark band on knob skirts and fine lines on knob flutes at the closest zoom. Audit normals at points **inside** faces, not only at corners, and reduce per part family; a global triangle target can damage exactly the glossy parts that matter (geometry fidelity, `guitar-gear-modeling`) |
| The ~200 ms "first orbit stall" | a **harness artefact** | It was the first animation frame after ~90 synchronous `gl.finish()` measurement frames. A user's first orbit measured 18–22 ms. Synchronous GPU waits distort the frames that follow them |
| LED glass (`KHR_materials_transmission`) | **unresolved trade-off** | It costs about 77 MB and a second opaque pass (draw calls 80 → 40 without it), but cheaper techniques visibly changed the approved look. An owner decision, not an optimization |
| GPU-compressed textures (KTX2 with raw ASTC) | **not built** (architectural; owner decision) | Estimated about −180 MB per editor; needs an encoder, a loader, a larger asset and a backend check |

## Case study D: attribution and what a bake leaves

A three.js 0.187 pedal editor in a JUCE 9 WKWebView, with a heavier scene and many reflection probes. Nobody measured memory until the WebView integration, where one editor held 2.9 GB.

Free-and-read, one editor, the footprint of its content process read 3 to 7 s after each step:

| Step | Freed |
|---|---|
| The model's texture maps | 51 % (estimated from the inventory within 3 %) |
| The reflection probes | 6 % |
| The shadow maps | 8 % |
| Geometry buffers | none observed |
| Everything else the page held, and the context | 27 % |
| The page without a scene | 8 % remained |

- The 27 % was not in any inventory. Most of it was the renderer's per-camera transmission targets, one per baked probe; a second bake in the living page had already hinted at it by leaving a fifth of the editor's memory behind. Releasing them after the bake, giving the shadow maps a one-channel colour buffer and freeing the environment's source copies were each adopted with every oracle view byte-identical.
- The remaining editor depended on the window: about 120 MB per megapixel of canvas for the drawing buffer, its multisampling and the main camera's transmission target.
- Eight of fifteen large maps compressed to almost nothing on disk and still cost their full size on the GPU: file size is a cheap detector of over-resolved maps. None was constant, so none could become a material factor without changing pixels.
- Several editors shared nothing but the GPU process.

Start-up, WKWebView against the same page in a desktop browser:

| Stage | WKWebView | Desktop browser |
|---|---|---|
| Fetch, parse and decode | 27 % | about the same time |
| Environments | 4 % | inside the next row |
| First probe bake | 60 % | less than half the time |
| The same bake a second time in the page | half of the first | not measured |
| Fonts, first sync, first frame | 9 % | not measured |

- Half of the first bake was first-use work (programs, uploads with mipmaps); which half dominated was not separated.
- In case study B the probe bake cost a hundredth as much in total, with fewer probes and a lighter scene: its conclusion that precomputing probes is not worth it did not carry over.
- The same build read 42 and 60 frames a second an hour apart, on a machine that was busy the first time.
- A snapshot "700 ms after opening" was taken after the load had finished, because a script evaluation waits for the page's thread.
- A prototype with GPU-compressed textures failed silently (maps null, an error only in a console the harness did not read): a capture harness must fail on page errors. It was not adopted.

## Performance harness notes

From the investigation behind [performance investigation](performance-investigation.md); the figures are in the `circuit-to-dsp` skill's case study.

For a pedal plugin with a 3D WebView editor, the live callback read the same with the editor open or closed and near zero when bypassed, and the idle editor drew no frames. The figure its DAW reported was the circuit model; the editor's cost was real but in other processes. A plugin with the same symptoms can have the opposite answer: the isolations decide, not this precedent.

Nearly all of the callback was the circuit core; the oversampling filters were a few percent and host-rate work under one. The profiler put almost a third of its samples on a short state commit that was only the end of the chain.

With the engine on the benchmark thread's own stack, identical code timed up to 30 % apart depending only on the size of the process environment. Constructed as in the plugin (there, on the heap) it was stable. The lesson is to match production, not that the heap is faster. The same harness linked without link-time optimization while the plugin used it, and in interleaved runs read 4–8 % above the shipped kernel until it was built the same way. Run-to-run noise of its medians was about 3 %, which decided several candidates.

**macOS / Apple-silicon implementation example** (what the case study used; find and verify the equivalents on other platforms):

- Callback timing: a monotonic clock around `processBlock` inside an audio-device callback, with JUCE's plugin-hosting classes loading the built bundle.
- CPU accounting: per-thread CPU time for the host's own threads, and the resource-usage record by process id for the WebKit content and GPU helpers, whose ids the embedding process can read (a non-public interface: test tools only).
- Scheduling: the headless thread ran at the user-interactive QoS class to keep it on one core tier. That is an experimental control for that machine, not a model of realtime audio scheduling.
- Frame time: render, then read back one pixel so the GPU must finish before the clock stops, averaged over many frames because page timers are coarse.
- Visibility: an occluded WebView delivered no animation frames there, so the measured window was kept in front.
- Symbols: a JUCE test host crashed inside a JUCE plugin's editor until the host was built with hidden symbol visibility.
