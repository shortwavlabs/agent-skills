# GLB, Three.js and plugin UI acceptance

Use after [runtime export](../../guitar-gear-modeling/references/runtime-export.md), before embedding, and again on the final JUCE build. The Blender scene audit cannot certify GLB hierarchy, WebGL appearance or host automation. Where these gates fall in the order of work, and what a narrow change obliges you to repeat, is in [the runtime pipeline](runtime-pipeline.md).

## Asset and browser gate

- Confirm master preservation and derivative/GLB provenance. Reimport/load the final export; check units, bounds, finite transforms and normal orientation.
- Compare intended roles against the independent [validation manifest](../../guitar-gear-modeling/references/runtime-export.md#validation-manifest-example); fail duplicate interactive/proxy names in raw GLB nodes and unexpected `.001` replacements. Check parent relationships, extras, choice indices and camera preset contents. No cutters, source-library display duplicates or unneeded helpers; retain semantic parents.
- Resolve all hit targets. Reject accidental duplicate parameter registrations; deliberate multiple jack targets share one binding with different choice indices.
- Test each knob at normalized 0 / 0.5 / 1 against panel markings, including reversed axes and nonzero rest poses. Repeat the same value and revisit a pose to detect drift. Check shaft/pivot remains stationary.
- Check switch state count, label order and every physical pose; fixed nuts and scales must stay fixed. Confirm LEDs have independent material state.
- Standalone Three.js must load the GLB, orbit/zoom, select camera presets, discover `userData`, expose proxy/debug views, move knobs and switches, illuminate lamps and report runtime statistics.
- Test ray hits at actual editor size, close neighbors, maximum zoom and all relevant presets. Proxy-only raycasting must work while proxies are hidden from production rendering.
- Compare Blender/runtime views with matched framing at native editor size, medium distance and maximum intended zoom. Inspect text/glyphs, grille moiré during movement, alpha/speaker visibility, black surfaces, chrome, tangents/seams and contact shadows.
- Review matched candidates at approximately 100%, 50% and 25% of delivery size. Full-resolution detail can become noise, moiré or disappear in the actual plugin; choose the smallest treatment that still reads at the intended editor size.
- Sweep the allowed orbit through front, side, rear and grazing angles. Opaque side/top/bottom walls must not reveal interior objects; rear boards must occlude what their construction covers; only intentional openings may expose speakers, tubes, chassis or wiring. Check flat print and panel-border rules for depth flicker at both close and ordinary distances.
- Verify render-on-demand with counters of frames, draw calls and bridge messages: a static editor draws nothing, a change to a control, camera, LED or size draws, and damping or animation stops scheduling when finished; intentional telemetry or animation has its own stated rate ([idle acceptance](../../juce-plugin/references/webview-ui.md#idle-acceptance)). Where shadow maps are cached, confirm the shadows still follow every knob and switch after it moves.

Stop asset optimization once these checks pass and measured metrics are reasonable for the product. Move to the real host; do not chase hypothetical polygon targets.

## Interaction and display tests

At the phase B gate read [interaction and display tests](interaction-tests.md): `scripts/interaction_check.py` judges displays, hit regions, rotation direction, host gestures, frames and focus from one report, and a missing section is NOT CHECKED.

## Host and backend gate

Read at phase D, in the plug-in: [Runtime QA: host and backend gate](runtime-qa-host.md#host-and-backend-gate).

## Performance candidates that can change appearance

Read at phase C, before optimizing: [Runtime QA: performance candidates and frame measurements](runtime-qa-performance.md#performance-candidates-that-can-change-appearance).

## State-space integrity tests

Whenever several physical objects represent one logical parameter, enumerate every legal choice and assert the complete derived state: all transforms, selected target, LEDs, plug placement and DSP-facing enum/flag. Test the product's actual truth table: this may be a three-position selector, one boolean shown by two synchronized levers, or one input choice shown by two jacks. Test the Cartesian product when independent compound controls coexist so changing one cannot alter another. Do not create extra independent booleans to simplify tests.

Exercise each state through pointer/keyboard edits, normalized host updates and serialized restore; include endpoints, quantization boundaries and repeated identical updates. Assert incompatible combinations cannot be produced, non-finite/out-of-range metadata is rejected, and one instance never changes another. Drive the actual binding/derivation code and compare against an independently specified table; a test that copies the implementation only checks itself. The [gesture check](../../juce-plugin/scripts/webview_gesture_check.cpp) demonstrates counting host begin/end events, including editor teardown.

## Reusable report

Use the [report template](runtime-qa-report.md). Compare like-for-like cameras/resolutions and explain legitimate count changes. `renderer.info` describes rendered work/resources, not necessarily asset totals or complete GPU memory. A saved screenshot proves nothing until inspected; record visual and numerical evidence separately.
