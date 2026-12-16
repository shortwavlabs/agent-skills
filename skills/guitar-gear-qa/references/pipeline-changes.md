# Runtime pipeline: entering a later phase

Part of [the runtime pipeline](runtime-pipeline.md). Read when the task is a change to an editor whose earlier phases are already accepted.

## Entering a later phase

The four phases are the route for a **new** pipeline. A narrow change does not restart them. Enter at the phase the change belongs to when the earlier phases have milestone manifests (or [acceptance recorded before them](pipeline-milestones.md#milestone-manifest)), their recorded inputs still have the recorded digests (`milestone.py check` says so), and the change leaves those inputs alone. What a change invalidates:

| Change | Invalidates | Repeat |
|---|---|---|
| Interface outside the 3D scene (a tooltip, a menu, text) | Nothing in A to C | The function changed. No new export |
| Shader, material, light, probe, tone mapping, renderer setting, renderer version | Visual acceptance and both oracles | Capture again and compare with the oracle; a visible difference goes to the owner |
| Geometry or export of the asset | The asset checks and the views that show it; B when nodes, pivots or names changed | Validators, the affected views, the affected controls |
| Texture size, format or compression | Nothing, if a thresholded comparison passes and the crops were reviewed | Comparison with the accepted look, owner for a visible change, memory measured again |
| Control binding, hit target, display logic | B for that control | Its states and views |
| Resource release, scheduling, lifecycle, memory | Nothing visual, if every view stays identical | Identical-view comparison, then profiling **in the target WebView** |
| WebView, OS or host update | The target-WebView oracle's provenance | Capture again in the target, thresholded comparison, the early check's baseline |
| The master | Everything after it | From A |
