# Runtime lighting, environments and reflection probes

How to translate a Blender studio into a real-time rig by measurement, and how to place reflection probes. It extends [runtime presentation](runtime-presentation.md), which owns camera presets and the rule to translate studio intent. The cases behind each rule, with their fitted values, are in [lighting case studies](runtime-lighting-case-studies.md): optional reading, not needed to do the work.

Labels: **Measured** (a number read in the case named), **Version-dependent** (true of the renderer version used there; check yours), **Heuristic**, **Project decision**.

## Contents

- [Calibrate the rig to the master](#calibrate-the-rig-to-the-master)
- [What the measurements settle](#what-the-measurements-settle)
- [What made B2 look wrong](#what-made-b2-look-wrong)
- [What B3 changed](#what-b3-changed)
- [Shadows](#shadows)
- [Reflection probes](#reflection-probes)
- [Diagnosing lighting versus materials](#diagnosing-lighting-versus-materials)

## Calibrate the rig to the master

A rig copied from another product, or fitted by eye against crops of the product, does not survive a second view. Measure the studio, then the product. Every Blender command runs on a **copy** of the master and saves nothing; `scripts/studio_probe.py --help` lists the options, and `light_compare.py` is in the `guitar-gear-qa` skill's `scripts/`.

1. **Inventory.** `studio_probe.py inventory` lists every lamp (watts, shape, area, ray visibility, light linking), every world Background node, the environment image with its Mapping rotation, and the view transform. Read its notes before writing a runtime light.
2. **Measure the studio in Cycles.** `studio_probe.py probe --hide <product>` renders a mirror ball and a white matte card (albedo 0.8) in place of the product, linear. The ball shows each lamp's radiance, shape and position and which way the environment is turned; the card shows the diffuse light arriving.
3. **Render the same two objects in the runtime,** at the same place, seen from the same direction with the camera's up vector from `probe.json` (converted to the runtime's axes: from above, a rolled camera looks like a turned environment), with a linear capture: tone mapping off, output encoded as sRGB. How a page produces that depends on the renderer and its version, so prove it: an unlit patch of a known value must read that value.
4. **Compare.** `light_compare.py measure` on both sides: each lamp in the ball, the card's centre, the ground beside the card. Each side has its own exposure; a `CLIPPED` region measures nothing and a `LOW` one only coarsely, so change that side's exposure and capture again.
5. **Split the light on the product.** `studio_probe.py split --camera <view> --group key=<lamps>` renders the same view per group of sources. Capture the same terms in the runtime and run `light_compare.py split`. A source that is off must be off everywhere it lives: its analytic lights, its card in the environment and in every probe, and any baked light map; `NOT ADDITIVE` on the candidate says one was missed. `MASKED` means the totals agree while two terms disagree in opposite directions: fix the terms, not the total.
6. **Then tune materials.** The owner accepts the look, in the plug-in's own WebView; these numbers say where to look, and a rig inside every tolerance can still look wrong.

Change a lamp, a probe, tone mapping or the renderer version afterwards, and steps 4 and 5 are run again.

## What the measurements settle

- **The master's environment.** Use its own HDRI at its strength, and put its ground in the reflections. A uniform grey room makes mirrors reflect flat grey, and metal then reads as paint.
- **Lamp radiance.** A Cycles area lamp of P watts and area A showed radiance **P / (π A)** in the mirror ball, added to what lies behind it. **Measured**, Blender 5.2, rectangular lamps, normalized, spread 180°, no lamp nodes: 14.33 read against 14.32 by the rule (case study D), and `studio_probe.py --blender-test` measures it again on your Blender. Outside those conditions the inventory says so and the ball decides. Earlier rigs used P / (4 A) (reads about 22 % low) and P / (4π A) (four times low).
- **Cards add.** A lamp does not hide the environment behind it. A runtime card that is opaque replaces that light, so add it back or draw the card additively.
- **Environment rotation.** A Mapping node rotates the lookup vector, so the image turns the other way, and Blender's Z-up becomes glTF's Y-up on the way. Derive the angle, then confirm it on the ball: only one rotation puts the softboxes where the master's ball has them. **Measured:** −90° for a +90° Mapping rotation (case study D); in case study B an assumed 180° scored worst and 0° was right.
- **Light linking.** A lamp linked to a collection lights only those parts, so the ball and card do not show it (checked in Blender 5.2): measure it on a linked part with `split`. A real-time renderer has no such link, so the rig needs its own way to give those parts that lamp (for example a second environment for them). **Measured:** a polished cap read 0.002 without the linked scrim, 0.135 with it, 0.131 in Cycles (display-linear, case study D).
- **Several Background nodes.** A world can light with one Background node and show the camera another. Take the strength that lights; a script that turns off "the" Background node leaves the other on. `split` sets every one to 0.
- **Count each lamp once.** A lamp that is in the environment and also an analytic light gives its diffuse light twice. Either keep it out of one, or give each a different lobe (the environment its reflection, the analytic lights its diffuse light and shadow). **Project decision;** step 5 checks whichever is chosen.
- **Falloff.** A softbox close to the product is brighter on the near side (30 % across one panel in case study B). A directional light has no falloff; a spot or point light with physical decay does.
- **No light the master lacks.** A floor bounce the master did not have lit a base plate's edge from below at more than twice the master's level.
- **A matching total proves little.** **Measured:** an open plate within 3 % of Cycles while its key was 15 % low and all other light 36 % high (case study D). The ball and card cannot show this, because the product is hidden: only step 5 does.

## What made B2 look wrong

Stage B2 of case study B reused another product's rig and was rejected by the owner. Each lighting cause, found by one A/B experiment against the master, was a rule above broken ([the table](runtime-lighting-case-studies.md#case-study-b-the-causes)).

Not causes, by test: the GLB export, the tone mapping and the exposure. The asset's own causes are in [runtime wear, metals and LEDs](../../guitar-gear-materials/references/runtime-wear-metal-and-led.md) and [geometry fidelity](../../guitar-gear-modeling/references/runtime-derivative-and-geometry-fidelity.md).

## What B3 changed

Stage B3 rebuilt the rig from the master; its values are in the [case studies](runtime-lighting-case-studies.md#case-study-b-the-accepted-rig).

**Error against the master is not acceptance.** The refinement the owner accepted scored about 1.5 MAE *worse* against the master than the checkpoint that was not approved (controls 12.97 → 14.80). Scores guide experiments; the owner's review of the real plug-in decides.

## Shadows

Warnings from single cases, not rules. Check your three.js version's documentation before acting on one.

- **A fine hatch on flat lit surfaces** may be self-shadowing of double-sided materials, not a map that is too coarse (**Measured**, **Version-dependent**, case study D: every material of the GLB was double-sided). Check which faces go into the shadow map before raising the bias: a bias large enough to hide the hatch flattened a 0.18 mm relief and lifted the surface by about 5 codes.
- **A shadow filter radius given in texels changes with the map size** (**Version-dependent**): half the resolution doubled the blur. Carry the radius with every resolution change ([render scheduling](../../juce-plugin/references/threejs-webview-ui.md#rendering-threading-and-lifetime) covers when maps are redrawn).
- **Several shadow lights standing for one softbox** showed stepped penumbrae on a regular grid, and none with one light per row and per column of the softbox and a wider filter (**Project decision**, case study D). It is a gain in look, not in measured accuracy.
- **Narrowing a shadow camera** to sharpen the map hardened the shadows and worsened every score in case study B: rejected there.

## Reflection probes

A single environment map reflects a distant studio, so nothing nearby shows in metal and gloss. Local probes captured at load (one per control, one for the static hardware) fix that.

**Placement rules:**
- Place each probe where its surface "looks from": above or in front of the reflecting part, in open air.
- Hide the probed part during capture, and check that **no other static geometry** encloses or touches the probe position.
- Inspect what the probe captured (render its cube faces, or put a mirror sphere there) before tuning materials.
- Decide per material whether local probes help. In case study B black knob plastic reflected the coloured panel and looked glossy; it was left on the distant studio (**Project decision**).

**The fault behind these rules** (case study B): probes at their nodes' bounding-box centres sat inside static parts and saw the inside of a metal tube. Oblique reflections came back nearly black and were read as missing wear; moving each probe 2 mm above its part turned the cap from black to chrome with no material change.

**Movement.** Probes captured once at rest stayed valid while controls moved: with every control moved, at most 0.5 % of pixels differed by more than 8 codes from a fresh capture, which took 1.6 to 2.4 s (**Measured**, case study D, 45 probes). Check it on your product with the same comparison before capturing during interaction.

**Cost.** The first capture is mostly first-use shader compilation and upload (314–326 ms, then 22–24 ms, ten probes, case study B). See [rejected approaches](../../juce-plugin/references/webview-gpu-memory-and-context-recovery.md#rejected-approaches-and-attribution-lessons) before optimizing probes away.

## Diagnosing lighting versus materials

Matched cameras, zoom levels and the runtime whose captures count are the [visual oracle](../../guitar-gear-qa/references/visual-oracle.md)'s. For lighting in particular:

1. **Look from the side.** Oblique views expose environment and probe faults that the front view hides.
2. **Inspect what the environment and each probe capture** before touching a material.
3. **Change one variable** through a live hook in the running page and compare against the master.
4. **Suspect what a part reflects first** when it is wrong only at some angles or positions.

"Missing wear" on hardware has been the lighting hiding baked wear (a probe fault, a dim card, panel reflections), not missing data. Check the reflections before adding wear or changing materials.
