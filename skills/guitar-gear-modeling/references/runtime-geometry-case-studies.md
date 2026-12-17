# Geometry case studies: reductions and the knob case

Optional reading. The rules are in [reproducible derivatives and geometry fidelity](runtime-derivative-and-geometry-fidelity.md); this file keeps the numbers. Every number is a **case-study value**.

## Reductions

**Validated (case study A):** 1,657,368 → 240,074 triangles, mostly without collapsing anything visible:
- the 1.26 M-triangle engraved cap was replaced by a flat cap carrying a normal map baked selected-to-active from the engraving (correlation 0.97 on groove walls);
- faces that no camera can reach were deleted, and a dark interior liner was added so image-based light cannot tint the cavity;
- the knob bodies were reduced with Un-Subdivide (`iterations` 2): 384 → 192 radial segments, about 3 µm chord error;
- the visible hardware kept 153,888 triangles, unreduced.

**Rejected (case study B2):**
- **The triangle target.** B2 aimed at ≤ 250,000 triangles. The master shows 597,500, and B2 reached 249,168 by reducing 7 part families, 409,308 → 59,598. The largest was the knob bodies: 326,400 → 40,800, ratio 0.125.
- **Reducing plated hardware.** Threads, nuts and washers were clean only unreduced.
- **Curvature-guarded collapse** at 1°, 2° and 4°. It folded triangles over, kept 345,086 triangles at 1°, and still left 9 % of knob in-face points more than 2° off.
- **An earlier un-subdivide**, which moved the knob insert lip by 0.47 mm.

**Validated (case study B3, the accepted asset):**
- no reduction at all: 597,676 triangles;
- profiling then showed frames of 1–5 ms against a 16.7 ms display interval on the tested GPU, so geometry was **not a bottleneck there** and reduction was not pursued.

**Limitation:** a weaker GPU may answer differently. Profile it first.

**A baked normal is not relief at grazing angles.** The flat cap above was accepted at that product's cameras. On another product a flat cap with a baked normal did not read as a shallow relief at grazing views: no parallax, no silhouette. Decide per part from the camera envelope; there is no fixed rule.

**Visibility probes can mislead.** An 80-direction visibility probe called the pot bushings unreachable. A 2,400-direction probe found rays escaping. No part was dropped on the coarse result.

## The knob case

How the cause of the dark band on the knob skirts was established, one variable at a time (Validated):

| Test | Result |
|---|---|
| Knob AO, normal map, all textures removed | band unchanged: not a texture |
| Knob bodies stopped from casting shadows | band unchanged |
| GLB corner normals against the master | > 5° off at 8.8 % of hardware corners, 1.1–1.4 % of knob corners |
| The master's normals copied to every corner | corners exact, **band unchanged** |
| Normals **inside** faces | still > 5° off at about 6 % of knob points |

**Fixes tried:**
- **Kept, not sufficient alone:** copying the master's normals to the corners.
- **Adopted:** baking each reduced part's normal map from the **master part's surface**:
  - selected-to-active;
  - 40 µm cage, 0.2 mm ray distance;
  - 128 samples (16 samples left grain in the normal map).

  Result: in-face p99 16.9° and 5.5 % over 5°; with the normal map applied, 0.7–1.2 % over 5°.
- **Not repaired:** fine lines remained on the knob flutes at the closest zoom.
  - **The control:** a build with the knob bodies at the master's tessellation (533,158 triangles) had no lines. The normal map differed at 20 % of texels, stepping at the boundaries between flutes and lands.
  - **The rating:** "Degraded at the closest zoom".
  - **Do not claim normal-map baking always repairs collapsed geometry.** It did not here.
