# Procedural wear, baking, metals and LEDs for runtime assets

How to carry procedural wear, plated and machined metal, and LED lenses from Blender into a three.js editor. It extends [runtime PBR](runtime-pbr.md), which owns the general translation rules, colour spaces and texture budgets. The products these rules came from, with their numbers and rejected attempts, are in the [material case studies](runtime-material-case-studies.md): optional reading, not needed to apply the rules.

Labels: **Measured** (a number or a one-variable test backs it), **Version-dependent** (true of the renderer release observed; check yours), **Heuristic** (a diagnosis to look at, not a verdict), **Project decision** (the owner's or the project's to make).

## Bundled tools

These run on any Blender project (tested with 5.2.1 LTS); each prints its Blender command line when run with plain Python and has a `--self-test`.

| Tool | Use |
|---|---|
| [`scripts/wear_library.py`](../scripts/wear_library.py) | the `GG_WEAR_*` node groups and wear builders, applied from a JSON profile ([example](../examples/wear_profile.example.json)) |
| [`scripts/material_inspect.py`](../scripts/material_inspect.py) | read-only JSON report: materials, Principled inputs, wear groups and per-object wear properties, image colour spaces, missing images |
| [`scripts/pbr_bake.py`](../scripts/pbr_bake.py) | base colour, ORM (R AO, G roughness, B metallic) and tangent normal bakes per family, with a UV report and a cache key per family in `bake_provenance.json` ([example config](../examples/bake_config.example.json)) |

`pbr_bake.py` adds a margin-0 second pass for families of several objects (`repair_margin_overlap`, on by default: Blender bakes object by object and a later object's margin overwrites an earlier object's edge texels) and writes RGBA PNGs unless `"color_mode": "RGB"`.

## Procedural wear is a technique, not a texture

**Structure:**
- **Base materials stay untouched.** Each base material gets one copied derivative. Only the Principled BSDF's Base Color, Roughness, Metallic and Normal inputs are re-routed through a wear layer; outside every mask the result equals the base material.
- **Masks are physically scaled.** They use Object coordinates × 1000, so feature sizes are in millimetres on every part.
- **Reusable node groups** (`GG_WEAR_Scratches`, `Blotch`, `CreviceOxide`, `ConvexEdge`, `EnclosureChips`): what each makes and its inputs are listed in the [case studies](runtime-material-case-studies.md#wear-node-groups).
- **Base finishes are not in the wear layer.** Powder-coat orange peel, machining rings and the radial tangent for spun metal live in each product's base material graphs.
- **One builder per material family** (`metal_wear`, `plastic_wear`, `paint_wear`, …). Bump distances are physical: micrometres for metal scratches, about the coating thickness for paint.
- **Per-part amounts.** Each part carries custom properties (`gg_wear_*`, `gg_wear_seed`) read by `Attribute (Object)` nodes; a profile sets each amount per family and per object. A lightly handled part runs below its heavily handled twin.

**Vary wear by manufactured component:** shoe-travel scratches and a polished patch on a turned footswitch cap; crevice oxide and tarnish, no scratches, on satin washers; grey tarnish only on polished chrome; polished ridges and scuffs on moulded knobs; edge wear, rubs and substrate chips on a powder-coated enclosure, with labels and engraving excluded from the masks.

**Transferring wear to another product:**
- **Check what the master already contains** (`material_inspect.py` lists the wear groups and properties per object) before adding any.
- **Separate missing wear from hidden wear.** Wear that the bake kept can be hidden by the runtime's lighting: a misplaced probe, a dim scrim, a reflection of the panel ([runtime lighting](../../guitar-product-render/references/runtime-lighting-and-probes.md)). Check that first.
- **Transfer the technique, not the numbers.** Apply the groups to the target part's own material with amounts and feature sizes fitted to that part. Never copy another product's baked texture or its whole material.

## Bake the evaluated appearance

1. **Audit the mesh first.** A zero-area face has no normal and no tangent, and a path tracer hides what it does to a bake. Read the UV report `pbr_bake.py` logs before it bakes (below) and the mesh audit of the exported geometry ([geometry fidelity](../../guitar-gear-modeling/references/runtime-derivative-and-geometry-fidelity.md#audit-the-mesh-before-the-first-bake)).
2. **Convert parts in place**, restore the object-linked wear materials that conversion drops, and assert the wear properties are unchanged.
3. **UV-unwrap per material family** (knobs, hardware, spun metal, enclosure, plate): smart project with island and pack margins; an unfolded single chart for a flat plate; lathe (polar) UVs for turned parts.
4. **Bake each part from its own material, before any join.** Base colour as emission, without studio light. Roughness and metallic as emission into G and B; AO separately with an AO node, packed into R afterwards, the raw bakes kept. Normal in tangent space; relief replaced by flat geometry, or a reduced part, is baked selected-to-active from the detailed source with a cage and ray distance fitted to the relief. Base colour sRGB; ORM and normal Non-Color.
5. **Only then join** into semantic meshes.

Settings that gave reproducible bakes in every case study: Cycles, a fixed seed, no denoiser, an 8-texel margin, 8-bit PNG, one bake process at a time, single-threaded where byte-identical rebuilds matter ([reproducible derivatives](../../guitar-gear-modeling/references/runtime-derivative-and-geometry-fidelity.md#make-the-build-reproducible)).

**Read the UV report before trusting a bake.** It is in the log and in `bake_provenance.json`:

| Report | What it means | Label |
|---|---|---|
| `zero_area_faces` | every face without UV area; the warning's name, unchanged. The next two rows say which kind | Measured |
| `zero_area_faces_uv_only` | faces with area in 3D and none in the atlas: no texels, no defined tangent. An atlas defect | Measured |
| `zero_area_faces_degenerate_in_3d` | faces with no area in the mesh either. A mesh fault: fix the source; the atlas is not the cause | Measured |
| `sliver_faces` | faces under half a texel high and over 64 texels long at the family's largest map. Cycles can shade such a texel from a point far along the face: one-texel dashes of a neighbouring colour, seen as streaks at grazing views. Re-tessellate the flat field or accept after a macro check | Heuristic |
| `texels_per_mm` | each object's density for each map at its configured size | Measured |
| `loops_outside_0_1`, `overlap_fraction_of_covered` | UVs outside the tile; an estimate of overlapping islands | Heuristic |

**Ambient occlusion is a set of decisions per family:**
- **Distance from the physical relationship.** Millimetres define a washer under its nut; they do nothing for a 25 mm knob over the plate ([enclosure-scale occlusion](runtime-pbr.md#what-the-runtime-does-with-the-maps)).
- **Occluders per family.** The studio floor is hidden for every family (the global `hide_during_ao`). A family may need more hidden: a plate baked with its enclosure and print layers present gets the pocket's outline as a seam and every label as a dark shape under its print. Give that family its own `hide_during_ao`; it changes that family's cache key only.
- **A hole deeper than the distance gets no occlusion on its walls.** A jack bore or socket then reflects the environment as if it were open. Decide per part: a longer distance for that family, a dark interior liner, or an accepted difference. **Measured** in one case study; the fix was not chosen there.

**Preserve the procedural appearance, not its average.**
- Inspect the baked maps at texel scale against the master's own render, region by region: scratches, tarnish edges, chip rims, machining rings. A material can match the master's mean colour and have lost every scratch.
- Compare under the runtime's lighting too: wear the bake kept can still be hidden there.
- **A scratch narrower than a texel does not survive a normal bake.** Its slopes average away, where the path tracer shows a glint. Compare the texel size on the part (the UV report) with the scratch's `Width` before baking; raise that family's normal map, or accept weaker scratches. A gain on the normal map brought them back only in part in one case study and is not a recommended fix. **Measured** effect; the cause is an inference.
- A material graph large enough to trigger Cycles' closure-limit warning needs its bake checked against the master.

## Brushed, spun and turned metal

**Where the direction comes from.** `KHR_materials_anisotropy` takes its direction from the mesh tangents (optionally rotated by a factor or a texture). The tangents follow the exported UV map.
- **Lathe UVs exported:** a spun top or turned cap split from its rim, poked, and given polar UVs (u = angle about the shaft) has tangents that run around the shaft. The extension then draws circular brushing with no rotation texture. Orthonormalise the exported tangents, with a fixed fallback where UVs collapse at the pole (a few dark pixels can remain there).
- **A baked atlas exported:** the tangents follow the atlas's islands, not the part, and the extension draws blocky patches. The direction then has to come from the part's own shaft: a material and UV set of its own for the turned faces, a direction baked into the atlas as an anisotropy texture, or a shader that derives it from the node's axis (**Project decision**: the last is custom shader code to maintain). Do not overwrite the tangents of a surface that carries a tangent-space normal map: the map needs the tangents it was baked with.
- **The radial direction** is the direction *around* the axis, projected on the surface: `t = normalize(a × (p − c))` with its component along the normal removed (`a` the shaft's direction, `c` a point on it). The offset from the shaft projected on the surface is not the same thing: it vanishes on every cylinder wall and down the middle of each flat of a hex nut, where it draws a seam.

**Strength is calibrated, not copied.** Blender's Anisotropic input and glTF `anisotropyStrength` are not equal units, and the two renderers light the lobe differently. Calibrate per finish in the target renderer against the master, at the angles the cameras use. Factors fitted for one product's lighting drew a hard star highlight on another.

**Version-dependent (three.js, as the case studies ran it):** image-based reflections bend the normal by the view direction, so a flat anisotropic disc seen head-on looks like the isotropic one. Judge anisotropy at the product's oblique views and under a light with shape, not in a front orthographic capture. Blender's glTF importer renders anisotropic faces darker than three.js: judge in the target viewer, not in a re-import.

**A missing feature is a suspect, not a cause.** A baked hardware material that drops the master's anisotropy is an obvious suspect when a flat metal face reads dark. In one case study that hypothesis was tested part by part and refuted: adding the master's strength overshot the reference. Change one variable (roughness, the occlusion map, the probe's position) and measure before extending a feature to every part.

## Chrome, nickel and satin plating

- **Metal reads from what it reflects.** A surface with correct metalness, roughness and wear looks like grey plastic in a uniform grey environment. Dark chrome is rarely a base-colour problem: fix the environment before the material ([runtime lighting](../../guitar-product-render/references/runtime-lighting-and-probes.md#what-made-b2-look-wrong)), and check where the reflection probe sits ([probe placement](../../guitar-product-render/references/runtime-lighting-and-probes.md#reflection-probes)).
- **Keep the target product's own finish and add wear to it.** Another product's polished chrome on satin-plated toggles read as a dark mirror.
- **Version-dependent (three.js):** the baked occlusion also dims reflections, whichever way the surface reflects. A washer under its nut with occlusion near 0.5 loses about half of a reflection the path tracer shows whole. Test by switching the occlusion map off on that material. Then decide: a shorter AO distance for plated hardware, or a limit on how far occlusion may dim a metal's reflection (**Project decision**; one case study's limit brightened a bore wall it should not have).

## LED lenses

**Write the state rule before building the runtime LED.** A master often swaps whole lens materials per state (colour, emission and tint together). `material_inspect.py` lists them. The runtime needs one rule that says which properties are a state's colour (emissive colour and strength, the lens's tint or attenuation colour) and which are fixed for every state (geometry, index of refraction, roughness, the bezel). The controller clones the LED materials per instance and changes only the state properties; a material named outside the controller's prefix does not switch. What the lit lens should look like is the owner's call (**Project decision**).

**Two representations:**
- **An opaque dome** with an emission map and the internals deleted is cheap. It suited one product's design and was rejected on another as "a red circle painted on the pedal".
- **The master's lens, die, reflector cup and post**, under the LED's semantic node, with `KHR_materials_transmission`, `KHR_materials_ior` and `KHR_materials_volume` on the lens and `KHR_materials_emissive_strength` on the die. Derive the attenuation colour from the master's absorption colour and density. Image-based light does not know the bezel's shadow: the cup's base colour may need darkening to stand in for it, and a glow strong enough to read as a lit ball or a painted lens is too much.

**Support and cost:**
- Check each extension against your exporter, loader version and WebView before depending on it.
- Transmission renders an extra opaque pass into a full-viewport target on every frame the lens is on screen; the die lights nothing and there is no interreflection inside the lens. A half-resolution target failed matched views in one case study ([rejected approaches](../../juce-plugin/references/webview-gpu-memory-and-context-recovery.md#rejected-approaches-and-attribution-lessons)).
- Use transmission where the lens is a signature detail at the intended zoom and the cost is measured, not everywhere.

## Texture fidelity

Use [budget from pixels](runtime-texture-budget.md#budget-from-pixels-then-profile) for the method.

- **Size each map from the density its parts need, per map.** `texels_per_mm` in the bake's UV report gives each object's density at the configured sizes. Compare it with the screen density at the closest camera, and compare objects within a family: a part at half its neighbours' density is the one that looks soft. An atlas that is mostly empty wastes its size: density, not dimensions, made one product's hardware blurry.
- **Packed size is not memory.** A smaller PNG or WebP does not reduce decoded or GPU memory (width × height × 4 × 4/3 with mips); only fewer texels or a GPU-compressed format does. Decoded CPU copies held by the page are a separate cost ([WebView GPU memory](../../juce-plugin/references/webview-gpu-memory-and-context-recovery.md)).
- **Bytes per texel point at over-resolved maps (Heuristic).** `glb_validate.py` lists each embedded image's bytes per texel. A losslessly compressed map far below its neighbours carries little detail and is a candidate for a smaller size; confirm in matched views.
- **Reduce with evidence, region by region.** A normal map that is almost entirely flat can be halved after measuring what the halving changes. Half-size base colour and normal maps have softened paint boundaries and changed an edge highlight: protect engraving normals, delicate hardware wear, UV-seam regions and paint boundaries, and check them at 1:1 at the largest editor size and closest zoom. A paint boundary can move into geometry instead.
- **Lossy compression is a per-family decision.** Lossy WebP on the ORM of rough dielectrics passed macro views in one case study; on the ORM of spun and anisotropic metal, chroma subsampling and quantised roughness blotched the highlight. Keep maps that shape a specular highlight (ORM on polished or anisotropic metal, normals) lossless, and judge each family in macro. An encoder's "quality 1" is lossless only where that browser's encoder makes it so: decode the result and compare bytes before relying on it (**Version-dependent**).
- **GPU-compressed textures (KTX2 / ASTC)** were estimated or rejected in the case studies, never shipped: not a validated optimization here.
