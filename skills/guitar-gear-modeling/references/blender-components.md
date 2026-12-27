# Products from a specification: the Blender Components workflow

Blender Components is Shortwav Labs' library and command (`pedal`) that builds a guitar pedal from a declarative
specification: components from a catalog, an automatic layout, finishes, engraving and ageing, an editable Blender
master, a runtime GLB with its contract, and 2D compositing layers. **It is the authoritative implementation.** The
gear skills describe how to use it and how to judge its results; they do not reimplement any of it. Where a skill's
older, hand-built procedure and this workflow both apply, prefer this workflow and fall back to the hand-built one
for what the boundaries below exclude.

**The integration is optional.** Nothing else in the gear skills needs it: without access to the repository, model,
texture, audit and render by hand as the rest of these skills describe, and skip this page.

The repository is private (`shortwavlabs/blender-components`); access is the owner's to grant. The revision these
pages were written against is pinned in [`blender_components_pin.json`](../scripts/blender_components_pin.json): a
commit not yet on that repository's default branch (see [the pin and merging](#the-pin-and-merging)). Check a
checkout against it before trusting a command here.

## Set up, once

```bash
git clone git@github.com:shortwavlabs/blender-components.git
```

```bash
export BLENDER_COMPONENTS="$PWD/blender-components"
```

```bash
git -C "$BLENDER_COMPONENTS" checkout 739e958dd5538e51a095f949efffdf200a79f048
```

```bash
python3 scripts/bc_product.py --doctor
```

Needs: Python 3 (standard library only; run on 3.15, older versions untested), `git`, and Blender 5.2 for the
steps marked Blender (its path in the `BLENDER` environment variable when it is not the default application on
macOS). Nothing else is installed. `scripts/...` below is this skill's folder; `./pedal` stands for
`"$BLENDER_COMPONENTS"/pedal`, which can be run from anywhere; `docs/`, `examples/`, `products/` and `tools/` are
folders of the checkout.

## One command, two forms

The two forms give different things. Choose by what the result is for.

**Fast structural export** (seconds on the demonstrations; five minutes on one product with engraved, aged finishes): nodes, pivots, contract and validation are final; materials are the master's
as the exporter translates them, constants where a material is procedural. Use it to check a specification, wire an
editor and test interaction. Do not judge the look from it.

```bash
python3 scripts/bc_product.py "$BLENDER_COMPONENTS/examples/layout/kiln/spec.json" --out out/kiln --runtime --master-materials
```

**Baked runtime export** (minutes or more): the master's materials baked to base colour, occlusion-roughness-
metallic and normal maps by family, relief baked onto flat geometry and conservative reductions with `--optimize`.
This is the form to look at, to put before the owner and, once accepted by eye, to ship. The one asset made this
way at the pinned commit passes both validators; its close-up defects are in the boundaries.

```bash
python3 scripts/bc_product.py "$BLENDER_COMPONENTS/examples/layout/kiln/spec.json" --out out/kiln_baked --runtime --optimize
```

[`bc_product.py`](../scripts/bc_product.py) runs the steps of the table below in order and stops at the first that
fails with that step's own problems. Both forms were run on the KILN example: the fast form at an earlier commit in
11 seconds; the baked, optimized form at the pinned commit (clean tree) in 219 seconds, 204 of them the bake, on an
Apple-silicon Mac with a Metal GPU. That run exercised the bake, the glass lamp and the reductions; KILN
has no relief and no ageing, so **baked relief and aged finishes have not been run through this command**. **A bake's time depends on the geometry, the texture sizes and the
machine**: earlier baked exports of small products took 6 to 7 minutes, an enclosure with 3.3 million triangles of relief
33 minutes. Measure a product once before planning around a figure.

`DIR/product_run.json` records the checkout as it was found (its actual commit, whether it descends from the pin,
whether its working tree was clean) and each step's command, status and seconds. It is a local record: its paths
under `DIR`, the checkout and the home folder are shortened to `DIR`, `BLENDER_COMPONENTS` and `~` (a path
elsewhere, such as an `--assets` folder on another volume, is kept as given), and the command adds it to
`DIR/.gitignore`. A run from a
modified tree is not evidence about any commit: say so when citing it.

Also: `--render` for preview renders, `--layers VIEW` for 2D layers of one view, `--assets FOLDER` for a product's
own fonts and artwork, `--profile FILE` for an editor's texture densities, `--dry-run` to print the commands only,
`--replace` for a second run into the same folder.

## The steps

| Step | Command | Blender | Gives |
|---|---|---|---|
| Discover | `./pedal info components` (also `enclosures`, `finishes`, `surfaces`, `ageing`, `views`, `schema`, `exit-codes`) | no | the catalog: what can be placed, with which variants and motion; which finish, relief and ageing a part accepts |
| Specify | write `SPEC` (JSON; `docs/PEDAL-SPEC.md` names every field) | no | start from `examples/layout/kiln/spec.json` (knobs), `tideway` (mixed controls), `sixfold` (sliders), or a product under `products/` |
| Validate | `./pedal validate SPEC` | no | every problem with its path in the file; nothing is guessed or silently skipped |
| Lay out | `./pedal layout SPEC --svg layout.svg` | no | positions from `layout.arrange` (rows, columns, grids, gaps, anchors), legends and dials, drawn as SVG: look at it before building |
| Resolve | `./pedal resolve SPEC -o plan.json` | no | the plan: every dimension, material and mark decided, with digests |
| Build | `./pedal build plan.json -o OUTPUT` | yes, seconds | `OUTPUT/product.blend`, the editable master, and a manifest of every file |
| Check | `./pedal check OUTPUT` | yes, seconds | the built scene against its plan; status 5 on a failed check |
| Render | `./pedal render OUTPUT --preview [--view NAME] [--state CONTROL=VALUE]` | yes, path traced | frames of the plan's views, in any control state |
| Export | `./pedal export OUTPUT -o RUNTIME [--optimize] [--profile FILE]` | yes; seconds to minutes with `--materials master`, minutes or more baked | the GLB, `runtime_contract.json`, `runtime_manifest.json`, `validation.json`, camera presets |
| Layers | `./pedal export OUTPUT --layers FOLDER --view NAME` | yes, seconds a frame at preview quality | 2D compositing layers, `layers.json`, a recomposition check |

Every command prints one JSON object and ends with a status from `./pedal info exit-codes` (0 done, 2 invalid,
3 the layout conflicts, 4 build failed, 5 a check failed, 6 a render failed, 64 usage, 66 an input is missing or
changed, 69 a tool is unavailable, 70 internal). The master is never changed by render, check or export.

## What each area covers

- **Components and catalog.** Controls (knobs, selectors, toggles, sliders, footswitches, buttons), lamps,
  connectors and enclosures, each with its pivot, travel and mounting. Ask the catalog; do not model a part the
  catalog holds, and do not invent a component id.
- **Specifications and examples.** One JSON file a product; specification versions 1.0 to 1.2 are read, another
  is refused. A finished product's canonical file is `products/<name>/product.json` with its portable assets.
- **Layout.** Declarative: containers, gaps, alignment, anchors to the panel or to a sibling, reserved room for
  legends, switch states ordered by angle. A conflict is a refusal with the two things that collide.
- **Materials, engraving, ageing.** Powder coats (plain, striped, split into regions), inks, plated and worn
  metals; procedural or supplied relief, engraved, with keep-outs around controls and legends; ageing by presets or
  named mechanisms. `./pedal info ageing` and `surfaces` say which combination is supported: an unsupported one is
  refused.
- **Runtime export.** Stable node names (`CTRL_`, `SWITCH_`, `SLIDE_`, `LED_`, `VIS_`, `HIT_`, `IND_`), pivots
  without scale, movement metadata, hit proxies, baked base colour, occlusion-roughness-metallic and normal maps by
  material family, a glass or emissive lamp with both states in the manifest, flat print, optional baked relief
  (`--relief baked`, the default with `--optimize`), an optional legacy name map (`--names`), an editor profile for
  texture density (`--profile`). The contract in this skill's validator's shape is `RUNTIME/expected_contract.json`:

```bash
python3 scripts/glb_validate.py out/kiln/runtime/kiln.glb --contract out/kiln/runtime/expected_contract.json
```

  It checks, beside the contract, that material names are unique and that every texture-coordinate set a material
  reads is a vertex attribute of the primitives drawn with it. `pedal export` runs the checkout's own validator
  (`validation.json`, rows G0 to G11); the two agree on the assets tested and on planted faults (the checkout's
  `tests/test_p5_validators.py`). Before the pinned commit an export could pass its own validation and fail this one.

- **2D compositing.** An opaque background, a frame a control position or state, lamp and state-mark layers, a
  manifest with drawing order, boxes, pivots in pixels and parameter bindings.
- **Validation.** `validation.json` beside the GLB (rows G0 to G11), `pedal check` on the master, the recomposition
  result in `layers.json`. A real-time look: `python3 "$BLENDER_COMPONENTS"/tools/runtime_viewer/server.py FOLDER --port 8770`,
  then the page it serves on 127.0.0.1 (three.js 0.170.0, vendored, offline).
- **Resources.** Blender steps run through the checkout's storage guard when the resource-budgeting skill is set
  up. A master-materials export took seconds on the three demonstrations and 300 s on SALTMARSH, all of it the
  glTF exporter writing that product's materials. A baked export's time is not a constant: 3.5 to 7 minutes were
  measured on small products on one machine, 33 minutes on an enclosure with millions of triangles of relief.
  Time one bake of a product before budgeting several. Keep GLBs, textures, derivative scenes and
  `product_run.json` out of Git; commit contracts, manifests, validations and a few frames.

## Capability boundaries, as of the pinned revision

| Area | State |
|---|---|
| Specification, layout, build, check, render | working; six canonical products and three demonstrations build |
| Runtime GLB, contract, validation | working with the master's materials (run at the pinned commit) |
| Baked materials | run end to end through the one command on one product (KILN, `--runtime --optimize`) at the pinned commit: the tool's validation passes twelve rows of twelve, this skill's `glb_validate.py` passes, and the asset loads and reads as the product in the offline viewer. Other products were baked at earlier commits only. A part's wear lies elsewhere than in the master's renders; whether an aged coat's wear reaches the bake is not established |
| Baked export, known defects | corrected at the pinned commit: a baked glass lamp's bezel no longer gets a second material of the same name with a texture-coordinate index of -1 (an export from an earlier commit can still carry it; both validators now reject it). Open, cosmetic, seen close up on KILN: a knob's pointer is a jagged sliver at the default 8 texels a millimetre, and the reduced footswitch bushing's thread is visibly faceted |
| State graphics | `expected_contract.json` names state-graphic nodes from the pinned commit on; checked on a fresh SALTMARSH export (master materials), which both validators accept. A contract written by an earlier commit lacks them and makes this validator call them strays: export again |
| Baked relief | **experimental**: works on one product (1.66 million triangles to 0.24 million); **did not finish on a multi-region product of 3.3 million triangles**; a bake is not resumable: a failure after it loses it |
| Optimization | conservative: a control's moving parts are never reduced; a part hidden only by a moving control is kept; expect modest gains (KILN: 385,922 to 366,530 triangles, a 16.8 MB GLB with 12 textures) |
| Glass lamp | working on master materials and on the baked KILN: lit and unlit differ plainly in the viewer; the lit glow fills the lower half of the dome with a hard edge. Not accepted by eye by the owner |
| Baked print | **experimental**: soft below about 20 texels a millimetre; flat print is the default |
| 2D layers | **experimental**: one product, one view, preview quality. Not in any layer: a moved part's shadow and reflection (wrong for sliders, toggles and pressed switches), a lit lamp's spill, marks or lamps a state recolours, depth order between overlapping controls |
| Compression | none: no Draco, meshopt or KTX2 |
| Other gear | pedals only: amplifiers, cabinets and rack gear are modeled by hand with this skill's other references |
| Editors | exact compatibility with editors that expect other node structures is not provided beyond a one-to-one name map; a display an editor draws on has no runtime node |
| Acceptance | no asset from this workflow has been accepted by eye by its owner; the runtime pipeline's gates (full quality first, the owner's acceptance before optimization) still apply |

## Troubleshooting

| Symptom | Cause and remedy |
|---|---|
| Status 69, "a tool is unavailable" | Blender is not found: set `BLENDER` to its executable |
| Status 66, `asset_missing` on a font or artwork | the product's assets are not on the path: `--assets FOLDER`, or `PEDAL_ASSETS=FOLDER` |
| Status 66 on an output | the output no longer agrees with its manifest: build it again; do not edit a built output in place |
| Status 3 | the layout conflicts: read `problems`, open the SVG, change the specification, not the plan |
| Status 2, `stale_plan` | the plan was resolved against another catalog: resolve again |
| `storage: refuse` in a log | the storage budget is reached: clean what is classified disposable; never bypass the guard |
| A baked export runs for many minutes before any texture appears | stop it and report it: a step before the bake should take seconds |
| Status 64 with `exists` on a second run | the output or runtime folder is there already: pass `--replace` |
| An export fails after its bake | the bake is lost (no resume yet): rerun; keep `--replace` away from a folder whose bake you want to keep |
| `bc_product.py` refuses the revision | check out the pinned commit, or pass `--allow-other-revision` and treat this page as possibly out of date |

## The pin and merging

The pin (`739e958`) sits in a stack of draft pull requests in the private repository. `bc_product.py` accepts the
pinned commit or any descendant, so the pin stays valid only while the default branch keeps that commit:

1. Merge the stack there bottom-up **with merge commits** (each pull request into its base, the lowest into the
   default branch). A squash or rebase merge writes new commits and discards the pinned one.
2. Confirm it: `git -C "$BLENDER_COMPONENTS" merge-base --is-ancestor 739e958dd5538e51a095f949efffdf200a79f048 origin/main` ends with status 0.
3. Then merge the skills' side, or first repin it to the merged commit.

If a squash or rebase was used anyway, repin: put the new commit in both `blender_components_pin.json` files
(`guitar-gear-modeling/scripts`, `guitar-gear-materials/scripts`) and update the pin's `status` text, then run
`bc_product.py --doctor`, `authority_check.py --components "$BLENDER_COMPONENTS"` and one fast export before
relying on the page. Until then `bc_product.py` refuses the checkout, which is the intended signal.
