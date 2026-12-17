# Control patterns for 3D plugin editors

Worked patterns for [the interactive 3D editor](threejs-webview-ui.md), to read when the product has the control in question. The rules they apply (one authority per logical state, several subscribers, absolute poses) are in that reference; these are examples exercised in real plugin implementations, not a state table to copy.

## One selector, one choice parameter

For a product whose three-way amp toggle genuinely selects Channel 1 / Off / Channel 2, create one `AudioParameterChoice`, such as `ampMode`, with those labels and default index 1. Remove redundant independent power/channel parameters and relays. Keep shipped IDs/order compatible or implement an explicit state migration; a pre-release rename must document old-state behavior.

| Index | Normalized | Physical pose | Power | CH1 | CH2 |
|---|---|---|---|---|---|
| 0: Channel 1 | 0.0 | UP | on | on | off |
| 1: Off | 0.5 | CENTER | off | off | off |
| 2: Channel 2 | 1.0 | DOWN | on | off | on |

Snap finite normalized input with `Math.round(Math.min(1, Math.max(0, u)) * 2)`; writes use `index / 2`. APVTS choice quantization and frontend snapping must agree, including automation at intermediate values. All switch and lamp subscribers consume this same choice. Do not feed derived visual updates back into the parameter.

Expose `enum class AmpMode { channel1 = 0, off = 1, channel2 = 2 };` and a DSP-facing `getAmpMode()` that safely converts the raw choice index. Cache its atomic parameter pointer during setup. Define Off audio behavior from the existing DSP contract; otherwise leave an explicit TODO. Never infer silence/bypass/modeled power-off from the artwork or add DSP switching during a UI-only task.

Another product may expose one `ampEnabled` boolean through two synchronized levers and a pilot lamp. Give it one relay/attachment/binding; every lever and indicator subscribes to the same normalized state, and clicking either lever edits that binding. Derive transforms and lamp state one-way from the parameter and test both entry points. Do not introduce a second standby boolean unless the DSP/product contract truly permits an independent state.

As an optional extension, the same subscriber may modulate a cloned per-instance tube-heater emissive material. Keep the glow restrained and avoid a dynamic light or bloom unless target-size comparison justifies it; report it as a recommendation, not an implemented feature, until the target runtime validates it.

For two alternative input jacks, use one choice parameter whose labels and order come from the product/manual; examples include High/Low, input 1/2 and Regular/High. Read each target's exported choice-index field as defined in the validation manifest (the `guitar-gear-modeling` skill's runtime-export reference); preserve an existing `choice_index`/`choice_value` contract and do not special-case the node name. Clicking a jack writes its verified choice index. Name and derive any DSP-facing flag from that contract rather than geometry spelling. These alternative physical sockets do not imply two audio buses or two independent booleans. Keep the existing plugin bus layout.

Derive a plug's position/visibility from `inputMode`: attach it to the selected jack frame. A lightweight cable is optional visual state, never another parameter authority. Implement click-to-select before drag-and-drop cable interaction. A debug readout should expose the enum index/label and selected jack so tests can compare the physical representation to host state.

## Pull/rotate controls

A pull-capable rotary has two degrees of freedom and usually two host parameters: continuous rotation plus a binary mechanical position. Export a pull parent with a rotary child and independent metadata/hit targets. Bind rotation to the continuous parameter and parent translation to the binary parameter, each from its cached rest transform. Clicking or keyboard-activating the pull cap edits only the binary state; dragging the rotary rim edits only rotation. Verify all four endpoint combinations and repeat updates to catch transform drift.

Expose those two actions as two accessible semantic controls—for example, a `Clean Volume` range and a `Bright` toggle—even when both highlight the same physical knob. Avoiding duplicate focus targets means one accessible target per action, not hiding the pull action because rotation already has one.

## Plugin utilities and camera controls

Keep software-only utilities in ordinary accessible chrome rather than inventing historical hardware. Input/output trim, cabinet simulation and a view selector are typical header controls; register them in the same parameter registry/APVTS contract when they are host state, but explicitly exclude them from the GLB's expected physical-control nodes. A camera preset/view selector is presentation state unless the product explicitly needs it automated or serialized. It may activate Front, Front 3/4, Rear or Controls presets while the canvas still permits bounded orbit/zoom.

## Status

Three-position selection, physical jack choice, pull/rotate controls and multiple mechanical subscribers have been exercised across real plugin implementations; adapt the pattern to the target product rather than treating any one state table as universal. Cable dragging and optional tube-heater glow remain recommendations until the target product implements and validates them.
