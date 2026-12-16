# Reproducible runtime derivatives and geometry fidelity

How to build a runtime GLB as a reproducible derivative of a protected Blender master, and why reducing visible geometry is the riskiest optimization in the pipeline. Extends [runtime export](runtime-export.md); materials belong to [runtime PBR](../../guitar-gear-materials/references/runtime-pbr.md) and acceptance to the [visual oracle](../../guitar-gear-qa/references/visual-oracle.md).

## Bundled tools

Standard-library Python: no Blender, no numpy, nothing from the case-study workspaces. Each runs a `--self-test`.

| Tool | Use |
|---|---|
| [`scripts/normal_audit.py`](../scripts/normal_audit.py) | `--mesh ASSET.glb`: one file against itself, before the first bake ([below](#audit-the-mesh-before-the-first-bake)). Two files: candidate GLB against reference GLB. Reports positional, corner, **in-face** and flat-face normal deviation, plus the normal with the tangent-space normal map applied. Points are split into flat and curved bins; degenerate triangles and unreachable points are reported separately; thresholds give an exit code. `--make-fixtures DIR` writes the synthetic fillet demonstration: a candidate with 0 positional and 0 corner error that still fails in-face. About 3–5 s for 100k triangles; 18 s for a 249k-against-598k pair (Apple M5 Max). |
| [`scripts/glb_validate.py`](../scripts/glb_validate.py) | a GLB checked against a hand-written JSON contract ([example](../examples/glb_contract.example.json)): semantic nodes and parents, extras, hit proxies, unique names, no `.001` suffixes, one root, finite transforms, materials, extension allow-list, images, cameras and lights. `--compare other.glb` hashes every buffer view and JSON section to check a repeat build. Notes, never failures: double-sided materials, a knob whose extents do not fit its declared axis, bytes per texel of each image. |

**Limitations:**
- "Unreachable" means no reference surface within the search radius, not "no camera sees it". The case study's audit also excluded faces no camera can see, so its in-face share was lower (5.4 % against 6.1 % on the same knob).
- Draco, meshopt and quantized meshes are rejected.
- JPEG or KTX2 normal maps, and `KHR_texture_transform`, are listed as skipped.

**Evidence (historical; not needed to use the tools).** Three products, each a labelled case study, not a template:
- **Case study A:** an overdrive pedal, its runtime build script and report.
- **Case study B:** a chorus pedal, its builds B2 and B3 and their reports.
- **Case study D:** a later pedal whose first export was recovered in a measured pass.

| Label | Meaning |
|---|---|
| **Validated** | implemented and evidenced, or owner-accepted |
| **Case-study value** | a number that worked there; derive your own |
| **Rejected** | tried and turned down, with the reason |
| **Limitation** | a known gap |

## Contents

- [Protect the master, build a derivative](#protect-the-master-build-a-derivative)
- [Make the build reproducible](#make-the-build-reproducible)
- [Gates are necessary, not sufficient](#gates-are-necessary-not-sufficient)
- [Reduce invisible geometry, not glossy geometry](#reduce-invisible-geometry-not-glossy-geometry)
- [Audit the mesh before the first bake](#audit-the-mesh-before-the-first-bake)
- [Audit shading normals, not only positions](#audit-shading-normals-not-only-positions)
- [The B2 knob case](#the-b2-knob-case)
- [Rules](#rules)

## Protect the master, build a derivative

**Validated (case studies A and B):**
- **Hash the master.** The build script asserts the master `.blend`'s SHA-256 before it starts and again after export; audits and probes assert it at their end. A changed master stops the build.
- **Guard the directories.** The script refuses to write into the master's directory or into earlier accepted stages' directories.
- **Never save the master.** Open it, convert in memory, and save the derivative separately: `save_as_mainfile(copy=True)`. Case study B also hashed the master's whole folder (373 files) before and after the stage and found it identical.
- **Record the build in a manifest beside the GLB:**
  - Blender version (`bpy.app.version_string`; 5.2.1 LTS in both);
  - glTF exporter version (from the GLB `generator`);
  - master SHA and asset SHA;
  - bake settings;
  - map sizes and texel densities.
- **Key the bake cache to its inputs:** master SHA, bake settings, image sizes, AO distance and a digest of the UVs. A cache that outlives its inputs ships stale textures.
- **Order matters.** Case study B2's build (abridged):
  1. collect source objects;
  2. count the master's evaluated triangles and snapshot master meshes and corner normals;
  3. record pivots and extras;
  4. convert evaluated meshes;
  5. **restore the master's material slots**, which conversion drops for object-linked materials;
  6. geometry changes, then triangulate (custom normals kept, zero degenerate triangles asserted);
  7. **bake, before any join**;
  8. join into semantic nodes, add hit proxies, export, orthonormalise tangents.

  Both bake each part from its own material before joining, because joining loses per-object wear localisation ([object-linked materials](runtime-export.md#evaluated-conversion-and-consolidation)).
- **Cameras ship as data.** Case studies A and B export no cameras or lights. Presets live in a JSON file that is checked against the accepted stage (case study B: byte-identical to the previous stage's file).
- **Re-import fresh.** Inspect the exported GLB in a clean Blender with `--factory-startup --disable-autoexec`, and validate it with a standard-library validator whose expected values were written by hand. Expected values generated from the same export validate nothing.

## Make the build reproducible

- **Validated (case study B2):** two clean rebuilds gave a byte-identical GLB, 0 of 224 buffer views different (SHA-256 per buffer view). Two changes were needed:
  - **single-threaded baking** (`--threads 1`);
  - **a fixed perpendicular tangent** for faces with zero UV area, instead of whatever the exporter produced.
- **Limitation:** a cold re-bake into an empty cache still differed in 1 of 224 views: 2 texels of one image, by 1 code. Treat the bake cache as a source artifact and record its file list and digest.
- **Limitation (case study A):** no repeat-build comparison existed. Two builds of equal size had different SHA-256s, and the logs cannot tell whether the script changed in between. Without a repeat check, "the GLB changed" cannot be told apart from "the build is not deterministic".
- **Limitation:** Cycles on the Metal GPU crashed in its kernel cache when two Blender processes baked concurrently. Run bakes alone.
- **A `.blend` is not byte-reproducible.** Compare its content with a digest of the meaningful data, not with a file hash.

## Gates are necessary, not sufficient

Case study B2 passed every gate it had:
- the semantic contract;
- the glTF validator;
- the fresh re-import;
- a position audit within 11 µm of the master;
- host integration.

The owner then **rejected** it on visual quality: its lighting, LED, hardware texture density and knob shading were all below standard (diagnosed in B3). Some defects only became visible after the gates had passed:
- a dark band on the knob skirts;
- fine lines on the knob flutes.

A gate checks what it measures. Structural and positional gates cannot see shading, reflection or material identity. Establish the [visual oracle](../../guitar-gear-qa/references/visual-oracle.md) first, then build gates that protect it.

## Reduce invisible geometry, not glossy geometry

- **Accepted in one product:** most of a large triangle count went without collapsing anything visible. An engraved cap became a flat cap with a normal map baked selected-to-active from the engraving; faces no camera can reach were deleted and a dark interior liner added so image-based light cannot tint the cavity ([export rules](runtime-export.md#what-a-rasteriser-needs-from-the-export)); knob bodies were un-subdivided with a chord error of micrometres; the visible hardware stayed unreduced.
- **Rejected in another:** a global triangle target; reducing plated hardware (threads, nuts and washers were clean only unreduced); curvature-guarded collapse, which folded triangles over and still left wrong normals inside faces; an un-subdivide that moved a visible lip.
- **Accepted there instead:** no reduction at all. Profiling showed frames well inside the display interval on the tested GPU, so geometry was not the bottleneck. A weaker GPU may answer differently: profile it first.
- **A baked normal is not relief at grazing angles.** A flat cap with a baked normal was accepted at one product's cameras and did not read as a shallow relief at another's grazing views: no parallax, no silhouette. Decide per part from the camera envelope; there is no fixed rule.
- **Visibility probes can mislead.** A probe of 80 directions called a part unreachable; 2,400 directions found rays escaping. Drop nothing on a coarse probe.

The numbers are in the [geometry case studies](runtime-geometry-case-studies.md#reductions).

## Audit the mesh before the first bake

**A path tracer hides mesh faults that a rasteriser draws.** Zero-area faces and stored normals far off a flat face show nothing in Cycles. A real-time renderer draws them as radial ticks on a ring, notches on threads and dark wedges, and a bake has no tangent and no texel for them. In case study D a bushing's stored normals were more than 60° off its faces and most of a thread ring's triangles had no area; the master's renders showed neither.

Run `normal_audit.py --mesh` on a full-resolution GLB of the export set before the first bake, and again on the runtime GLB:

| Reported | Status | What to do |
|---|---|---|
| non-finite data, normals not of unit length | defect (exit 1) | fix the export |
| zero-area triangles, zero-length edges | warning | in the source: drop the faces, weld, before unwrapping |
| stored normals over 30° off a planar patch | warning, a heuristic | re-shade from the geometry (sharp over an angle) in the derivative; read the printed distribution before trusting the threshold |
| edges shared by more than two triangles | warning | smooth shading has no single answer there |
| open edges | information | normal on shells; a place to look for gaps into a cavity |

The audit reports and repairs nothing: what to weld, drop or re-shade is a modelling decision. Check a repair by running the audit again and by a matched close view. Warnings fail only with `--strict`.

## Audit shading normals, not only positions

**Why positions are not enough.** Collapse-based decimation minimises positional error and is blind to normals. A collapse can leave a large triangle running from a fillet's end across a flat wall. The renderer then interpolates the fillet's tilt across the wall, so a highlight bends or darkens where the surface is in fact flat. Glossy and metal surfaces show it at once.

**Case study B's audit** (Validated; ported as `normal_audit.py`, which reproduces its normal-map-applied figures on the same knob: 0.83 % against 0.80 % over 5°, the same p99 and maximum):
- **Read the GLB the way a renderer does.** For each exported triangle, sample 7 points: the 3 corners, plus the centroid and the 3 edge midpoints for the **in-face** measure.
- **Compare with the master's interpolated normal at the nearest point.** Try every master triangle within 20 µm and keep the best match.
- **Measure again with the normal map applied** (`n = T·x + B·y + N·z`, read bilinearly). That is the normal that actually shades.
- **Report:**
  - median, 99th percentile, maximum, and the share of points over 2° and over 5°;
  - reachable and unreachable surface separately.
- **Set a pass threshold before reading the result.** Case study B's audit reported 0.7–1.2 % of knob points over 5° with no threshold, and the part was first rated "equivalent". A later control build proved the defect real.

## The B2 knob case

A dark band on reduced knob skirts passed every structural gate and survived every obvious fix. Removing the knob's textures, stopping it casting shadows and copying the master's normals to every corner each left the band unchanged: the normals **inside** the faces were still wrong. Baking each reduced part's normal map from the master part's surface (selected-to-active, enough samples to leave no grain) reduced it; fine lines stayed on the flutes at the closest zoom, and a control build at the master's tessellation had none. **Do not claim that normal-map baking always repairs collapsed geometry.** The tests in order, with their numbers: [geometry case studies](runtime-geometry-case-studies.md#the-knob-case).

## Rules

1. Establish and approve the high-fidelity reference first; reduce later, and only with evidence. Audit the mesh before the first bake.
2. Profile the target before reducing: triangles, draw calls, frame time, and per-pass costs such as shadow and transmission passes.
3. No global triangle target without a measured reason.
4. Remove what cannot be seen first:
   - unreachable faces, verified with enough probe directions;
   - hidden internals;
   - construction history;
   - relief that a normal map reproduces, verified by correlation on the relief.
5. Keep silhouette-critical, glossy and visually prominent hardware unreduced unless a matched close-up at maximum zoom accepts the reduction.
6. Preserve curvature boundaries:
   - fillets;
   - thin bevels;
   - flutes and lands;
   - machining rings and thread crests.
7. Audit normals inside faces and after the normal map, with a pass threshold, and look at low-angle specular highlights.
8. Change one variable at a time, compare matched views, and keep a control build that isolates the suspect change.
9. Reject a reduction whose measured benefit does not pay for its visual cost.
