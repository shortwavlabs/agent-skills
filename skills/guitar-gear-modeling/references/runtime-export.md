# Interactive guitar-gear runtime export

Use for Blender assets destined for an interactive amp, pedal or rack editor. Source construction rules still apply to the master; these reductions apply only to the runtime derivative. Material translation belongs to [runtime PBR](../../guitar-gear-materials/references/runtime-pbr.md), camera translation to [runtime presentation](../../guitar-product-render/references/runtime-presentation.md), and acceptance to [runtime QA](../../guitar-gear-qa/references/runtime-qa.md).

## Protect the source

Inspect the accepted file, evaluated instances, dimensions, controls, materials and cameras first. Record its revision/hash. Save `gear_master.blend` → `gear_juce.blend` → `gear.glb`; never destructively optimize the master. Preserve its reusable components, cutters, production geometry, studio lights, QA cameras and material-development helpers. Scope repeatable export work to an explicit `EXPORT_JUCE` collection. Reopen the derivative and exported asset before delivery. Hash checks, build manifests and repeat-build comparison are in [reproducible derivatives](runtime-derivative-and-geometry-fidelity.md#protect-the-master-build-a-derivative).

Use the existing [Blender operations](blender-operations.md) procedure for nested instances and context-sensitive conversion. Source object counts are not evaluated assembly counts.

## Evaluated conversion and consolidation

Before converting or joining evaluated objects, capture the effective material slots and any source-local coordinates that drive visible procedural variation. Evaluated mesh creation can preserve the shape while losing an object-linked material override; joining can also collapse `Generated`/`Object` coordinates into a different frame. Copy the evaluated slot assignments explicitly and, when the bake depends on per-part coordinates or deterministic object variation, preserve those values as named mesh attributes before consolidation. Compare a representative aged part before and after conversion rather than trusting matching material names.

Protect silhouette-critical curved parts from automatic reduction. Speaker rims, cones, cable curves and rear hardware can distort under a decimation rule that is harmless on a flat shell. Reduce them only after a matched front/rear/grazing comparison shows the result is acceptable at maximum zoom. Glossy hardware is the same: a reduction within micrometres of the master can still interpolate wrong shading normals across faces ([geometry fidelity](runtime-derivative-and-geometry-fidelity.md#audit-shading-normals-not-only-positions)).

## What a rasteriser needs from the export

- **Single-sided unless the master needs both sides.** An exporter can mark every material double-sided. A real-time renderer then draws both faces and, depending on its shadow settings, renders lit faces into the shadow maps, where they shadow themselves: one case study lost 15 % of its key light on lit paint and showed a hatch. Export closed surfaces single-sided, and list the sheets that need both sides under `materials.double_sided` in the contract (`glb_validate.py` then fails any other, and lists them as notes without the key). Which faces a renderer puts in its shadow maps is its own setting and version-dependent (the `guitar-product-render` skill, `references/runtime-lighting-and-probes.md`, shadows).
- **Close what image-based light can enter.** The inside of an enclosure is lit by the environment and seen through every gap: jack bores, switch slots, the seam of a plate. Keep a dark interior liner in the derivative and look through each gap in an orbit view. `normal_audit.py --mesh` lists open edges per part as a place to start.
- **Audit the mesh before the first bake** ([geometry fidelity](runtime-derivative-and-geometry-fidelity.md#audit-the-mesh-before-the-first-bake)).

## Semantic hierarchy

Export application roles, not construction history. An amplifier example (adapt counts/names to the actual product):

```text
EXPORT_JUCE
└── AMP_ROOT
    ├── HEAD_STATIC
    ├── CAB_STATIC
    ├── CTRL_BASS
    │   ├── VIS_BASS
    │   └── HIT_BASS
    ├── CTRL_CH1_GAIN
    ├── CTRL_CH2_GAIN
    ├── SWITCH_AMP_MODE
    ├── LED_POWER
    ├── LED_CH1
    ├── LED_CH2
    ├── INPUT_HIGH
    └── INPUT_REGULAR
```

Each moving control can instead be a single semantic mesh with a separate proxy if its pivot is already correct. Do not rename an accepted runtime contract unnecessarily. Keep fixed toggle nuts/bushings and printed scales in the static assembly; only the lever or knob rotates. Preserve jack attachment frames for optional plugs/cables.

Join a knob's cap, skirt, pointer and grip ribs into its visual mesh while retaining material slots, silhouette and pointer readability. Consolidate noninteractive shells, chassis, fascia, piping and fixed fasteners into sensible assemblies. Share equivalent mesh data where useful. Joining objects does not eliminate separate draw calls for different material primitives. Measure scene graph complexity and draw calls as well as triangles; never flatten away controls or independently driven LED materials.

Bake flat ticks, numbers, section rules, logos and warning text into panel graphics. Keep relief geometry only where raised/engraved detail changes silhouette or visibly contributes parallax at maximum intended zoom. Fiber-level grille geometry is normally replaced by the material workflow.

Retain secondary construction—speakers, tubes, chassis, wiring, rear fasteners or cabinet layers—when an allowed rear/orbit/zoom view can reveal it. Match its detail to the closest intended inspection distance: it may reward exploration without dominating the default view. Do not expose it through a surface that should be opaque, and do not delete it merely because the hero camera hides it.

**Dynamic displays.** Export a display's surface as its own node with UVs, and the glass over it as its own material: the page draws the content on that surface. List it under `displays` in the validator's contract.

## Pivot and metadata contract

Place the moving node origin at its shaft/pivot and verify the local rotation axis. Preserve its imported rest quaternion. Resolve transform application in the derivative before recording calibration; do not apply transforms again after calibration. Keep parent scales well behaved and test mirrored controls. Blender's Z-up to glTF Y-up conversion means a source-world axis is not automatically the loaded node's local axis: validate the exported result.

Enable custom-property/extras export in the installed Blender glTF exporter. Example properties on a control, expressed here as JSON-compatible data:

```json
{
  "ui_type": "knob",
  "parameter_id": "bass",
  "min_angle": -135,
  "max_angle": 135,
  "rest_angle": 0,
  "rotation_axis": "Y",
  "rotation_sign": -1,
  "interaction": "vertical_drag",
  "hit_target": "HIT_BASS"
}
```

Define angles in degrees about the loaded node's local axis. In this convention `min_angle`, `max_angle` and `rest_angle` are calibration coordinates before applying direction; apply `rotation_sign` once to the angle difference. If existing metadata stores already-signed physical angles, preserve that convention and do not apply another sign. Record which convention is used.

For a discrete switch provide `ui_type = "toggle"`, its actual boolean/choice `parameter_id`, `state_count`, local axis, `state_angles`, `rest_angle`, `state_labels` and a hit-target name. A three-way selector may use `ampMode` with three entries; a two-state power lever must declare two. Angles must come from the actual switch travel, not a universal amp angle. Indicators use `ui_type = "indicator"` and a derived `state_id`, such as `power`; they are not extra host parameters. Multiple levers may deliberately share one logical parameter when the product requires coupled motion. Two alternative input nodes may similarly reference one choice parameter with product/manual-defined labels and distinct indices; one parameter binding serves both targets.

A pull-capable knob has two independent transforms and normally two parameters. Use a pull parent at the shaft datum and a rotary child at the same axis; translate the parent between recorded push/pull offsets and rotate the child from its own rest quaternion. Give the cap/pull region and rotary rim separate forgiving hit targets when one proxy cannot express both gestures. This keeps a binary push/pull update from changing the continuous rotation, and vice versa.

Semantic interactive nodes and their hit targets must have unique, explicitly assigned names in the derivative before export. Blender auto-suffixes such as `.001` and realized duplicate instances are not stable semantic IDs. Inspect the raw exported node list too: fail on duplicate contract names, missing expected names or unexpected suffixed replacements before a loader can rename them. Do not rely on `getObjectByName()` returning an arbitrary first match. Static construction names outside the contract need not be renamed cosmetically.

## Validation manifest example

Keep an expected contract beside the GLB, independently maintained from the exported `userData`. This small example describes a one-knob/two-input device; extend it for the actual product, not a fixed amp control count. Positions are illustrative runtime-frame meters; replace them with evaluated camera data.

```json
{
  "schema_version": 1,
  "asset": "gear.glb",
  "root": "GEAR_ROOT",
  "parameters": {
    "gain": { "type": "continuous" },
    "inputMode": { "type": "choice", "choices": ["Regular", "High"] }
  },
  "nodes": [
    { "name": "CTRL_GAIN", "parent": "GEAR_ROOT", "ui_type": "knob", "parameter_id": "gain", "rotation_axis": "Y", "rotation_sign": -1, "min_angle": -135, "max_angle": 135, "rest_angle": 0, "hit_target": "HIT_GAIN" },
    { "name": "INPUT_REGULAR", "parent": "GEAR_ROOT", "ui_type": "input", "parameter_id": "inputMode", "choice_index": 0, "hit_target": "HIT_INPUT_REGULAR" },
    { "name": "INPUT_HIGH", "parent": "GEAR_ROOT", "ui_type": "input", "parameter_id": "inputMode", "choice_index": 1, "hit_target": "HIT_INPUT_HIGH" }
  ],
  "hit_targets": [
    { "name": "HIT_GAIN", "parent": "CTRL_GAIN" },
    { "name": "HIT_INPUT_REGULAR", "parent": "INPUT_REGULAR" },
    { "name": "HIT_INPUT_HIGH", "parent": "INPUT_HIGH" }
  ],
  "camera_presets_file": "runtime_camera_presets.json",
  "expected_camera_presets": {
    "Front": { "position": [0, 0.2, 1], "target": [0, 0.2, 0], "up": [0, 1, 0], "vertical_fov_degrees": 35, "min_distance": 0.3, "max_distance": 2 },
    "Controls": { "position": [0, 0.25, 0.45], "target": [0, 0.2, 0], "up": [0, 1, 0], "vertical_fov_degrees": 35, "min_distance": 0.25, "max_distance": 1 }
  }
}
```

The manifest is validation input, not another parameter store or a glTF-standard schema. Compare each expected node/parent and metadata field against parsed GLB nodes/extras, and compare the separate preset file against `expected_camera_presets`. `camera_presets_file` identifies the sole runtime camera source; `expected_camera_presets` is an independent expected-value snapshot used only by QA, never a second production source or runtime fallback. Validate unique names, exactly one root, finite camera vectors, valid FOV/distance ranges and every referenced hit target. Include static nodes only if their identity is part of the application contract. Do not generate expected values from the same possibly broken export and call that independent validation.

`choice_index` is the example's exported zero-based APVTS choice index. Replace its illustrative Regular/High labels and ordering with the product/manual-defined choices, such as High/Low, input 1/2 or Regular/High. Preserve an existing equivalent field such as `choice_value` rather than renaming a working contract; choose one field per product and validate it consistently. On a jack hit, resolve its `parameter_id` and write the index divided by `(choiceCount - 1)` through that binding (for a one-choice parameter use 0). Reject noninteger/out-of-range indices. Node names identify geometry; never infer DSP semantics from their spelling. When adding a toggle, include its expected `state_count`, `state_labels`, `state_angles`, axis and rest angle in the same manifest.

A source-world axis is not automatically the loaded node's local axis, and a note written for the master does not describe the exported transform. `glb_validate.py` notes a knob whose extents across its declared `rotation_axis` are unequal or off-centre in the node's own frame (a heuristic: it cannot see `rotation_sign`, and a knob as tall as it is wide passes on any axis), and a `rest_angle` outside its range. The page asserts at start-up that the default parameter values reproduce the exported rest pose.

Three.js reads extras through `object.userData`. Validate finite angles, valid axis/sign, state array lengths, unique node names and resolved target names at startup. Register by metadata against the processor's supported parameter IDs; do not silently create a host parameter for every mesh.

## Dedicated hit targets

Use slightly enlarged low-poly cylinders/boxes for `HIT_BASS`, `HIT_SWITCH`, `HIT_INPUT_HIGH` and `HIT_INPUT_REGULAR`. Test close neighbors at real editor size. Export proxies deliberately, or generate them in Three.js when changing Blender is unnecessary. Keep them out of the production camera's render layers while enabling the raycaster's proxy layer; expose a debug overlay. Raycast only the explicit proxy list, never the entire detailed amp. Verify proxy transforms after every camera and control pose change.

## Export gate

Select only the export collection/objects using options supported by the installed exporter. Exclude cutters, library display copies, studio rigs and helpers without runtime roles. Preserve required semantic parent nodes and extras, UVs, normals, material regions and intentional open surfaces. Do not weld or fill all boundaries indiscriminately.

Inspect GLB structure and a fresh load for units/bounds, control count, pivots, material coverage and finite transforms. Deliver source provenance, derivative, GLB, metadata convention and camera presets. Once it loads correctly, looks acceptable at target size/zoom, has working semantic interactions and reasonable measured costs, proceed to JUCE integration. Revisit asset optimization only for measured bottlenecks.
