# Runtime QA report template

For [runtime QA](runtime-qa.md). Copy into the project's existing QA record; fill measured values and evidence, not preset PASS entries.

```text
Source revision/hash / derivative / GLB hash:
Blender / Three.js / JUCE / frontend package versions:
OS / WebView backend / DAW / plugin format:
Editor pixels / DPR / camera / zoom:

Asset metric                   Before   After   Measurement method
GLB bytes:
Nodes / mesh nodes:
Unique mesh data / materials:
Unique textures / image dimensions:
Estimated decoded image memory:
Unique / scene-expanded asset triangles:
Interactive controls / hit targets:
Camera presets:

Frame/runtime metric           Before   After   Camera, size, DPR, passes
Rendered triangles / draw calls:
GLB load / editor open time:

Instances   Visible editors   Audio callback   CPU visible/hidden   GPU idle   RSS/memory delta
1:
(each step of the ladder):
(largest expected count):
Repeated open/close cleanup evidence:

Editor activity                Frames/s   Bridge msgs/s (in/out)   Main / content / GPU process CPU
Idle:
Audio playing:
Direct manipulation:
Host automation:

Performance candidate          Benefit measured   Views and tiers compared   ACCEPT / REJECT and reason

Criterion — PASS / FAIL / NOT CHECKED / NOT APPLICABLE — evidence
Master preserved / final export provenance:
Hierarchy / extras / no helper leakage:
Pivot and 0 / 0.5 / 1 calibration:
Switch / input / indicators:
Hit targets / camera / orbit / zoom:
Keyboard / visible focus / screen-reader state / no focus trap:
Legal state-space / impossible combinations:
Text / cloth / material parity:
Idle rendering / cleanup / instance isolation:
Offline embedded assets / target backend:
Recorded automation and visual playback:
Editor / plugin / DAW state restore:
Remaining limitations and measured bottlenecks:
```
