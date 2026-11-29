# Blender

Project files, external assets, simulations, recovery files, renders and exports. A fact carries its source ([B1] to [B12], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is not
this machine's setting. Creation and reuse: [lifecycle](lifecycle.md). Classes, approval and deletion: [policy](policy.md#6-deletion). **Nothing on this page authorizes a command,** and Blender is not started to find something out: opening a file
can run its scripts when that preference is on [B7].

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Previous versions of a file | Preference Save Versions [B7] | `.blend1`, `.blend2` beside it; the pages disagree on how many are kept [B2][B7] |
| Auto-saves, last session (`quit.blend`) | Preference Temporary Files [B6] | The **system's temporary directory** [B2][B6]; on Windows auto-saves go to a user folder [B12] |
| Textures, fonts, sounds | Paths in the file; `//` is the file's folder [B1][B6] | Outside the file unless packed [B3] |
| Linked data | Links to other `.blend` files [B4] | — |
| Point caches (cloth, particles and others) | Disk Cache, External path [B8] | **Inside the file when baked;** with Disk Cache, a folder `blendcache_NAME` beside it [B8] |
| Fluid cache | Cache Directory in each domain [B9] | Not read [U] |
| Geometry-nodes bakes | The bake's own settings [B10] | Not on disk until baked [B10]; where: [U] |
| Render output, render cache, `.tx` texture cache | Output panel; preferences Render Output, Render Cache, Texture Cache [B6][B11] | Animations are saved as they render; **stills are not** [B11] |
| Asset libraries | Preferences or project settings; local folders or online [B5] | Index and downloads of online ones in Blender's local cache [B5] |

- The inventory reads nothing of Blender's: every entry is unknown to it. The paths above are inside binary files and user preferences: ask, or read the project's documents.

## What it is

| Found | Usually, by evidence |
|---|---|
| `.blend` | **Authoritative work.** Also the libraries it links: their data is not in it [B4] |
| Textures, HDRIs, references, video | Inputs. Some, such as videos, **cannot be packed** [B3]; a packed copy does not show where it came from |
| `.blend1`, `.blend2`, auto-saves, `quit.blend` | **Recovery data** [B2]: nobody knows that the last save was good |
| `blendcache_*`, `.bphys`, fluid cache folders | A bake. It may be the only result the owner accepted: expensive at least, unique until a regeneration is shown. Blender advises baking so that the outcome **stays the same** [B8], which is not a promise that a new bake is equal |
| Geometry-nodes bakes | Reading them in another Blender version is **not guaranteed** [B10]: neither an archive nor an exchange format |
| Render cache | Intermediates of the compositor, loadable after a restart [B11] |
| Unsaved images and render results | **Lost** at the next render, load or exit unless saved [B7] |
| Renders, exported meshes, GLB, textures of a product | Release inputs when published, shipped or named by a manifest; intermediates only when nobody used them |
| Asset library folders | Reusable work, shared by projects |
| `config`, `scripts`, add-ons, extensions, presets [B12] | The owner's set-up, and code that projects may need |

## Reuse and isolation

- An asset is reused with its source, licence and version recorded (`research-provenance` where it is evidence). An online library is available only while its server is [B5].
- A cache belongs to one file, object and cache name. Unnamed caches of one object **collide and can be lost**; two caches need names [B8]. A renamed file or object looks for another name [B8].
- A linked object shares the disk cache only with Use Library Path; otherwise each file has its own [B8].
- A bake is compatible only for the same file, frame range, settings and Blender version. A cache step above one can differ from the original simulation [B8].
- Two sessions never write one cache directory.

## Who depends on it

- A `.blend` or texture: every file that links it [B4]. Whether anything lists who links **to** it: [U]; ask before moving it.
- A disk or fluid cache: every render of that file, and linked files with Use Library Path [B8].
- The temporary directory: recovery of **every** project, and running sessions.
- An export: builds and documents that name it by path or digest.

## Growth

- Caches grow per frame; resumable fluid bakes write more [B9]. Version files add one file per version kept [B7]. Auto-save runs every 2 minutes by default [B2].
- No automatic removal is documented, except that the system may clear the temporary directory at a reboot or by its own cleanup [B2].

## What removes it

| Command or action | Documented scope | Dry run | Also affects |
|---|---|---|---|
| Delete Bake | Marks the cache temporary; it goes **at the next change of the object and frame** [B8] | None documented | — |
| Delete All Bakes | Bakes of **all** physics systems in the scene [B8] | None documented | Every simulation of the file |
| Free All (fluid) | The domain's cache [B9] | None documented | Linked users |
| Emptying the temporary directory | — | — | Auto-saves and the last session of all projects |
| Unpack Resources with "overwrite" | **Overwrites** existing files with the packed ones [B3] | None documented | Other users of those files |

Bakes are proposed only with a demonstrated regeneration (same version and settings, compared), its duration, and the owner's word that the result need not be the same one. Recovery files only with the owner, after the current file was opened by a person.

## Pitfalls

| Mistake | Correction |
|---|---|
| "It is a cache, Blender can bake it again" | Hours, another version, another result |
| Cleaning the system's temporary directory | It holds recovery files [B2] |
| Keeping the `.blend` and dropping the textures | Broken work: check external data before any archive |
| Packing as a backup | Not everything packs [B3]; the source and licence are lost |
| Treating renders as reproducible | Version, device, add-ons and caches must be recorded |

## Sources

All read 2026-11-29 from the manual's upstream repository, [branch `main`](https://projects.blender.org/blender/blender-manual/raw/branch/main/manual), labelled **5.4**, so it may describe more than a release. The published site refused automated
reading and was not used. Pages, under that address:

| Key | Page |
|---|---|
| B1, B2, B3 | `files/blend/open_save.rst`, `troubleshooting/recover.rst`, `files/blend/packed_data.rst` |
| B4, B5 | `files/linked_libraries/link_append.rst`, `files/asset_libraries/introduction.rst` |
| B6, B7 | `editors/preferences/file_paths.rst`, `editors/preferences/save_load.rst` |
| B8, B9, B10 | `physics/baking.rst`, `physics/fluid/type/domain/cache.rst`, `modeling/geometry_nodes/baking.rst` |
| B11, B12 | `render/output/properties/output.rst`, `advanced/blender_directory_layout.rst` |

**Not verified, so no guidance:** the fluid cache's default place; where geometry-nodes bakes are written; external-data reports; overwriting of frames; add-ons' own caches; render farms.
