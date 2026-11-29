# Phase 4: workspace lifecycle (design and gap analysis)

| | |
|---|---|
| **Status** | **Proposal for independent review** (2026-11-29). Design only: no skill, script, format, configuration or global instruction changes with it |
| **Part of** | [RFC 0001](README.md), Phase 4 of the [roadmap](07-roadmap.md#phase-4-integration) |
| **Basis** | `main` at `5214b3e` plus the Phase 3a exit record. A read-only audit of this repository and of official documentation. No disk inventory, installation, build, cleanup, remote account or product repository was touched |

**The rule Phase 4 adds:** before installing, downloading, compiling or creating another environment, discover whether
compatible infrastructure already exists. **The rule it keeps:** unknown never implies disposable.

**Evidence labels for tool facts.** **[V]** the author read the cited text on the official page for this report. **[R]** a
delegated check reported it from an official page, and the author did not re-read it (REPORTED). **[U]** not found or
not checked. Commands appear here as facts to design around. None is prescribed, and every [R] or [U] fact must be re-read
at the moment a reference is written. Pages: [sources](#sources).

## Contents
1. [Existing capability inventory](#1-existing-capability-inventory)
2. [Proposed architecture](#2-proposed-architecture)
3. [Ecosystem coverage matrix](#3-ecosystem-coverage-matrix)
4. [Storage classification and lifecycle methodology](#4-storage-classification-and-lifecycle-methodology)
5. [Shared infrastructure and external storage](#5-shared-infrastructure-and-external-storage)
6. [Integration with earlier operational skills](#6-integration-with-earlier-operational-skills)
7. [Safety boundaries](#7-safety-boundaries)
8. [Implementation sequence](#8-implementation-sequence)
9. [Tests and mutation testing](#9-tests-and-mutation-testing)
10. [Platform qualification plan](#10-platform-qualification-plan)
11. [Acceptance criteria](#11-acceptance-criteria)
12. [Deferred features and unresolved decisions](#12-deferred-features-and-unresolved-decisions)
13. [Resource estimates](#13-resource-estimates)
- [Sources](#sources)

## 1. Existing capability inventory

### 1.1 What exists and stays

| Need | Exists | Where |
|---|---|---|
| Measure without overclaiming | Allocated and logical bytes, each inode once over all paths, unreadable is unknown | `artifact_ops.py measure` |
| Count, search, absence with controls | Entries, paths, objects and digests kept apart; "unreferenced" only over complete scopes | `artifact_ops.py count`, `references`, `unreferenced`, `absence` |
| Delete | **One** path: a run's own marked scratch, with the owner's words, after identity, dependency and in-use checks | `artifact_ops.py remove_scratch`, `budget.py run --remove-scratch`, `workspace cleanup` |
| Active use | Working directories and open files of every process; unknown blocks like in use | `path_in_use.py` |
| Project budget | Roots, workspaces (purpose, retention, dependencies, state), limits, reservations, live monitoring, headroom at every written path, suspension | `budget.py project`, `workspace`, `run` |
| Scratch | Marked, run-owned, own `TMPDIR`, "was it really used" | `budget.py run --scratch` |
| Research evidence | Sources, findings, run manifests, retention classes, `retire` (records, deletes nothing) | `provenance.py` |
| Release artifacts | Immutable manifests, exact digests, "keep every published candidate" | `release.py` |
| Concurrency | Claims by checkout, branch, path or resource; activity check | `coordination.py` |
| Authorization | Owner's current words per operation; R0 to R3; nothing standing is counted by these tools | operational core, `agent-handoff`, `instruction-governance` |
| Preservation and backup | Git bundles, Restic, whole-tree digest, restore verification | `workspace-housekeeping` |
| Audio and macOS specifics | Audition bundles, APFS clones, codesign facts, three build directories | `workspace-housekeeping` |

**Ecosystem guidance:** a whole-word, case-insensitive search of the skills' Markdown and Python at `5214b3e` (control in
the same search: "ninja", found in 2 files) finds no file with ccache, sccache, FetchContent, CPM, DerivedData, Conda, pnpm,
Wrangler, venv or Blender's cache folders. Cargo is in 3 files, `node_modules` in 2, Docker in 5 and virtual environments in 1; these were
read: they name tools or run a build, and none gives lifecycle guidance. The word "uv" was not usable (texture mapping uses it).

### 1.2 Gaps

| # | Gap | Evidence |
|---|---|---|
| G1 | **Every boundary is one checkout.** Claims, the project record and the release lock are per checkout; shared caches and toolchains are cross-checkout by definition. Nothing accounts for them, owns them or protects them from another project | `storage.md` ("one per primary checkout"), `protocol.md`, revision 13 |
| G2 | **No discovery before creation.** Nothing helps an agent find an existing environment, toolchain, store or build tree, or judge compatibility | Audit |
| G3 | **An absent volume reads as empty.** A registered path that is not there measures 0 bytes, and its free space is taken from the nearest existing parent. For an unmounted external path, that is the system volume. Shown on a synthetic path: 0 bytes, and free space of the mount directory | `artifact_ops.measure`, `existing`, `free_bytes` |
| G4 | **Reservations end at the checkout.** Inside one, every reservation is subtracted from the free space of every written path: conservative, also where volumes share a pool. Another checkout's reservations on the same disk are not seen at all: optimistic | `budget.py` (`have - held - new_bytes`) |
| G5 | **In use now is not needed later.** The in-use check sees processes. It cannot see that an idle store is what another project's environment links to | `path_in_use.py` |
| G6 | **Three kinds of data have no class:** persistent development state, shared dependency caches, and "unknown" at registration | [4.1](#41-classes) |
| G7 | **Discovery can write.** Querying a tool may install a toolchain (rustup installs the active toolchain by default [R]) or fetch a package manager | [4.3](#43-discovery-that-does-not-change-anything) |
| G8 | **Tools clean by themselves.** Cargo deletes unused cache files by age [V]; Playwright deletes browser versions no known client needs [V]; BuildKit runs garbage collection [R]; Vite empties an output directory inside the project root [R] | [3](#3-ecosystem-coverage-matrix) |
| G9 | `workspace-housekeeping` predates the family: no operational core copy, scenarios or triggers, and audio- and macOS-shaped wording | Definition of done |

### 1.3 Contradictions to resolve

| # | Contradiction | Proposed resolution |
|---|---|---|
| C1 | Four vocabularies: housekeeping classes (5), run output classes (3), retention classes (5), build classes (3). None covers G6 | One mapping ([4.1](#41-classes)); no value is renamed |
| C2 | Policy §4.2 ties classes to directory names (`runs/`, `cache/`) | Names become hints; evidence decides |
| C3 | "Demonstrably disposable" means reproducible from committed source (principle 2). Dependency caches are re-obtainable from a network that may no longer offer them | Separate **re-obtainable** from **reproducible** ([4.2](#42-reproducibility-is-established)) |
| C4 | "Never below 20 % free" (§5.4) beside the owner-declared `min_free_gib` | The declared limit governs; 20 % stays as advice for archives where none is declared |
| C5 | Principle 10 and the pitfalls: whole-disk free space is not evidence, measure the tree. §6.8: report measured recovery as free space before and after | Report both, named: the tree's change, and the volume's change with its concurrent writers |
| C6 | "At most three persistent build directories" has no meaning for `target/`, `.nuxt/`, `.output/`, `node_modules/` or virtual environments | Count **persistent build trees per toolchain and configuration**; environments are class 5 or 6, never counted as builds. The canonical instruction block changes only through `instruction-governance` |
| C7 | "Every deletion" needs a manifest (§6.1) versus D11's scope | Reword to D11, as already planned |
| C8 | "With the project's own tool where one exists": some tools remove more than the approved paths (`uv cache prune` also removes centralized project environments [V]; `docker system prune` [V]) | A tool may be used only when its documented scope is inside the approved entries |
| C9 | "A path that does not exist occupies nothing" versus "an unavailable measurement refuses" (G3) | Absent registered path: unknown, unless its volume is established to be present |
| C10 | Two tree-digest recipes in three places (housekeeping's procedure and `release.py` agree; `provenance.py` ignores modes and directories) | Documented, not merged: changing a recipe would break recorded digests. New records name the recipe |

## 2. Proposed architecture

### 2.1 One skill

`workspace-housekeeping` stays the one skill for this area. No skill per ecosystem, no new governance subsystem, no
service, no scheduler, no cache server, no deduplicating store of our own.

| Part | Content | Size target |
|---|---|---|
| `SKILL.md` | Domain-independent core: discover before creating; classify by evidence; account; protect; propose; execute only what is authorized; report. Triggers include "before creating an environment, installing a toolchain or dependency, or cleaning a cache" | about 150 lines |
| `references/policy.md` | Today's policy, generalized; D11 scope; global rules no longer restated | as today |
| `references/procedures.md` | Backups, restore verification, whole-tree digest, worktree removal, pre-deletion revalidation | as today, less the specifics |
| `references/lifecycle.md` (new) | Classes, reproducibility, discovery, accounting, proposals, recovery | about 200 lines |
| `references/shared-and-external.md` (new) | Shared infrastructure, dependants, locations, volumes | about 150 lines |
| `references/macos-audio.md` (moved text) | APFS clones, audition bundles, codesign, Restic on the owner's disk | existing text |
| `references/eco-*.md` (new, eight) | `rust`, `python`, `node` (with Nuxt, Vite, Nitro), `cloudflare`, `native` (C++, CMake, JUCE, Apple), `docker`, `blender`, `research-ai` | about 80 lines each |
| `references/operational-core.md` | Generated copy (adoption is an existing Phase 4 question) | 8.7 KB |

Every ecosystem reference has the same headings: **Discover** (read-only), **What it is** (class by evidence), **Reuse and
isolation**, **Who depends on it**, **Growth**, **What removes it** (scope, dry run, who decides), **Pitfalls**, **Sources**
(page, version, date read). A statement without a source and date does not go in.

### 2.2 Core, reference, script or owner

| Guidance or mechanism | Place |
|---|---|
| "Discover first", classes, unknown never disposable, proposals | Core instructions |
| Where a tool keeps things, what links to what, what its cleanup command really covers | Ecosystem reference |
| Read-only discovery of configured paths | New script, justified below |
| Absent volumes, shared accounting | Additive changes to `artifact_ops.py` and `budget.py` |
| Deleting anything but a run's own scratch | Owner, per approved entry; no new code |
| Changing cache sizes, locations, tool configuration, environment variables, Docker settings, toolchain defaults | Owner |
| Relocating anything, creating symlinks, migrating package managers | Owner, outside Phase 4 |

### 2.3 New mechanisms: justified, optional and refused

| # | Mechanism | Verdict |
|---|---|---|
| N1 | `inventory` (read-only): for explicit project folders, report configured cache, environment, toolchain and build locations, how each was established, whether it exists, its volume, a class **proposal** with its evidence, and known dependants | **Justified:** paths depend on environment, configuration and defaults; guessing from directory names is the failure this phase exists to prevent |
| N2 | An absent volume is unknown; volume identity of registered external locations | **Justified** (G3 is a false statement about storage), **if the owner allows the change** to accepted Phase 2 code (U12) |
| N3 | Shared entries in the project record (`accounting`), charged by observed growth | **Justified** (G1), additive ([5.2](#52-accounting)), **if the owner allows the change** to accepted Phase 2 code and merged formats (U12) |
| N4 | A machine-level record for shared infrastructure | **Owner's decision** ([5.1](#51-the-boundary-problem)) |
| N5 | A cleanup-proposal record and a re-validation command that deletes nothing | **Optional:** today's written manifest and `artifact_ops` checks suffice if proposals stay rare |
| N6 | Automatic cleanup, garbage collection schedules, deduplication, cache relocation, a compatibility solver | **Refused** |

N1 writes nothing and deletes nothing. It is not given the record checker: a new record kind checked inside
`workspace-housekeeping` would bring 216 KB of generated copies (checker, formats and its fixture). Its JSON output is
for reading; anything that must persist is registered in the existing project record.

## 3. Ecosystem coverage matrix

The class column is a **default proposal** ([4.1](#41-classes)): evidence decides, and anything cited, registered or
committed moves up.

### 3.1 Rust and Cargo

| Item | Default class | Facts to design around |
|---|---|---|
| `target/` (debug, release, incremental, cross-compiled) | 5 | `target-dir` holds final artifacts; `build-dir` (reported as stable since 1.91) holds intermediates, its layout internal to Cargo [R]. `cargo clean` without options deletes the whole target directory, has `--dry-run`, and can be limited by profile or target [R]. Benchmark baselines and cited binaries inside it are not class 5 |
| Registry and git caches | 6 | Any part can be removed and Cargo will try to restore it [R]. **Cargo deletes by itself:** downloaded files unused for 3 months, regenerable ones after 1 month, not when offline [V]; the frequency is configurable [V] |
| Sharing one target directory between projects | — | Nothing found on locking, rebuilds or name collisions [U]: **not proposed**. Isolation per project stays; sharing happens in the compiler cache |
| `sccache` | 6 | Local disk cache, default 10 GB [R]; bin, dylib, cdylib and proc-macro crates and incrementally compiled crates are not cached; absolute paths must match unless base directories are set, which can bake another checkout's path into an output [R] |
| Toolchains | 6 | rustup installs the active toolchain when absent, by default [R]: discovery must not trigger it. A toolchain file walks up directories [R] |
| Rust to WASM | 5 | `worker-build` writes `./build/`; some options install toolchains by themselves [R] |

### 3.2 Python

| Item | Default class | Facts |
|---|---|---|
| Interpreters, managed Pythons | 6 | An environment variable sets uv's install location [R]. A virtual environment depends on its interpreter |
| Virtual environments | 5 (6 if centralized) | Not movable or copyable: recreate them [R]. An environment with undocumented manual changes is **unknown** |
| uv cache | 6 | `clean` removes all entries; `prune` removes unused entries **and all centralized project environments**, and is described as safe to run periodically [V]. Cache-modifying commands wait for other uv commands unless forced [V]. The cache should be on the environment's filesystem, or uv copies [V]. Links: clone by default on macOS and Linux; **symlink mode: cleaning the cache breaks every installed package** [R]. No dry run found [U] |
| pip cache | 6 | HTTP responses and locally built wheels; `purge` clears both [R]. Locally built wheels may be expensive |
| Conda | 6 | Hard links within one mount, else copies; soft links possible. `clean` has a dry run; cleaning packages does not check environments it does not list, and can break symlinked ones [R] |
| Scientific and ML dependencies, wheel builds | 6 | Large and duplicated across environments; count once only where links are established. A wheel compiled locally may take hours: cost is part of the proposal |

**uv for new projects:** a reasonable default where it fits: one lock file, a shared cache with documented locking and
copy-on-write links, and a pip-compatible interface that does not require migration [R]. Its differences from pip
(configuration it ignores, stricter resolution [R]) and what is [U] for Poetry and Conda projects mean existing projects
are **not** migrated by this skill.

### 3.3 Node.js

| Item | Default class | Facts |
|---|---|---|
| `node_modules/` | 5 | `npm ci` deletes and recreates it from the lock file [R]. Local patches, linked packages and caches inside it (Vite, Nitro, Nuxt) make it more than a copy |
| npm cache | 6 | Content-addressed, not a persistent store, never pruned by npm [R] |
| pnpm store | 6 | One store per disk; across disks packages are copied; without any place for hard links it lands inside `node_modules` [V]. `prune` removes packages no project uses; with the global virtual store it also sweeps its links by walking **registered projects** [V]. With that store (off by default [R]), `node_modules` holds only symlinks: the store is then a dependency, not a cache. No dry run found [U] |
| Yarn cache | 6, or **1** when committed | A per-project cache may be committed (zero-install) [R]: then it is source |
| Playwright browsers | 6 | Shared between projects of different versions; a version is deleted when no known client needs it, unless opted out; `uninstall --all` removes other installations' browsers [V] |
| Build scripts, native modules | 5 | pnpm blocks unapproved dependency build scripts [R]; header caches in an OS cache folder [R] |
| Node.js installations and version managers | 6 | Where they are and what switches them depends on the manager [U]; several projects may depend on one version |
| Corepack and package manager pins | — | `packageManager` pins; Corepack is no longer bundled from Node 25 [R]; a shim may download: discovery must not trigger it |
| Turborepo, Nx, test and development caches | 5 or 6 | `.turbo/cache`; Nx now keeps its cache outside the workspace, shared by its checkouts [R]; test runners' caches [U] |

**pnpm for new projects:** reasonable where many projects share dependencies on one disk. No migration is proposed; the
global virtual store stays off unless the owner wants projects to depend on the store.

### 3.4 Nuxt, Vite and Nitro

| Item | Default class | Facts |
|---|---|---|
| `.nuxt/`, `node_modules/.vite`, Nitro's build directory | 5 | Generated; recreated [R]. `nuxt cleanup` also removes `.output` and `dist` [R] |
| `.output/`, `dist/` | 5, or **3** when released or cited | Vite empties an output directory inside the root by default [R]. A release-qualified output is copied out and recorded first |
| `.data/` (Nitro development storage and SQLite) | **4** | Persistent local data; names differ between Nitro majors [R] |

### 3.5 Cloudflare

| Item | Default class | Facts |
|---|---|---|
| `.wrangler/state` | **4** | Holds local KV, R2, D1 and Durable Object data, shared by Wrangler and the Vite plugin; the documentation says it may be deleted to reset [V]. "May" is a vendor statement about the tool, not about the owner's data |
| A custom persistence folder | **4** | Must be given on every run and to other commands [V]: discovery has to look for it in scripts |
| Other `.wrangler` content | 8 | Temporary and redirect files not documented [U]: unknown, not disposable |
| `.dev.vars`, `.env`, global login files | **1** (secrets) | Local secrets and tokens [R]: never read into context, listed only by existence, never in a proposal |
| Rust and WASM output | 5 | As 3.1 |
| Workers and Pages build artifacts, bundled output | 5, or **3** when deployed or cited | Where bundles are written, beyond the Vite and Rust outputs, was not checked [U] |
| Remote builds and deployments | — | Minutes, concurrency and cache retention have limits and prices [R]: `resource-budgeting`; nothing is accessed here |

**Never** is the whole `.wrangler` folder one entry: each subfolder is classified.

### 3.6 C++, CMake, JUCE and Apple tooling

| Item | Default class | Facts |
|---|---|---|
| CMake build trees | 5, or 2 and 3 when cited, protected or preserved | Dependency downloads default to `_deps` inside the build tree [R]; whether sharing that folder or moving a build tree is supported: [U] |
| CPM source cache | 6 | Keyed by package arguments; locking not documented [U] |
| ccache | 6 | Default 5 GiB, approximate LRU; a base directory and namespaces allow sharing; **hard-link mode can corrupt cache entries when an output is modified** [R] |
| DerivedData | 5 | Default location and setting documented [R] |
| Archives (`.xcarchive`) and dSYMs | **3** | Hold the binaries and debug symbols of released builds [R]: never with DerivedData |
| Simulators | **4** (precaution) | Whether devices hold application data, and what the cleanup commands remove: no official page found [U] |
| Cross-platform build trees and containers | 5 | One per target; compatible only with the same toolchain and target |
| Installed plugins | 5, or 3 | A build step may install plug-ins outside the build tree [R]: removing the tree does not remove them, and removing them is not a build cleanup |

### 3.7 Docker

| Item | Default class | Facts |
|---|---|---|
| Images and layers | 5 or 6 | An image nobody can rebuild or pull again is class 2 or 3 |
| Containers | **4** until shown otherwise | A stopped container's writable layer may hold data; `system prune` removes all stopped containers [V] |
| Named volumes | **4** | Not removed by `system prune` by default; `--volumes` removes anonymous ones [V]; `volume prune --all` removes named ones too [V] |
| Anonymous volumes | 8 | May hold a database nobody named |
| BuildKit cache | 6 | Always eligible for `system prune`, cache mounts included [V]; garbage collection runs by itself with size and age limits [R] |
| Shared development services, local Linux builders | **4** (data), 6 (images) | A service several projects use is another project's infrastructure: never stopped or removed for one of them |
| Desktop disk image | — | Location, growth and reclaim on macOS: [U] |

### 3.8 Blender

| Item | Default class | Facts |
|---|---|---|
| Source `.blend` files, linked libraries, textures | **1** | Missing and relative external paths are reported by File menu tools [R] |
| Point-cache folders, fluid cache folders | **2 or 5** | Disk caches live in a folder next to the file, named after it; baked caches are inside the file unless disk cache is on [R]. A long bake is evidence of cost, not disposable. Geometry-nodes bakes: [U] |
| Render cache, temporary folder | 5, auto-saves **4** | The temporary folder holds auto-saves, one per project, and crash logs [R]: emptying it ends recovery |
| Renders | 5, or 3 when published | Final marketing renders and exported plugin assets with a manifest are release inputs |
| Generated plugin UI assets | 5 with recorded source and settings, else **8** | Content-addressed storage for anything a build cites (policy §3.4) |

### 3.9 AI and scientific research

| Item | Default class | Facts |
|---|---|---|
| Downloaded models and datasets | 6 | Hugging Face: blobs with symlinked snapshots; files duplicated where symlinks are unsupported; commands to list, verify and remove, with dry run [R]. Gated, deleted or revised models are **not** re-obtainable |
| Locally trained or converted models, embeddings | **2** | Unique until a demonstrated regeneration says otherwise |
| Simulation outputs, traces | by `research-provenance` retention | Unchanged |
| Regression evidence, reference outputs a test compares with | **2** | A baseline is evidence even when a tool could rewrite it: rewriting it changes a criterion |
| Intermediate research caches | 5, or **8** without a manifest | Class by the run that wrote them; no manifest, no class |
| Datasets library and torch hub caches | 6 | Locations set by environment variables [R] |
| Inference temporary files | 7 when registered scratch, else 8 | |

## 4. Storage classification and lifecycle methodology

### 4.1 Classes

| # | Class | Housekeeping today | Retention today | Output / build class | Removal |
|---|---|---|---|---|---|
| 1 | Authoritative source and user data | essential evidence | `original` | — | Never here. Owner |
| 2 | Unique research and qualification evidence | essential evidence | `original`, `qualification` | `evidence` | `research-provenance` retirement, verified backup, owner |
| 3 | Qualified release artifacts | preserved binaries | `qualification` | candidate, released | Never while published or a rollback target. `release-governance`, owner |
| 4 | **Persistent development state** | no home | no home | no home | Owner; export or backup first; never by class |
| 5 | Reproducible build intermediates | expensive reproducible, disposable cache | `reference`, `diagnostic`, `disposable` | `expensive-reproducible`, `disposable-cache` | Approved proposal, reproducibility established, idle, no dependants |
| 6 | **Shared dependency caches** | "disposable cache" (wrongly, C3) | no home | no home | Owner; dependants known; documented scope inside the approval |
| 7 | Registered temporary scratch | run-owned scratch | `disposable`, run-owned | — | The existing path, with the owner's words |
| 8 | **Unknown or unclassified** | unknown | no home at registration | — | Nobody. Classify first |

The class is a **separate field**, not new values of the retention enum: values of merged formats do not change. Whether
`workspace add` records it (an optional field, about 0.5 KB in five places) is decision [U3](#122-unresolved-decisions).
"Redundant" stays a relation (an identical preserved twin), not a class.

**Moving up is free, moving down needs evidence.** Any of these moves an entry up at once: it is committed; a document,
manifest, register, release record or handoff names it; it holds data not derivable from committed inputs; it is older
than its inputs' availability; nobody can say what wrote it.

### 4.2 Reproducibility is established

| Level | Means | Enough for |
|---|---|---|
| Unknown | Nothing shown. The default, whatever the folder is called | Nothing |
| Documented | Someone wrote how | Planning |
| Inputs present | Source committed, lock file present, toolchain installed or named, network inputs listed | Proposing class 5 for a project-local intermediate |
| **Re-obtainable** | Comes from a network: offered **today**, at a stated size and cost. Yanked, gated, deleted and private inputs are not | Proposing a class 6 removal; not evidence |
| Demonstrated | Regenerated once, and compared by content or by the project's own checks | Classes 2 and 3 equivalents; expensive intermediates |

### 4.3 Discovery that does not change anything

1. **Read first:** environment variables, configuration files, lock files, the project record, provenance registers,
   release records, `.gitignore`, handoffs.
2. **Then documented defaults**, labelled as defaults and not as facts about this machine.
3. **Then a tool's own answer, only from an allowlist**, each entry verified against its documentation to be read-only and
   run with network use and automatic installation disabled. A tool whose query cannot be made safe is **not run**: the
   result is "unknown, would need running X".
4. **Scope:** named project folders and the locations they resolve to. No home or disk scan. Sizes only when asked, through
   `artifact_ops.measure`, with an entry and time limit; past it, the size is unknown.
5. **Never read:** secrets, credential files, browser or account data. Existence only.

### 4.4 Reuse compatibility

Reuse only when every row that applies is **known** equal. Unknown means isolate, and say so.

| Infrastructure | Compatible when |
|---|---|
| Toolchain, interpreter | Same version and target; same implementation; not marked for another project's use only |
| Virtual environment | Same project, interpreter and lock digest. Across projects: never; share the cache, not the environment |
| `node_modules` | Same checkout, lock file and package manager version. Across projects: the store, not the folder |
| Build tree | Same source folder, generator, compiler, configuration, target, dependency revisions (the tool's own configuration file says so) |
| Compiler cache | Same cache tool; path mapping understood; not a hard-link mode |
| Dependency source cache | Keyed by exact revision or digest |
| Browsers, SDKs | The exact version the project pins |
| Docker base image | Same digest, not the same tag |
| Model, dataset | Same repository revision and file digests |

A duplicate is created only with a reason recorded with the workspace: incompatible, isolation required, or unknown.

### 4.5 Accounting

- **Logical** size, **allocated** size (each inode once, an upper bound because copy-on-write clones share blocks and
  snapshots keep them), **observed growth** during operations, and **measured recovery** are four numbers with four names.
- Hard links count once over a union of paths, and twice in two separate measurements: say which was done.
- Sparse files: allocated. Cloned files: never subtracted without a clone check.
- Free-space headroom on **every** affected volume. Today's rule (every reservation counts against every volume) stays: it is
  right for volumes that share free space, and only ever too strict ([5.4](#54-external-storage)).

### 4.6 From finding to recovery

1. **Inventory** (read-only), with every unknown listed.
2. **Classify** by evidence; record the owner (project or machine) and the known dependants.
3. **Propose:** per entry the path, identity (device, inode, volume), class and evidence, reproducibility level and cost,
   dependants, in-use result, allocated size, exact operation and its documented scope, what cannot be undone. Nothing
   unknown, of classes 1 to 4, published, cited, or another project's is in a proposal.
4. **Approve:** the owner, per entry. A storage limit, an age or a suspension approves nothing.
5. **Revalidate and execute** by today's procedure: set unchanged, identity equal, in-use CLEAR, dependants unchanged,
   backups verified; literal paths only; stop at the first failure.
6. **Verify and record:** the tree's change, the volume's change with its other writers, one rebuild or re-obtaining check
   where the proposal claimed it, and what remains.
7. **Recovery:** what to do if the claim was wrong (backup, regeneration command, the owner's loss).

## 5. Shared infrastructure and external storage

### 5.1 The boundary problem

Claims, project records and release locks end at a checkout. A shared cache does not. Three options:

| Option | What | Closes | Costs |
|---|---|---|---|
| **A. Attribute growth, no new record** | A project record may list a shared location with `accounting: shared`. Its physical size is **shown, not charged**. What the project's own operations make it grow by is charged to that project, cumulatively, under the existing limits. Headroom stops as today | The loophole inside one project: every observed byte is charged to the operation that caused it. No physical size is charged twice | No ceiling over all projects; growth outside the tool is seen only as falling free space; overlapping operations of two projects are both charged |
| **B. One machine record** | A, plus one ledger for shared infrastructure at an owner-chosen private location outside checkouts, with its own limits, reservations, users and lock | The ceiling, and a place where projects declare that they depend on a store | State outside checkouts; sandboxed sessions may not reach it; another file an agent could corrupt; one machine only |
| **C. The tools' own limits** | The owner sets documented limits (ccache, sccache, BuildKit, Cargo's age rule) | Enforced by the tool, whoever runs it | Not every tool has one (none found for npm, uv, pip or the Hugging Face cache [U]); configuration is the owner's |

**Recommendation:** A in Phase 4, C as owner-applied settings the references describe, **B only if adoption shows a need**.
A is additive to the existing record and reversible. B is the only new global mechanism in this design, and is not
needed to stop a job that fills a disk.

### 5.2 Accounting

- **Physical size** of a shared location is measured once and reported once, with its basis ("shared by at least 3 known
  projects; allocated, upper bound"). It is never added to each project's total.
- **Attributed growth** is the sum of increases the project's operations observed there. It is a lower bound (what came
  and went between looks) and an upper bound under overlap (both projects are charged). Both are stated.
- **Not a loophole:** an operation that may grow a shared location declares it as written, so its growth, its
  reservation and the headroom minimum apply. Undeclared growth stays a documented limitation.
- **A smaller cache does not refund** attributed growth by itself: re-basing needs the owner, like every relaxation.
- Existing content before adoption is nobody's growth: reported as "before adoption".

### 5.3 Ownership, active use and protection

| Question | Answer |
|---|---|
| Who owns it | The machine's owner, unless a project registered it as its own |
| Who depends on it | **Copied, cloned, hard-linked:** dependants survive its removal. **Symlinked or referenced** (pnpm global virtual store, uv symlink mode, conda soft links, model snapshots, an environment's interpreter): dependants break. **Index only** (compiler caches): slower. **State:** data is lost |
| Who uses it now | `path_in_use.py`, plus a claim `resource=<name>@<location>` for maintenance. Unknown visibility blocks |
| Who may need it later | Known dependants from project records (A) or the machine record (B), tool registries (pnpm's registered projects, Playwright's clients) and the statement "others unknown", which is always there |
| Another agent's cleanup | Prevented only by not doing it: no tool here cleans a shared location. Tools' own garbage collection (G8) is disclosed in each reference, with its opt-out as an owner setting |
| Isolation | Required for anything that changes build outputs or is mutated in place (environments, `node_modules`, build trees, emulator state) |

### 5.4 External storage

Roles (workspaces, build intermediates, dependency caches, scratch, retained research, models and datasets) map to
locations that the **owner** chooses. Public skills contain role names only. Proposed: a private location list per machine
or project (never committed), read by N1 and by registration; a role without a location uses the tool's own default, which
is reported as a default.

| Risk | Design |
|---|---|
| The volume is not mounted: the path is missing, or is an ordinary folder on the system disk that fills silently | A registered external location carries a volume identity (an identifier from the system, or a marker file the owner lets the tool write). Absent or different: **unknown**, operations refuse, nothing falls back (fixes G3) |
| Links do not cross filesystems: hard links and reflinks fail between mounts [R] | Estimates assume copies. uv and pnpm copy instead of linking [V]; a "shared" cache may double storage |
| exFAT has no hard links, symbolic links or permissions [R] | Refused for environments, stores, Conda, model caches with snapshots, checkouts and build trees. Capabilities are declared or probed in registered scratch, never assumed |
| Volumes of one APFS container share free space [R] | Nothing new: reservations are not attributed to a volume, so a shared pool is never counted twice. Attributing them per volume would need to know the pools, and is not proposed |
| Virtual environments do not move [R]; build trees may not (U) | Relocation means recreating and verifying, never `mv`. A cross-volume move is a copy and a delete, and is not atomic |
| Permissions and ownership options of removable volumes | Recorded; a volume that ignores ownership is refused for anything with executables or secrets |
| Unplugged or asleep during work | Lost monitoring stops the operation (today's rule); no sole copy of classes 1 to 3 on one external disk |
| Case sensitivity, path length, file size | Declared capabilities; a mismatch is a refusal for checkouts and environments |

Phase 4 performs no migration, symlink creation, environment change or relocation.

## 6. Integration with earlier operational skills

### 6.1 Who owns what

| Skill | Keeps | Phase 4 adds |
|---|---|---|
| `resource-budgeting` | Budgets, reservations, monitoring, scratch, suspension | Shared accounting and volume identity (N2, N3). Remote build minutes stay its subject |
| `research-provenance` | Retention, retirement, registers | The mapping of classes 2, 5 and 7; nothing is renamed |
| `release-governance` | Candidates, published bytes, rollback targets | Housekeeping treats every recorded candidate as class 3 |
| `development-coordination` | Claims, activity | Resource claims for shared locations (already possible); the proposal about an agent's own changes stays **unapproved** and is not used |
| `agent-handoff` | Records, `verify-auth` | Handoffs list registered shared locations and unknowns |
| `instruction-governance` | Canonical instructions | Any change to the global housekeeping block (C6) goes through it, separately |
| Domain skills | Their build procedures | Ecosystem references link by name; no domain procedure is copied |

### 6.2 Dispositions of what was already planned for Phase 4

| Planned item | Disposition |
|---|---|
| Overlap: worktrees and clones; in-use check; forced removal | Unchanged (already resolved) |
| Overlap: switching branches | 4a: housekeeping points to coordination |
| Overlap: manifest scope (D11) | 4a: §6.1 reworded |
| Overlap: committed source before qualification; frozen evidence amendments | 4a: pointers to `research-provenance`; "unknown provenance stays unknown" stays |
| Overlap: failed experiments are evidence | Unchanged |
| Overlap: preserved-binary entry | 4a: §3.2 accepts an `artifact-manifest` |
| Overlap: restated global rules | 4a: removed; `instruction-governance` owns them |
| Overlap: audio and macOS wording | 4a: moved to `macos-audio.md` |
| Generalizing the skill | This design |
| Adopting the operational core | 4a, proposed (U6) |
| README section for the family | 4f |
| Aligning domain vocabularies | Deferred: no need demonstrated |
| Tier 2 run across the skills | Owner's decision (cost), after 4f (U8) |

### 6.3 Adoption feedback

Adoption (one product project, incremental, after the owner's explicit approval) and the formal end-to-end pilot
([RFC 0002](../0002-composable-workflows/02-pilot.md)) are different purposes with different evidence. The pilot's three kinds are
refined, not replaced:

| Finding | Pilot kind | Goes to |
|---|---|---|
| **Skill deficiency:** a missing or wrong rule, a tool defect in this repository | Reusable skill deficiency | A versioned change here, with a reproduction and a test |
| **Workflow deficiency:** skills composed in the wrong order, a lost handoff | Orchestration problem | RFC 0002 |
| **Tool limitation:** an external tool or platform cannot do it | Orchestration problem, or a documented limitation | A reference, with its source |
| **Agent noncompliance:** the rule existed, was consulted or should have been, and was not followed | (new) | Instruction or trigger review first; a rule change only if the rule was unusable |
| **Product-specific problem** | Project-specific defect | The product's own repository |
| **Operational friction:** it worked and cost more than it protected | (new) | Measured (minutes, refusals, false alarms), then simplification |

Each finding records the date, the skill revision in use, what was expected and observed, evidence, the kind, who classified
it, and a proposed action. It stays in that project's private records; only a sanitized, general improvement becomes a public
change. Improvements are **versioned** (a commit and tree digest), **independently reviewed** and **explicitly adopted** per project: no
project follows `main`. Near a deadline, only a safety defect changes an adopted revision, and the fallback is to stop using the
skill, not to patch it in place. Noncompliance is never reclassified as a skill deficiency to excuse it, nor the reverse.

## 7. Safety boundaries

| Operation | Who | How |
|---|---|---|
| A. Read-only discovery and measurement | Any agent | Allowlisted, bounded, no network, no installation (4.3) |
| B. Removing a run's own registered scratch | The existing path only | Owner's words for that removal, all existing checks |
| C. A project's own class 5 intermediates | Owner, per approved entry | Reproducibility established, idle, documented scope |
| D. Shared caches, toolchains, images | Owner, by hand or per approved entry | Dependants and scope stated; never as a side effect of a project task |
| E. Persistent state, simulators, volumes, containers | Owner | Export or backup first |
| F. Evidence, releases, source, secrets | Never through housekeeping | Their own skills, backups and the owner |
| G. Configuration, locations, limits, migrations | Owner | Described, never applied |

**Refused whatever the pressure:** blanket `cargo clean`; blanket pip or uv purge; deleting `node_modules` across
projects; removing a `.wrangler` folder as a whole; broad Docker prunes; anything published; unique evidence; another project's active
infrastructure; anything unknown; `--force` or lock-ignoring variants; emptying a temporary folder that tools use for recovery. Low space,
a limit, an age, a suspension or a vendor's "safe to run" sentence changes none of this. No scheduled or automatic maintenance is introduced, and no
earlier safeguard is relaxed.

**Routine versus evidence-sensitive:** routine is only class 7 with a live marker and the run's own declaration. Everything else is
deliberate cleanup (D11), with a proposal and the owner.

## 8. Implementation sequence

Stacked draft PRs, each independently reviewed, each useful alone. Nothing starts before this design is accepted.

| PR | Content | Depends on |
|---|---|---|
| **4a** Core integration | C2 to C9 wording, D11, pointers, `macos-audio.md`, generalized description, operational core, scenarios and triggers for the existing skill. No behaviour change | Design accepted; U6 |
| **4b** Absent volumes (N2) | `artifact_ops` and `budget.py`: absent is unknown, volume identity | 4a; U4, U12 |
| **4c** Lifecycle and inventory (N1) | `lifecycle.md`, the inventory script with a small allowlist, "before creating" in the core | 4a; U2 |
| **4d** Ecosystem references | Two PRs: Rust, Python, Node and web, Cloudflare; then native, Docker, Blender, research and AI. Every fact re-read and dated | 4c |
| **4e** Shared accounting (N3, option A) | `accounting` in the project record, attributed growth, `shared-and-external.md` | 4b, 4c; U1, U12 |
| **4f** Family README section, scenarios across skills | | all |

N4 and N5 are not scheduled.

## 9. Tests and mutation testing

- **Deterministic, offline, synthetic:** temporary homes and projects; fake tools on a private `PATH` that print paths, or record
  that they were called. No real cache, container, simulator or account is touched by a test.
- **Required cases:** unknown never becomes disposable; a folder called `cache`, `build` or `target` that is cited, committed or
  registered is not class 5; `.wrangler/state`, `.data`, a named volume and an archive are never in a proposal; discovery makes no
  network call and triggers no installation (a fake tool that would install fails the test); secrets are listed by existence only; a
  missing volume is unknown and refuses; an ordinary folder at an unmounted path refuses; reservations still count against every written volume;
  hard links count once, symlinks are not followed; a shared location is shown once and charged by growth only; overlapping
  growth is charged to both and said so; a cleanup tool whose scope exceeds the approval is refused; a dependant found between approval and
  execution drops the entry; interruption leaves a truthful record.
- **Passing twins** for every refusal, differing in one thing, asserting the reason.
- **Portability:** the same tests on macOS and Linux CI; anything platform-specific is skipped with a named reason, not silently.
- **Mutation:** targeted, on changed code only, estimated 60 to 90 mutants over 4b, 4c and 4e. The harness reports detections **by kind
  from the start**: assertion, exception, timeout. Acceptance counts assertions; the others are listed for review. Earlier campaigns are not rerun.
- **Scenarios:** at least 8 positive and 4 negative for the skill; triggers about 25. Tier 2 remains the owner's cost decision.

## 10. Platform qualification plan

Two separate qualifications; success in one says nothing about the other.

**A. Operational tooling**

| Platform | Today | Phase 4 target |
|---|---|---|
| macOS | Tested locally | Every script's self-test, normally and under `-O` |
| Linux | Tested in CI, on a hosted runner where process inspection is incomplete (removal answers unknown) | The same self-tests; one documented run on a Linux machine with complete visibility before removal is called supported there |
| Windows | Untested: no file lock, no allocated size, no in-use check | Declared unsupported in each script's output; references may describe Windows paths as [R] facts only |

**B. Products** (requirement 10 of [RFC 0002](../0002-composable-workflows/README.md): macOS AU and VST3, Windows VST3, Linux VST3)

Compilation is not support. For each product and each format and system, a release gate (`release-governance`) with evidence bound to the
shipped bytes, at least:

| Check | Why |
|---|---|
| Scan, load, unload and reload in named hosts, on named system versions | A build that loads nowhere compiles too |
| Editor opening, scaling, focus and closing, per windowing system (on Linux, X11 and Wayland sessions are separate) | The most platform-dependent part |
| State save and recall, across formats and systems; automation; preset compatibility | Customers move sessions |
| Audio at several rates and buffers, offline render, denormals, real-time safety | Behaviour, not compilation |
| Installer, uninstall, paths, permissions, signing as the platform defines it | Linux has no single equivalent of notarization: the package format and its trust are a product decision |
| Licensing: activation, offline, refund, per system | Already a gate kind |
| Clean machine or container without development tools | Hidden dependencies |

Not decided here: hosts and versions, Linux distributions and package formats, architectures, and what CI can cover. CLAP is a later
investigation. Nothing in this section says that an existing product supports a platform.

## 11. Acceptance criteria

1. One skill; no ecosystem skill; no new service, scheduler or deletion path.
2. Every deletion-related safeguard of Phases 1 to 3a is unchanged or stricter, shown by their existing tests, unmodified except for additions.
3. An absent or different volume is unknown everywhere, and refuses.
4. No class is derived from a directory name alone; unknown is never proposable; classes 1 to 4 never appear in a proposal (tests).
5. Discovery performs no write, network use or installation (tests with fakes), and lists what it could not establish.
6. A shared location's physical size is never charged to more than one total; attributed growth states its basis and bounds; a project cannot
   grow a declared shared location without its limits and headroom applying.
7. Every ecosystem statement has an official page and the date it was read; no [R] or [U] fact is prescribed.
8. No personal path, product name or account identifier in public files; locations are configurable.
9. Existing audio, macOS and evidence guidance is preserved: each moved rule is traceable.
10. macOS and Linux self-tests, normally and under `-O`; Windows declared; mutation results reported by kind.
11. `SKILL.md` about 150 lines, references one level deep, generated copies in sync, growth estimated with copies.
12. Nothing is installed, configured, migrated or adopted.

## 12. Deferred features and unresolved decisions

### 12.1 Deferred

Automatic or scheduled maintenance; garbage collection; a machine record (N4); a cleanup-proposal record (N5); deduplication; relocation
and migration tools; symlink farms; remote cache services; Windows support; scanning homes or disks; CI cache management; a build
compatibility solver; changing the retention enum; merging digest recipes; adopting the coordination proposal; Tier 2.

### 12.2 Unresolved decisions

| # | Decision for the owner | Recommendation |
|---|---|---|
| U1 | Shared infrastructure: A, B or C | A now, C described, B only on need |
| U2 | May discovery run any tool at all, or only read files and environment? | Read-only first; a small allowlist later, per tool |
| U3 | Record the storage class in the project record (optional field, five generated places)? | Yes, with 4e, if the inventory proves useful |
| U4 | Volume identity: from the system (needs platform commands) or a marker file in the registered location? | System identity, marker only where none is available |
| U5 | Meaning of "three persistent build directories" outside C++ (canonical instructions) | Per toolchain and configuration; through `instruction-governance`, separately |
| U6 | Does `workspace-housekeeping` carry the operational core? | Yes |
| U7 | Preferred tools for **new** projects (uv, pnpm) as guidance | Guidance only, with the conditions of section 3 |
| U8 | Tier 2 evaluations and their cost | After 4f |
| U9 | Is the proposal record (N5) wanted before any real cleanup? | Not until a cleanup needs it |
| U10 | Where the private location list lives | Per project, ignored, beside the project record |
| U11 | Which project adopts first, at which revision | The private adoption proposal, separately |
| U12 | May 4b and 4e change accepted Phase 2 code (`budget.py`, `artifact_ops.py`) and add optional fields to merged formats, with their existing tests kept and no Phase 2 campaign rerun? | Yes for 4b (it corrects a false statement); for 4e only with U1 |
| U13 | "Discover before creating" is consulted only if the canonical consultation trigger says so: a change of the global instructions, through `instruction-governance` | Propose it with 4c, as its own reviewed change; until then the rule works only where an agent already reads the skill |

### 12.3 Not verified in this report

Cargo target sharing and the claimed layout change in a future version; `rustup toolchain list`; a uv dry run or size command; Poetry and
Conda guidance from uv; sccache eviction; the exact trigger of Playwright's collection; other contents of `.wrangler`; Wrangler's global
registry; CMake build-tree relocation and dependency-folder sharing; CPM locking; `-derivedDataPath`; `simctl`; Docker Desktop's disk image on
macOS; geometry-nodes bakes; where Blender keeps its exit file; a macOS statement about the user caches folder.

## 13. Resource estimates

For the implementation, if accepted as proposed (option A; N4 and N5 excluded). High values; generated copies are counted.

| PR | Elapsed | CPU | Repository growth | Of which generated copies |
|---|---|---|---|---|
| 4a | 2 h | 0.05 h | 35 KB | 9 KB (operational core) |
| 4b | 3 h | 0.20 h | 45 KB | 20 KB (`artifact_ops.py` is copied once; formats in 4 skills) |
| 4c | 3 h | 0.15 h | 60 KB | 0 (no record checker: it alone would add 216 KB) |
| 4d (two) | 5 h | 0.10 h | 90 KB | 0 |
| 4e | 3 h | 0.20 h | 45 KB | 10 KB (formats) |
| 4f | 1.5 h | 0.05 h | 20 KB | 0 |
| **Total** | **17.5 h** | **0.75 h** | **295 KB** | **39 KB** |

CI: about 3 runs per PR (public repository). Temporary storage: measured, if the owner lets this repository have a project record; otherwise
unknown again. Network: documentation pages. Inference: unknown. No paid services, installations, builds or downloads of packages.

## Sources

**[V]** (the author read quoted excerpts on 2026-11-29; the reading service's copies were from 2026-11-27 to 2026-11-29, so a page may have changed since):
[uv cache](https://docs.astral.sh/uv/concepts/cache/),
[Wrangler local data](https://developers.cloudflare.com/workers/development-testing/local-data/),
[Playwright browsers](https://playwright.dev/docs/browsers),
[pnpm store](https://pnpm.io/cli/store),
[pnpm store settings](https://pnpm.io/settings/store),
[Docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/),
[Docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/),
[Cargo configuration](https://doc.rust-lang.org/cargo/reference/config.html).
The excerpts were extracted by the service: the pages were not read in full.

**[R]** (delegated checks on 2026-11-29, not re-read):
Cargo [build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html), [home](https://doc.rust-lang.org/cargo/guide/cargo-home.html),
[clean](https://doc.rust-lang.org/cargo/commands/cargo-clean.html), [metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html);
[rustup environment](https://rust-lang.github.io/rustup/environment-variables.html); sccache
[Rust](https://github.com/mozilla/sccache/blob/main/docs/Rust.md) and [local](https://github.com/mozilla/sccache/blob/main/docs/Local.md);
uv [settings](https://docs.astral.sh/uv/reference/settings/), [environment](https://docs.astral.sh/uv/reference/environment/),
[pip interface](https://docs.astral.sh/uv/pip/compatibility/); [venv](https://docs.python.org/3/library/venv.html);
[pip caching](https://pip.pypa.io/en/stable/topics/caching/); [conda clean](https://docs.conda.io/projects/conda/en/stable/commands/clean.html);
[Hugging Face cache](https://huggingface.co/docs/huggingface_hub/guides/manage-cache); [datasets cache](https://huggingface.co/docs/datasets/cache);
[torch hub](https://docs.pytorch.org/docs/stable/hub.html); [npm cache](https://docs.npmjs.com/cli/v11/commands/npm-cache),
[npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci); pnpm [node-modules](https://pnpm.io/settings/node-modules),
[build](https://pnpm.io/settings/build); [Corepack](https://github.com/nodejs/corepack#readme);
[Yarn configuration](https://yarnpkg.com/configuration/yarnrc); [node-gyp](https://github.com/nodejs/node-gyp#readme);
[Turborepo](https://turborepo.dev/docs/crafting-your-repository/caching); [Nx](https://nx.dev/docs/kb/change-cache-location);
Nuxt [cleanup](https://nuxt.com/docs/4.x/api/commands/cleanup); Vite [build](https://vite.dev/config/build-options),
[shared](https://vite.dev/config/shared-options); Nitro [v2 storage](https://v2.nitro.build/guide/storage), [storage](https://nitro.build/docs/storage),
[database](https://nitro.build/docs/database); Cloudflare [Vite plugin](https://developers.cloudflare.com/workers/vite-plugin/reference/api/),
[Wrangler migration](https://developers.cloudflare.com/workers/wrangler/migration/update-v3-to-v4/),
[builds](https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/), [Rust](https://developers.cloudflare.com/workers/languages/rust/);
[FetchContent](https://cmake.org/cmake/help/latest/module/FetchContent.html); [CPM](https://github.com/cpm-cmake/CPM.cmake);
[ccache](https://ccache.dev/manual/latest.html); Apple [debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information),
[file systems](https://support.apple.com/guide/disk-utility/file-system-formats-dsku19ed921c/mac);
[JUCE CMake](https://github.com/juce-framework/JUCE/blob/master/docs/CMake%20API.md);
[BuildKit collection](https://docs.docker.com/build/cache/garbage-collection/); Blender
[directories](https://docs.blender.org/manual/en/latest/advanced/blender_directory_layout.html), [baking](https://docs.blender.org/manual/en/latest/physics/baking.html),
[open and save](https://docs.blender.org/manual/en/latest/files/blend/open_save.html);
[filesystem comparison](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison);
man pages [link](https://man7.org/linux/man-pages/man2/link.2.html), [FICLONE](https://man7.org/linux/man-pages/man2/ioctl_ficlone.2.html),
[statvfs](https://man7.org/linux/man-pages/man3/statvfs.3.html); [XDG](https://specifications.freedesktop.org/basedir-spec/latest/).
