# Runtime export: validation manifest example

Part of [runtime export](runtime-export.md). Read when writing or checking the export's validation manifest.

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
