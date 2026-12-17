# Interactive 3D guitar-gear plugin UI

Use for Blender-authored amps, pedals and rack gear rendered with Three.js in JUCE 9. This reference owns runtime/control architecture. [WebView integration](webview-ui.md) owns CMake, native APIs and offline serving; [runtime export](../../guitar-gear-modeling/references/runtime-export.md), [PBR translation](../../guitar-gear-materials/references/runtime-pbr.md), [camera translation](../../guitar-product-render/references/runtime-presentation.md) and [runtime QA](../../guitar-gear-qa/references/runtime-qa.md) own their respective asset stages. Approve and freeze the appearance before optimizing it.

Do not overfit this architecture to amplifiers. Pedal footswitches, rack rotary selectors, alternative patch jacks, LED rings and meters use the same bindings and derived-state rules. Choose boolean, discrete or continuous semantics from the actual control contract; real independently routed patch ports must not be collapsed merely because alternative amp inputs use one choice.

## Minimal project layout

```text
GuitarGearPlugin/
├── CMakeLists.txt
├── Source/
│   ├── PluginProcessor.h/.cpp
│   └── PluginEditor.h/.cpp
├── blender/
│   ├── gear_master.blend
│   └── gear_juce.blend
└── web/
    ├── package.json
    ├── package-lock.json
    ├── index.html
    ├── src/
    │   ├── main.ts
    │   ├── parameters/        # registry, mock/JUCE bindings
    │   └── three/             # scene, controls, hits, invalidator
    ├── assets/
    │   ├── gear.glb
    │   ├── runtime_manifest.json
    │   └── runtime_camera_presets.json
    └── dist/                  # generated HTML/JS/CSS/assets
```

Export the derivative to `web/assets`; the frontend build copies required runtime assets into `web/dist`. CMake depends on frontend sources, lockfile and input assets, builds `dist`, then embeds its outputs with `juce_add_binary_data`. The editor resource map serves those outputs; master/derivative Blender files stay out of BinaryData. The manifest may be validation-only. Reuse an existing equivalent layout rather than reorganizing a working project.

## Implementation sequence

Follow this order, reusing accepted artifacts and existing implementations at each phase. These are the engineering tasks of the runtime pipeline, whose phases, gates and owner acceptances are in the `guitar-gear-qa` skill (`references/runtime-pipeline.md`), which decides where the two differ: steps 1 to 8 are its phase A; 9, 14 and 15 its phase B; 16, with the host gate of runtime QA, its phase D. Steps 10 to 13 are a thin slice through the target WebView and one host, made early on purpose: they give phase A its smoke test and first memory figure, and they are not the production qualification. Optimization, phase C, starts only after the look is accepted.

1. Inspect Blender source and protect the accepted master.
2. Create a runtime/export collection in a derivative file.
3. Build semantic hierarchy and control pivots.
4. Create/verify simple hit targets.
5. Consolidate static geometry and flatten printed graphics.
6. Translate/bake materials to glTF PBR.
7. Export GLB with metadata and verify a fresh load.
8. Build a standalone Three.js validation app.
9. Add generic parameter bindings using mock state.
10. Embed the same frontend into JUCE WebBrowserComponent.
11. Serve local production resources; prove offline loading.
12. Connect one parameter end-to-end, such as Gain or Bass.
13. Verify DAW recording, playback and state restoration for it.
14. Generalize to all controls using metadata and the same bindings.
15. Add the product's physical semantic controls: discrete switches, pull knobs, input jacks and any derived mechanical/LED/plug state.
16. Profile an instance ladder (such as 1, 2, 4, 8), idle rendering, the active cases (audio playing, manipulation, host automation) and editor cleanup.

Do not repeatedly optimize the asset after its browser gate passes. Profile the actual host before pursuing compression, more atlases or geometry reduction, and attribute the cost first: the figure a host reports may not include the editor at all ([performance investigation](performance-investigation.md)).

## State ownership and runtime structure

```text
DAW ↔ APVTS ↔ WebView relay/attachment ↔ ParameterBinding ↔ Three.js
              ↓
         DSP parameter reads
```

APVTS owns plugin parameter truth. Three.js represents it. Avoid a second channel/power/input state in the frontend. Scene controllers should not import JUCE; keep the native dependency in the binding/environment adapter.

Reuse small components with these responsibilities (names are illustrative):

| Component | Responsibility |
|---|---|
| ParameterRegistry | One binding per supported parameter ID; reject missing/duplicate registrations |
| MockParameterBinding / JuceParameterBinding | Same normalized value/gesture/subscription contract, different backend |
| AmpKnobController | Metadata, rest pose, absolute angle, calibration |
| AmpSwitchController | Discrete choice snapping and absolute poses |
| AmpIndicatorController | Derived per-instance lens/emission state |
| HitTestController | Proxy-only raycast, pointer capture and gesture lifecycle |
| CameraController | Presets, orbit constraints, resize |
| RenderInvalidator | Coalesced redraw requests and idle/visibility lifecycle |

```ts
interface ParameterBinding {
  readonly id: string;
  getNormalisedValue(): number;
  beginGesture(): void;
  setNormalisedValue(value: number): void;
  endGesture(): void;
  subscribe(callback: (value: number) => void): () => void;
}
```

Reject non-finite inputs and clamp normalized values to [0, 1]. Define subscriptions to immediately publish the current value and then publish backend changes. Mocks own defaults only in standalone browser mode. In JUCE mode require the expected relays and fail visibly if absent; never silently fall back to mocks inside a broken plugin editor.

Create bindings/subscriptions, request current attachment state, then apply it to controls. JUCE slider properties/range may arrive asynchronously; listen to both properties and value changes so normalized readings update correctly. Do not write frontend defaults into APVTS. If explicit resynchronization is needed, expose a small native `requestParameterSync` function that invokes each attachment's `sendInitialUpdate()` on the message thread after frontend listeners are ready. Repeat on editor reload/reopen. The native bridge's initial-state request remains useful; the handshake closes startup timing gaps.

## Controls, displays, hit regions and accessibility

Read for phase-B work: [controls, displays, hit regions and accessibility](threejs-interaction.md). It covers absolute controls and pointer UX, physical controls with one logical state, dynamic displays, hit regions, tooltips and focus that follow the camera, and accessible physical controls.

## Rendering, threading and lifetime

Read for render-loop, lifetime and performance work: [Three.js/WebView UI: rendering, threading and lifetime](threejs-rendering-lifetime.md#rendering-threading-and-lifetime).

## Failure diagnosis

| Symptom | First check |
|---|---|
| Knob orbits instead of rotating | Shaft origin, semantic parent and local axis |
| Knob drifts under automation | Incremental transforms instead of rest-based absolute mapping |
| Editing spins the whole amp | Orbit handler started before control capture/disable |
| Clicking is frustrating | Missing/undersized proxies, camera/canvas coordinate mismatch |
| Display content stays put, floats or shows through a knob when orbiting | A page overlay: [draw it on the display's surface](threejs-interaction.md#dynamic-displays) |
| Display blank or garbage after a resize | Canvas resized after its texture was created |
| Camera looks at the origin at load, or every orbit is tilted | OrbitControls built before the target was set, or with a tilted `camera.up` |
| Hit regions, tooltips or focus ring wrong in a rotated view or at a large editor size | Placed for the layout camera, or a page style clamps the canvas: [place them from the camera in use](threejs-interaction.md#hit-regions-tooltips-and-focus-follow-the-camera) |
| Hundreds of runtime nodes | Grip ribs, ticks and source construction leaked into export |
| Slow editor opening | GLB parse time, decoded textures, resource copies and frontend startup measured separately |
| Editor memory high, RSS looks modest | GPU-private memory: measure the [physical footprint](webview-gpu-memory-and-context-recovery.md#measure-memory-the-way-webkit-spends-it); decoded images and GLB buffers kept after upload |
| Black environment or reflections after a context restore | three.js does not rebuild PMREM, probes or cached shadows; [recover by rebuilding](webview-gpu-memory-and-context-recovery.md#webgl-context-loss-and-recovery) |
| `byteLength` `TypeError` or blank editor after a context restore | CPU sources released after upload; three cannot re-upload them |
| GPU busy while idle | Unconditional loop, damping never settles, redundant invalidations |
| Host performance meter high and the 3D editor is suspected | Establish what that meter measures; compare the audio callback with the editor closed and open before touching the frontend |
| CPU while audio plays and nothing moves | Meter repaints; count frames and bridge messages, then see streaming visual data |
| Orbit costs as much as a moving knob | Shadow maps redrawn every frame although nothing that affects them changed |
| Automation playback keeps the scene at display rate | Host-driven changes drawn once per event |
| Scene ends one step behind after automation or a preset load | Coalesced redraws without a trailing render |
| DAW disagrees with visuals | Frontend defaults overwrite host state or initial properties/state never synchronized |
| Strange automation | Nested/missing begin/end gestures or unsnapped choices |
| Impossible power/channel state | Separate authorities for one physical three-state switch |
| High/low jacks disagree | Independent booleans instead of one input choice |
| Pulling a knob changes its setting | Rotation and pull share one transform/controller instead of parent/child state |
| Coupled levers disagree | Duplicate parameters or local visual state instead of multiple subscribers to one binding |
| Blender/runtime material mismatch | Unsupported graph, missing bake, wrong texture channels/color space |
| Chrome looks black | No useful runtime environment reflections |
| Grille flicker/moiré | Fine weave signal, alpha sorting, sampling/mip behavior |
| Chrome browser works, plugin fails | Backend support, packaged routes/MIME, CSP or missing local decoder; test actual WebView |
| Grille/labels disappear only in plugin | Embedded image `blob:` URLs blocked by CSP; inspect console before editing the GLB |

## Acceptance and sources

Use the [runtime QA checklist/report](../../guitar-gear-qa/references/runtime-qa.md) for before/after asset metrics, every discrete state, visual automation playback, editor/plugin/DAW restore and instance-ladder measurements. Preserve existing knob bindings, camera presets, mock mode and embedded mode. Do not claim visual restore from a C++ serialization test alone.

API guidance checked against JUCE 9.0.1 and Three.js documentation; inspect pinned project versions before copying APIs. References: [JUCE WebSliderRelay](https://docs.juce.com/master/classjuce_1_1WebSliderRelay.html), [Three.js rendering on demand](https://threejs.org/manual/en/rendering-on-demand.html), [resource disposal](https://threejs.org/manual/en/how-to-dispose-of-objects.html), [GLTFLoader](https://threejs.org/docs/#GLTFLoader).
