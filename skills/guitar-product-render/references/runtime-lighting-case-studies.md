# Lighting case studies

Optional reading. The evidence behind [runtime lighting and probes](runtime-lighting-and-probes.md): what three Blender-to-three.js translations got wrong, and the values each ended with. Every value here was fitted to one master on one machine with one three.js release. Do not copy any of them: measure your own master.

- **Case study A:** an overdrive pedal. Its rig was fitted by eye to its own master and served that product.
- **Case study B:** a chorus pedal, in stages. B2 reused A's rig and was rejected by the owner. B3 checkpoint 1 was **not approved**. B3 refinement 1 was accepted as a whole: asset, lighting, probes and renderer settings.
- **Case study D:** a pedal whose first translation was rejected and whose recovery measured the studio (Blender 5.2).

## Contents

- [Case study B: copying a rig](#case-study-b-copying-a-rig)
- [Case study B: the causes](#case-study-b-the-causes)
- [Case study B: the accepted rig](#case-study-b-the-accepted-rig)
- [Case study B: the probe fault](#case-study-b-the-probe-fault)
- [Case study D: the measured studio](#case-study-d-the-measured-studio)

## Case study B: copying a rig

B2 reused A's renderer:
- a PMREM studio rendered from four emissive cards (key, fill, overhead scrim, rear strip) inside a uniform grey surround of 0.27;
- directional key, fill and floor-bounce lights;
- `NeutralToneMapping` at exposure 0.82, matching both masters' Khronos PBR Neutral at −0.28 EV.

On B's master that produced the lighting half of the rejected B2.

## Case study B: the causes

Diagnosed in B3 by A/B experiments, scored as mean absolute error (MAE) against the master's Cycles renders:

| Cause | Effect | Evidence |
|---|---|---|
| The environment was a uniform grey room plus cards; the master lights reflections with an HDRI (strength 0.4) over a grey ground | mirrors reflect flat grey, so toggles, footswitch wall and bezel read as grey paint | adding the HDRI and ground |
| Card radiance converted as W/(4π·A) | reflected studio lights too weak | W/(π·A), 4× brighter, scored best (footswitch luminance 63 against the master's 64). Recorded there as an empirical fit; case study D later measured it |
| The overhead scrim at A's 1.0; the master's light gives 0.38 | overhead glare; with unconverted anisotropy, a hard star | scrim and anisotropy experiments |
| The key light added again as a directional light | key counted twice | MAE fell as the directional key was lowered; it is 0 in the accepted rig |
| Directional key: no falloff | the master's panel is about 30 % brighter at the front left than at the top; the runtime was flat | spot key with decay 2 |
| A floor-bounce light that the master does not have | a bright band on the base plate's front edge, lit from below | bounce off: 75.6 → 26.9, master 30.6 |
| No local reflections | nothing reflected the panel in the controls | reflection probes |

## Case study B: the accepted rig

Accepted as a whole; no value was accepted alone.

**Environment**
- The master's own HDRI, downscaled to 1024×512 and shipped as a local 32-bit `.hdr`, strength 0.4, rotation 0° (the assumed 180° scored worst).
- The master's ground (albedo about 0.2, roughness 0.72) as a flat unlit plane inside the PMREM scene, never drawn in the view. PMREM near plane 0.5 mm; an earlier run's near plane clipped the ground and was discarded.

**Cards**
- Fill 2.2 and rear 8.8, as W/(π·A) of the master's lights. The key card keeps a quarter of its 14.3 (3.6); the key's direct light comes from the spot below. Case study D measured that quarter in a mirror ball as 3.6 and separate dots where Cycles shows one rectangle at 14.3, and kept the whole card in the reflections.
- Scrim **0.6**. Checkpoint 1 used the rule's 0.38 (not approved), which hid the metals' wear; 1.0 made the knob tops glare.

**Lights**
- Key: a `SpotLight` at the softbox's position, `angle` π/3 (three.js's half-angle), penumbra 0.6, decay 2, intensity 0.3, 2048² shadow map. Narrowing its shadow camera (focus 0.41) hardened the shadows and worsened every score: rejected.
- Directional key 0. Directional fill 0.06 with its own shadow map; removing that shadow failed contact-shadow views later. Bounce off; the trade-off is a darker underside.

**Renderer**
- `NeutralToneMapping` exposure 0.82; `PCFShadowMap` with `autoUpdate` off, maps redrawn only when a caster moves; pixel ratio capped at 1.5, MSAA.

**Black knob plastic**
- Excluded from the per-control probes; it keeps the studio environment. Probes that reflect the turquoise panel made the black plastic look glossy turquoise. The cost is about 1.5 MAE worse against the master, which does reflect the panel. Accepted as part of the refinement, and reversible.

## Case study B: the probe fault

Ten probes, 128 px each, captured at load with `PMREMGenerator.fromScene(scene, 0, near, far, { size, position })`; each sees the HDRI, the cards and the shadowed ground; the probe's own node is hidden during its capture; each probed node gets its own material clones.

- **Checkpoint 1 (not approved):** each control's probe sat at its node's bounding-box centre. That point lies inside the static footswitch stem and the LED bezel, which were not hidden. The probes saw the inside of a metal tube, and oblique reflections on the cap, plunger and lens came back nearly black.
- **The second instance:** the static-hardware probe, placed 4 mm over the cap, sat about 1 mm from a knob's side, which filled half of every nut, washer and jack reflection.
- **The fix:** each control's probe 2 mm above its bounding box, centred on it; the hardware probe above the highest knob top. The cap and plunger turned from black to spun silver and chrome. The hardware fix alone changed 0.96 % of pixels. Nothing else in the material system changed.

## Case study D: the measured studio

The first translation was fitted by eye against product crops and rejected. The recovery hid the product and rendered a mirror ball and a white card (albedo 0.8) in Cycles and in the runtime, linear, then split the light on the product.

| Quantity (linear radiance) | Cycles | First translation | After calibration |
|---|---|---|---|
| Key softbox in the mirror ball | 14.33 | 2.93 | 14.08 |
| Rear strip in the ball | 8.85 | 6.80 | 8.66 |
| White card, centre | 1.336 | 1.738 | 1.339 |
| Ground beside the card | 0.42 to 0.47 | 0.53 to 0.59 | 0.38 to 0.45 |
| Polished cap lit by a light-linked scrim | 0.131 | 0.002 without the link | 0.135 |

- **The radiance rule:** the key read 14.33 against 14.32 by P / (π A). The first translation used P / (4 A).
- **The rotation:** the master's Mapping node rotates the lookup by +90° about Z; the ball showed the HDRI's softboxes in the Cycles positions only at −90°.
- **The world** had two Background nodes: the HDRI at 0.4 for light and a backdrop at 0.03 for the camera. The first split run turned off one and left the HDRI on.
- **The split:** at the first gate the open plate was within 3 % of Cycles while the key was 15 % low and all other light 36 % high. The terms add up: key + rest − full was +0.005 in Cycles and +0.003 in the runtime.
- **The key by lobe:** every reflection environment holds the whole key card; six shadow-casting spot lights spread over the softbox give its diffuse light, with their own highlights dropped; the environment's diffuse light is read from a second environment without the key.
- **Shadow lights:** the six on a grid showed as steps; one per row and per column of the softbox, with a 16-tap filter, did not. Key alone against Cycles, the face's mean absolute difference was 0.029 with the grid and 0.034 with the final setting: a gain in look, not in accuracy.
- **Limits of this case:** the ball's two values were not measured again on the final rig; the rule was measured on rectangular lamps at the default spread only.
