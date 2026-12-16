# Three.js/WebView UI: controls, displays, hit regions and accessibility

Part of [Three.js/WebView UI](threejs-webview-ui.md). Read when building or changing controls, dynamic displays, hit targets, tooltips, focus or keyboard access (the pipeline's phase B).

## Absolute controls and pointer UX

Discover controls via validated `object.userData`, not one handwritten JS handler per knob. Cache each imported local rest quaternion. For the export convention defined in runtime-export, calculate:

```text
angle(u) = min_angle + u × (max_angle − min_angle)
q(u) = qRest × axisAngle(localAxis, rotation_sign × (angle(u) − rest_angle))
```

Convert degrees to radians once. Use quaternion copy/multiply from `qRest` each update, never `rotation += delta`. For switches choose the absolute entry in `state_angles` and subtract the recorded rest angle. Check 0 / 0.5 / 1 against printed markings, repeated values, axis direction and pivot stability. Do not rotate the panel scale with the knob.

Prefer vertical drag: up increases, down decreases; Shift optionally reduces sensitivity. Map pointer coordinates using the canvas bounds. On a proxy hit, disable orbit before its handler starts, capture the pointer and begin one gesture. Moves set normalized values; pointerup ends it once. One idempotent cleanup path handles pointercancel, lost capture, window blur, page teardown and editor destruction, releases capture and restores orbit. Use the shared [native gesture cleanup pattern](webview-ui.md#gesture-cleanup-on-editor-destruction) so editor destruction closes an outstanding gesture even when JS unload does not run. Each held gesture has one owner (a control's drag, the orbit, a chrome slider), and whatever moves the camera ends them all first: a view chosen while a control is held ends that drag **and its host gesture** before the camera moves (Measured with the host's gesture listener, in a test harness). Preserve existing click-cycle toggle UX when it works; bracket each cycle/select with one gesture. Double-click reset is optional and uses the actual parameter default.

## Physical controls and one logical state

Use the existing physical knob/toggle/jack/lamp as the interaction target instead of adding an unnecessary flat selector. Keep debug selectors in development. Provide accessible names and keyboard equivalents without creating duplicate authoritative state.

Define the legal state space from the actual hardware/product behavior; do not force every amplifier into the same switch model. One physical selector should normally have one boolean/choice authority. Conversely, several mechanical objects that deliberately represent one state should share one binding and have multiple subscribers, not independent parameters that can disagree.

Worked patterns (three-way selector, coupled levers, input jacks, pull/rotate knobs, header utilities, view selector): [control patterns](threejs-control-patterns.md), when the product has one.

## Dynamic displays

A display that changes at run time (a preset name, a tuner, a meter on the hardware) belongs to the model, not to the page.

- **Draw it on the surface**: a `CanvasTexture` on a mesh that is a child of the display's own node, placed from that node's geometry. The page keeps only the hit target and the accessible name. A page element over the canvas is registered with the hardware in one camera and never hidden by a knob in front of it; one passed every check made from the layout camera and was found by the owner, orbiting (Measured, case study D).
- **Export for it**: the surface as its own node with UVs, its glass as its own material (`displays` in the contract of `glb_validate.py`, `guitar-gear-modeling`).
- **Size the canvas before creating the texture**, at a fixed density in texels per millimetre of the panel, whatever the editor size and pixel ratio. A canvas resized after its first upload drew garbage or nothing (Version-dependent: three.js 0.187, Chromium).
- **A lit element under transmissive glass** goes through three.js's transmission pass: blurred, and tone-mapped with the glass (Measured once: half brightness, smeared). What worked: draw it after the glass (transparent, additive, `toneMapped: false`, no depth write, depth test on), stop that glass writing depth, and set this at each draw (`onBeforeRender`), since a replaced material drops a setting made once. Safe only while nothing else lies under that glass. Version-dependent (0.187).

## Hit regions, tooltips and focus follow the camera

- **Raycast the hit proxies** and map a hit to its control through the proxy's `control_node` metadata, not `hit.parent`: proxies may be siblings.
- **Page elements per control** (focus, accessible name, tooltip) are placed again on every camera change, on the projected outline of the control's proxy, nearer controls above farther ones; boxes computed for the layout camera are wrong in every other pose. If the region's shape clips the element, draw the focus indicator separately: a ring the element draws itself is clipped with it.
- **Tooltips** take no pointer events, stay inside the window, and hide when a rotation starts, the view changes, the pointer leaves or is cancelled, on blur and on Escape.
- **OrbitControls** (Version-dependent, 0.187): the constructor calls `update()` with the target at the origin, so set the target and call `update()` before the first frame; it orbits about `camera.up`, so set the world's up before constructing it.

Test all of it with `interaction_check.py` of `guitar-gear-qa` (its interaction tests reference), from an oblique perspective pose as well as the layout camera.

## Accessible physical controls

Canvas meshes alone do not provide accessible controls. Expose focusable DOM controls using the same ParameterBinding: native range inputs for knobs, a radio group/select for exclusive modes/jacks, and buttons for appropriate switches. A compact accessible control view or overlays may accompany the 3D view; avoid two competing focus targets for one control. Do not hide the accessible controls with `display: none` or `aria-hidden`.

Give each control a meaningful label, current value/choice, units and disabled state where applicable. Show a visible focus indicator on the corresponding hardware or accessible control. Provide predictable Tab order, arrow-key adjustment/choice selection, Home/End where appropriate, and Enter/Space activation. Focused control keys must not also orbit the camera. Route keyboard edits through the same gesture/snap path, end an active edit on blur, and reflect host automation without stealing focus. Use text/semantics as well as lamp color to expose selected states; do not announce every automation frame as a live-region update.

Acceptance includes keyboard-only access to every intended control, visible focus, no focus trap, screen-reader names/current values, and state/gesture parity with pointer operation on the actual WebView backend. Unsupported accessibility testing is NOT CHECKED, not a visual pass.
