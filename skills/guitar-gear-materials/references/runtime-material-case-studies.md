# Material case studies: wear, bakes, metals and LEDs

Optional reading. The rules are in [runtime wear, metals and LEDs](runtime-wear-metal-and-led.md); this file keeps the products they came from, their numbers and what was tried and rejected. Every number is a **case-study value**: derive your own from the master. Case study A is an overdrive pedal, B a chorus pedal in two builds (B2 rejected by its owner, B3 accepted after one refinement), D a later pedal whose first export was recovered in a measured pass (kept to what the rules cite).

## Wear node groups

| Group | What it makes | Key inputs |
|---|---|---|
| `GG_WEAR_Scratches` | four rotated families of stretched-noise contour lines, filtered by direction and broken into segments | Length, Feature, Width, Density, Angle, Spread, Seed |
| `GG_WEAR_Blotch` | soft patches for tarnish, polish and dull areas | Size, Threshold, Softness, Seed |
| `GG_WEAR_CreviceOxide` | oxide specks gated by local ambient occlusion | Distance, Speck, Density, Seed |
| `GG_WEAR_ConvexEdge` | edge wear from a Bevel-node normal dotted with the true normal, × local AO | Radius, Low, High |
| `GG_WEAR_EnclosureChips`, `…Strokes` | deterministic paint chips, rubs and scratches from data lists, some cut to the substrate | per-feature data |


## Wear (A, B)

- A's wear library is the source of `wear_library.py`: one copied derivative per base material, metal bump about 4 µm, paint bump 40 µm ("about the coating thickness"), a lightly handled output jack at about 0.8 of the input jack's wear.
- B's master already used A's wear groups on the footswitch, LED bezel, knobs, pot hardware and jacks. B3 read them out per object and baked them. Its owner's "missing wear" was the runtime lighting hiding it (a probe fault, a dim scrim, panel reflections in the knobs), not missing data.
- B3 put `metal_wear` on the toggle levers' own plated material, with amounts per part, feature sizes scaled to the toggle and a distinct seed per part.
- A's earlier builds show orange-peel noise and a radial tangent in the base materials; whether those exact values survive in its final build was not verified. No anodized finish was found in either product.

## Bakes (A, B, D)

- **Settings (A, B):** Cycles on the Metal GPU, 16 samples, seed 12, no denoiser, 8-texel margin, 8-bit RGBA PNG; B added single-threaded baking. AO with an AO node at 16 samples: A 4 mm; B 4 mm for knobs and enclosure, 2 mm for hardware and spun parts.
- **Selected-to-active:** A's engraved cap, cage 0.4 mm and ray 0.9 mm; B's reduced parts, cage 40 µm, ray 0.2 mm, 128 samples.
- **UVs:** smart project at 66°; A's bottom plate went from 9.1 px/mm (smart project) to 15.8 (one unfolded chart).
- **Limitation (A):** its bake logs repeat a Cycles "maximum number of closures exceeded (76 > 64)" warning, never investigated.
- **Zero-area faces (D):** all but a handful of the faces the bake tool warned about were degenerate in the mesh itself, not collapsed by the atlas. The single warning sent the investigation to the atlas first.
- **Occluders (D):** the plate baked with the enclosure and print layers present carried the pocket's outline as a seam and every label as a black shape. It needed its own run with those hidden, and the one global list made that run discard the other families' cache.
- **Slivers (D):** about a quarter of the plate's triangles were under half a texel high and over 64 texels long in the bake UVs (the flat field between relief). One-texel dashes of another stripe's colour followed, seen as streaks at grazing views. The bake margin's type and zero-area triangles were ruled out. A row-repair script was a workaround; the fix belongs in the tessellation.
- **Bores (D):** read through a jack's bore, the barrel's inside carried almost no occlusion with AO distances of 2 and 4 mm. Not fixed.
- **Scratches (D):** with a texel of 17 µm on a turned cap, its scratches reached the normal map at one or two codes where the path tracer showed glints. A gain on that material's normal map, fitted by eye, restored them in part.

## Anisotropy (A, B, D)

- **A** measured Blender's Anisotropic input by baking it and taking the mean (0.823 spun, 0.45 cap) and exported those values. They suited its renderer.
- **B, rejected:** the same values unconverted drew a hard star highlight under its lighting. **B, accepted:** glTF `anisotropyStrength` = Blender's value × 0.35 on spun knob tops and × 0.6 on the turned cap, patched into the GLB after export. Anisotropy 0 made the cap too dark. The factors are fitted; B's code gives no derivation. A 4-pixel dark dot remained at B's lathe pole.
- **B's footswitch cap** was black at oblique angles until the reflection probe moved above the control: a lighting fault, not a material fault. What then made it convincing: the 0.6 factor on lathe UVs, every face of the cap kept (overhanging rim included), unreduced stem, washer, nut and plunger with 2048² hardware maps, and the scrim raised from 0.38 to 0.6. Its nut stayed a warm nickel and the toggle nuts darker than the master's; neither cause was isolated.
- **D:** with a baked atlas the stock extension drew blocky dark patches on the toggles' ball and bat. A first radial direction, the offset from the shaft projected on the surface, drew a seam down each flat of a hex nut. The direction around the shaft, projected on the surface, had neither fault.
- **D, a refuted hypothesis:** the master's nickel is anisotropic; the baked hardware material had none, and a flat ring read dark. Adding the master's strength overshot the path tracer on both parts measured, by more than the original shortfall on one.

## Plating and occlusion (B, D)

- **B2's chrome** read as grey plastic in a uniform grey room. **B3, rejected:** A's polished chrome on B's toggles read as a dark mirror. **Accepted:** the toggles' own satin plating (metallic 1, low anisotropy), baked into the hardware atlas, with wear.
- **D:** a washer under its nut had occlusion about 0.5 and lost half of a reflection the path tracer showed whole; with the occlusion map off it matched. A rule holding reflections back only where occlusion is under 0.5 brought a nut face and its rim to within 2 % of the path tracer, and made a bore wall several times too bright: that is its cost. 0.5 was one setting, not a fit.

## LED lenses (A, B)

- **A's opaque dome:** a dark red base colour with a 64² emission map (a Gaussian hot core), internals deleted.
- **B2's opaque dome, rejected:** roughness 0.06, emission from an orthographic render of the lit LED (128²) at emissive strength 7.64. "A red circle painted on the pedal."
- **B3, accepted:** the master's lens, die, cup and post. Lens: transmission 1.0, IOR 1.52, volume thickness 3 mm, attenuation distance 1 mm, attenuation colour exp(−ρ(1−c)d) from the master's absorption colour and density, roughness 0.02, glow 0.15. Die: emissive strength 27 (the master's 9 × 3). Cup: base colour × 0.15, metallic, roughness 0.12, glow 0.6. Bypass: emissive intensity 0 and colour × 0.18.
- **Rejected while tuning:** cup glow ≥ 1.2 (a glowing ball); glass glow 0.6 (reads painted); the glass named outside the controller's material prefix (it did not switch).
- **Cost:** three.js 0.185.1's loader accepted all four extensions. The glass measured about 77 MB of graphics memory and half the per-frame opaque work. A half-resolution transmission target failed 27 views; no cheaper technique kept the approved look.

## Texture fidelity (A, B, D)

- **Density:** B2's hardware atlas was 1024² and 28 % filled: 7.2 texels/mm. B3 used 2048² (14.5, close to A's 14.9).
- **Memory:** B2's 13 images were 8.57 MB as files and about 102 MiB decoded with mips; B3's 15 images about 232 MiB.
- **Reduced (A):** three normal maps halved after a probe showed over 95 % of texels flat and under 0.04 % losing more than 2° at half size.
- **Rejected (B):** half-size base colour and normal maps softened the ivory diagonal and its wrap onto the sides and changed the knob's top-edge highlight band; in B2 a half-size top base colour softened the paint boundary, which moved into geometry (the cap cut along it, three paint materials, within 0.66 of one 8-bit code). Smaller spun and knob maps passed and saved 6 MiB: not worth a new asset.
- **Lossy (D):** lossy WebP on ORM passed on rough dielectrics and blotched a spun highlight. A canvas WebP encode at quality 1 was lossless in Chromium for opaque images, checked by decoding.
- **GPU compression:** estimated at about −180 MB per editor in B, never implemented; rejected in A for its new dependency and content-security policy.
