# Phase 4: workspace lifecycle (design and gap analysis)

| | |
|---|---|
| **Status** | **Accepted** (2026-11-29): the owner's independent review accepted `06b9d97`, with F1 to F4 and decisions U1 to U13; merged as `6e8e3cf` (#28). 4a is accepted and merged ([traceability](09-phase-4a-traceability.md)); 4b (5.5) is accepted and merged (#30); 4c (4.3, 4.4) is accepted and merged (#31); 4d.1 (Rust, Python, Node, Cloudflare) is accepted and merged (#32); 4d.2 (native, Docker, Blender, research and AI) is accepted and merged (#33); 4e (4.1, 5.2) is accepted and merged (#34); 4f is accepted and merged (#35, [exit record](11-phase-4-exit.md)), and so are its three corrections (#36 to #38): Phase 4 is complete (2026-11-30). Design only: no skill, script, format, configuration or global instruction changes with it. Implementation needs a separate assignment per increment |
| **Part of** | [RFC 0001](README.md), Phase 4 of the [roadmap](07-roadmap.md#phase-4-integration) |
| **Basis** | The audit was made on `main` at `5214b3e`; the document is reconciled with `1f9f62a` (#27). A read-only audit of this repository and of official documentation. No disk inventory, installation, build, cleanup, remote account or product repository was touched |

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
12. [Deferred features and owner decisions](#12-deferred-features-and-owner-decisions)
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
| G7 | **Discovery can write.** Querying a tool may install a toolchain (rustup installs the active toolchain by default [R]) or fetch a package manager | [4.3](#43-read-only-discovery-f3) |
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
| C6 | "At most three persistent build directories" has no meaning for `target/`, `.nuxt/`, `.output/`, `node_modules/` or virtual environments | **F4:** one canonical build tree per justified compatibility configuration ([4.7](#47-persistent-build-trees-f4)). The canonical instruction block changes only through `instruction-governance` |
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
| Read-only discovery of configured paths | New script, static by default ([4.3](#43-read-only-discovery-f3)) |
| Absent volumes, shared accounting | Additive changes to `artifact_ops.py` and `budget.py` |
| Deleting anything but a run's own scratch | Owner, per approved entry; no new code |
| Changing cache sizes, locations, tool configuration, environment variables, Docker settings, toolchain defaults | Owner |
| Relocating anything, creating symlinks, migrating package managers | Owner, outside Phase 4 |

### 2.3 New mechanisms: justified, optional and refused

| # | Mechanism | Verdict |
|---|---|---|
| N1 | `inventory` (read-only): for explicit project folders, report configured cache, environment, toolchain and build locations, how each was established, whether it exists, its volume, a class **proposal** with its evidence, and known dependants | **Justified:** paths depend on environment, configuration and defaults; guessing from directory names is the failure this phase exists to prevent |
| N2 | External volume safety ([5.5](#55-external-volume-safety-f1)) | **Accepted** (F1) as a narrowly scoped correction of accepted Phase 2 code, in the 4b assignment (U12) |
| N3 | Shared entries in the project record, charged for budgeting ([5.2](#52-accounting-f2)) | **Accepted** (option A, U1), additive, in the 4e assignment (U12) |
| N4 | A machine-level record for shared infrastructure (option B) | **Deferred** until practical adoption establishes a need (U1) |
| N5 | A cleanup-proposal record and a re-validation command that deletes nothing | **Deferred** until a need is demonstrated (U9) |
| N6 | Automatic cleanup, garbage collection schedules, deduplication, cache relocation, a compatibility solver | **Refused** (a later scheduler may only invoke qualified procedures: [roadmap](07-roadmap.md#later-scheduled-maintenance)) |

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

**The references of 4d.1 and 4d.2** replace 3.1 to 3.9 as sources: each fact there carries its page, version and date. What this matrix says and they do not, is not verified.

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

The columns map names and classify nothing (owner, 2026-11-30): a registration or a retention establishes no class, and what is not established is 8.
The class is a **separate, optional, backward-compatible field** (U3: accepted, with 4e; about 0.5 KB in five places), not new
values of the retention enum: values of merged formats do not change, and records without it stay valid.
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

### 4.3 Read-only discovery (F3)

**Static by default.** The first version runs no external tool. It reads only:
1. the project's own record, registers, release records and handoffs;
2. **named configuration and lock files** of explicitly given project folders, parsed as data (JSON, TOML, INI, plain lists).
   Configuration that is a program (`vite.config.*`, `nuxt.config.*`, `setup.py`, `build.rs`, `CMakeLists.txt`, `.envrc`, package
   scripts) is **never executed or imported**. What only such a file could tell is unknown;
3. **named, nonsecret environment variables** (an explicit list of location variables; nothing is dumped or matched by pattern);
4. registered locations, with their volume state ([5.5](#55-external-volume-safety-f1));
5. documented defaults, labelled as defaults and not as facts about this machine.

Secret-bearing files and variables are listed by existence at most, never opened, and never appear in output. No home or disk
scan. Sizes only when asked, through `artifact_ops.measure`, with an entry and time limit; past it, the size is unknown.

**Executable queries** may be added later, one by one, each a reviewed change (U2). An entry needs all of:

| Requirement | Because |
|---|---|
| The exact arguments, and documentation that they only report | A subcommand may read in one version and write in the next |
| The real executable, resolved and identified. Shims and version managers (Corepack, rustup proxies, pyenv-style and directory-environment tools) are refused unless their safe mode is documented | A shim may download or install a toolchain or a package manager before it answers |
| A working directory and environment that make it load no executable project configuration | Configuration may be a program |
| Network, automatic installation, automatic garbage collection and telemetry off, by documented switches | A query may fetch, install, or trigger the tool's own cleanup |
| No cache, index or configuration written, shown on a synthetic fixture by comparing its files before and after | Documentation may not say |
| A time limit, an output limit, and no secrets in arguments, environment or output | |
| A named version range it was verified for; another version is unknown | |

If any of these is not established, **the query is not run**: the result is "unknown, would need running X". Unknown is an
acceptable result. **An allowlist is not a sandbox:** it limits what this skill asks for, not what the tool does. Nothing here
confines a process, and no claim of confinement is made.

**As implemented in 4c** (`inventory.py`, in review; corrected after the reviews of `4aa33b4` and `f47d44a`): the git index is read as one of the project's own records. Presence protects;
absence says nothing about HEAD or history (F1). No class is lowered to 5 or 6, and reuse needs facts that hold now, not a registration, a marker's text or the caller's word (F2).
Reads, listings and measurements, entry by entry, stay on verified mounts (F3). Output is private by default, and registers and records are used only in their expected form (F4). Item 5 (documented defaults) is left to the ecosystem references. Home and parent configuration, run manifests and documents are not read.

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

### 4.7 Persistent build trees (F4)

- **One canonical build tree per justified compatibility configuration.** A configuration is justified when its outputs cannot be
  built in an existing tree: another source folder, generator, toolchain, target or configuration (for example a sanitizer).
- **No redundant tree** without a documented reason. A branch, an experiment or an agent session is not a configuration: the
  canonical tree is reused across them.
- **Additional persistent trees** count against the project's budgets and need an explicit justification with an end condition.

This is not "three per toolchain and configuration": a limit that multiplies with the number of configurations would permit
the duplication it is meant to prevent. Today's exceptions (active research, protected qualification builds, builds cited by name)
stay. Environments and `node_modules` are not build trees.

**The canonical text** changes separately, through `instruction-governance` (U13). Draft for that proposal, not applied:

> One canonical persistent build directory per justified compatibility configuration (source, toolchain, target, configuration),
> reused across branches. No redundant directory without a documented reason; an additional persistent one needs an explicit
> justification with an end condition, inside the project's storage budget. Exceptions as today.

## 5. Shared infrastructure and external storage

### 5.1 The boundary problem

Claims, project records and release locks end at a checkout. A shared cache does not. Three options:

| Option | What | Decision (U1) |
|---|---|---|
| **A. Charge growth, no new record** | A project record may list a shared location. Its physical size is shown, not charged; growth observed around the project's operations is charged to that project for budgeting ([5.2](#52-accounting-f2)). Headroom stops as today | **Accepted**, for 4e |
| **B. One machine record** | A, plus one ledger for shared infrastructure outside checkouts, with limits, reservations, users and lock | **Deferred** until practical adoption establishes a need |
| **C. Native tool limits** | Limits the **owner** configures in a tool that has them (reported for ccache, sccache, BuildKit and Cargo's age rule [R, V]; none found for npm, uv, pip or the Hugging Face cache [U]) | **Described** in the references, never applied by an agent |

**What stays a limitation.** The current tools are per checkout. Under option A there is **no machine-wide exclusion**: another
checkout's reservations, claims and operations are not seen, no limit holds over several projects together, and nothing
prevents two checkouts from filling one disk except each one's own headroom minimum. No document or tool message may imply
otherwise. There is no shared-cache cleanup automation.

### 5.2 Accounting (F2)

Four different quantities, never used for one another:

| # | Quantity | What it is | What it is not |
|---|---|---|---|
| 1 | **Measured allocated storage** | Allocated bytes of a location at one moment, each inode once, with its unknowns | Recoverable space; anybody's share |
| 2 | **Observed growth** | The change between two measurements of a location, over a stated interval | What was written: creation and removal between two looks cancel out |
| 3 | **Budget charge** | A number derived from observed growth by a fixed rule, used to apply limits | A measurement of what a project or operation caused |
| 4 | **Causal contribution** | What an operation really added | **May be unknown**, and is recorded as unknown when other writers may have been active or the location was not observed throughout |

**The charge is not a bound.** With concurrent writers and creation or removal between samples, the charge of a project may be
larger or smaller than its true contribution. It is neither a lower nor an upper bound, and is never reported as one. It is
conservative only in this sense: increases seen while the project's operations ran are charged to it and not left uncharged
because someone else may have caused them.

| Situation | Rule |
|---|---|
| Overlapping operations of one project | Each operation's record shows the whole increase it observed, marked overlapping, with its causal contribution unknown; its per-operation limit uses that number. The **project's** charge counts one interval of increase once |
| Overlapping operations of several projects | Each project charges what it observed. The sum over projects may exceed the growth; it is never presented as a total |
| Shared location on two records | Physical size is shown in each, with "shared", and summed nowhere |
| Same path registered twice, or under another name | One entry, by resolved path, device and inode |
| Shared location inside a project-private root | Carved out of the private occupancy, and shown as shared |
| Private path inside a shared location | Registration refuses: one path has one accounting |
| Two shared locations, one inside the other | The inner one is carved out of the outer one |
| Hard links between private data and a shared location | Each measurement counts the inode once within itself, so the same bytes may be in both numbers. Both say so; they are not added and nothing is subtracted |
| Clones, compression, sparse files | Allocated size as the filesystem reports it; shared clone blocks may be counted in several places. Stated with the number |
| No allocated size, unreadable entries, unverified volume | Unknown. A limited dimension that is unknown refuses, as today |
| Contents before adoption | A baseline recorded at registration: shown, charged to nobody |
| Shrinkage (a tool's own collection, the owner, another project) | Recorded as an observation. **The charge does not go down** and no budget is refunded; re-basing is a relaxation and needs the owner |
| Growth between this project's operations; unregistered or unwrapped writers | Shown as "unattributed since the last observation", charged to nobody, and visible to the headroom minimum. If it coincides with a project's operation it is charged to that project, with causal contribution unknown |

**Not a loophole for declared work:** an operation that may grow a shared location declares it as written; its estimate is reserved,
its observed growth counts for the per-operation limit, the project's charge counts for the retained limit, and headroom applies. Growth
in an undeclared shared location stays a documented limitation, seen only as falling free space.

**As implemented in 4e** (corrected after the reviews of `8bf153a` and `bf52143`), where the rules above left a choice:
- The charge is made of intervals between observations at the beginning and end of operations and at `project measure`, in the order of the project lock: it does not depend on when a monitor happens to look. A peak in between counts for the
  operation's own limit only.
- An operation's growth limit applies to everything it declared together, each inode once, and to each part alone; the two are not added.
- An interval that nobody measured to its end makes the charge incomplete, until the owner re-bases it, unless another operation's interval covers it. Settling measures nothing.
- A shared location that is gone or replaced is unknown, also on a verified volume: it was registered existing, so absence is not emptiness. An absent one blocks work that declares it, and work whose private occupancy contains it.
- Registration, re-basing and lowering a recorded class need the owner's words. Nothing is registered or re-based while an operation may be at work.
- Growth, charge and retained consumption are three figures (F1). At its end every limited operation of a project with shared locations is judged by the project's accounting as it is then, under the lock: an overlapping one's charge included, a
  monitor's projection not, and an estimate only while every registered private volume is verified (F1a). What is charged under a reservation is taken off it, whoever wrote. An incomplete charge refuses under `retained_gib` and is a note under `reassess_gib` alone.
- Recorded sizes are private, allocated and logical alike; growth at the end and at its highest have two names (F2). A shared reading stays on its mount, and a written path must use the registered name (F3). A mount in it that is met and not established refuses the operation with or without limits (F3a).
- Earlier runtimes keep the new fields and enforce none of them (F4).

### 5.3 Ownership, active use and protection

| Question | Answer |
|---|---|
| Who owns it | The machine's owner, unless a project registered it as its own |
| Who depends on it | **Copied, cloned, hard-linked:** dependants survive its removal. **Symlinked or referenced** (pnpm global virtual store, uv symlink mode, conda soft links, model snapshots, an environment's interpreter): dependants break. **Index only** (compiler caches): slower. **State:** data is lost |
| Who uses it now | `path_in_use.py`, plus a claim `resource=<name>@<location>` for maintenance. Unknown visibility blocks |
| Who may need it later | Known dependants from project records, tool registries (pnpm's registered projects, Playwright's clients) and the statement "others unknown", which is always there |
| Another agent's cleanup | Prevented only by not doing it: no tool here cleans a shared location. Tools' own garbage collection (G8) is disclosed in each reference, with its opt-out as an owner setting |
| Isolation | Required for anything that changes build outputs or is mutated in place (environments, `node_modules`, build trees, emulator state) |

### 5.4 External storage

Roles (workspaces, build intermediates, dependency caches, scratch, retained research, models and datasets) map to
locations that the **owner** chooses. Public skills contain role names only. The configuration is private, ignored and
project-local (U10), read by N1 and by registration; a role without a location uses the tool's own default, which is reported
as a default.

| Risk | Design |
|---|---|
| The volume is not mounted: the path is missing, or is an ordinary folder on the system disk that fills silently | [5.5](#55-external-volume-safety-f1) (fixes G3) |
| Links do not cross filesystems: hard links and reflinks fail between mounts [R] | Estimates assume copies. uv and pnpm copy instead of linking [V]; a "shared" cache may double storage |
| exFAT has no hard links, symbolic links or permissions [R] | Refused for environments, stores, Conda, model caches with snapshots, checkouts and build trees. Capabilities are declared or probed in registered scratch, never assumed |
| Volumes of one APFS container share free space [R] | Nothing new: within one checkout reservations are not attributed to a volume, so a shared pool is not counted twice (other checkouts' reservations are not seen, G4). Attributing them per volume would need to know the pools, and is not proposed |
| Virtual environments do not move [R]; build trees may not [U] | Relocation means recreating and verifying, never `mv`. A cross-volume move is a copy and a delete, and is not atomic |
| Permissions and ownership options of removable volumes | Recorded; a volume that ignores ownership is refused for anything with executables or secrets |
| Unplugged or asleep during work | [5.5](#55-external-volume-safety-f1); no sole copy of classes 1 to 3 on one external disk |
| Case sensitivity, path length, file size | Declared capabilities; a mismatch is a refusal for checkouts and environments |

Phase 4 performs no migration, symlink creation, environment change or relocation.

### 5.5 External volume safety (F1)

The behaviour 4b will implement; nothing is changed now. It corrects G3: a registered path that is not there measures 0 bytes, and
its free space is read from a parent that may be another volume.

**Terms.** A registered location is **local** (on the volume of the checkout) or **external** (anything else). An external location is
registered with an **established volume identity**. Its state at any moment is one of:

| State | When | Effect |
|---|---|---|
| **Verified** | The recorded volume is mounted there, and its identity was established now | Operations may proceed to the other checks |
| **Absent** | The mount point or the volume is not there | Unknown; refuse |
| **Wrong** | Another volume is mounted there, or an **ordinary folder** stands at the unmounted location | Unknown; refuse. What stands there is reported, and neither measured as the location nor touched |
| **Unverifiable** | The identity cannot be read, or the query fails or is ambiguous | Unknown; refuse |

**Unknown is not empty:** it is not 0 bytes, not "nothing retained", and not a free-space figure.

**Identity (U4).** Preferred: the identifier the system gives the filesystem, with the mount boundary checked (the location's device differs
from that of the folder containing its mount point). Which read-only platform queries give it, and with which privileges, is established in
4b; a query that cannot be shown to be read-only is not used ([4.3](#43-read-only-discovery-f3)), and the state is then unverifiable.
Fallback, with the owner's approval for that location: a marker file with a random identifier. A marker can be copied, so it counts only
together with the mount-boundary check, and is reported as the weaker identity.

**Order.** Identity is established **before** anything else that could act on the location: before a directory is created, a path is measured,
free space is read, a reservation is made or a process is launched. The sequence is: resolve the path without following a symlink off the volume;
establish the identity; measure; check limits and headroom; reserve; create directories; launch.

**Absent child versus unavailable volume.**

| Situation | Result |
|---|---|
| Verified volume, the registered folder or a folder to be written does not exist yet | Legitimately absent: occupies 0, may be created after the checks |
| Volume absent, wrong or unverifiable | Unknown; refuse, whatever exists at the path |
| Local location whose folder does not exist, its nearest existing ancestor on the checkout's volume | As today: occupies 0 |
| Local location whose nearest existing ancestor is on another volume | Unknown; refuse |

**Free space** is read only from the verified volume itself. The search for an existing ancestor never crosses a mount boundary, so the system
volume's free space is never a substitute.

**During a run.** Every monitoring check first establishes cheaply that each written external location is still on the volume verified at the start
(same device, still a mount boundary), and that its free space can be read. Loss, change or a failed check stops the command's process group, with
its own reason (volume lost), like lost monitoring today. Then:
- nothing is retried, recreated, moved or remounted, and nothing is written to the path;
- partial outputs, scratch, the log and the record are kept; the record lives in the checkout's own state, not on the lost volume;
- the final measurement is **unknown**, the verdict is never `within`, and the operation is failed;
- its reservation stays until settled, and settling an external one needs the volume verified again, or the owner's words.

**At the end** of an ordinary run the identity is established once more before the final judgement; otherwise the end is unknown.

**Existing records.** A registered path on another volume without a recorded identity becomes **unverifiable** and refuses until the owner lets the identity
be recorded. A record with only local paths behaves as today. No existing measurement, reservation, headroom or suspension rule is
relaxed; one that becomes stricter is listed in the 4b PR. The in-use check, deletion checks and scratch removal also refuse on anything but a verified volume.

**Tests planned for 4b,** each refusal with a passing twin that differs in one thing: verified volume; absent mount point; ordinary folder at the
mount point; another volume there; identity query failing; identity ambiguous; marker matching without a mount boundary; marker matching with one;
absent child on a verified volume; absent local folder; local folder whose ancestor is elsewhere; order (no directory, reservation or process
exists after a refusal); free space never from a parent volume; volume lost during a run; volume replaced during a run; identity lost before the
final judgement; settlement before and after verification; records without identity; all existing storage tests unmodified. Volumes are simulated by
an injected identity provider in the test process only; real disk images or external disks are not used without the owner's authorization.

**Corrected by the independent review of 4b** (#30 at `abc871d`; three findings, reproduced before they were corrected):
- **F1:** the identity is established after the **whole** sequence of final readings, free space included, and the same for the preflight and every look.
- **F2:** "its device differs" does not establish a mount boundary, nor equal devices that nothing is mounted in between. The platform's own mount topology does;
  where it does not say exactly one mount, the state is unverifiable. A location is checked as it was registered, in the removal paths too, not where its path leads.
- **F3:** an operation keeps the volumes it began on. Settling it without the owner's words needs those, not what is registered at the path since.
- **Boundary:** a declared write where volumes are mounted by convention, with nothing mounted there, refuses before the launch without limits too.

## 6. Integration with earlier operational skills

### 6.1 Who owns what

| Skill | Keeps | Phase 4 adds |
|---|---|---|
| `resource-budgeting` | Budgets, reservations, monitoring, scratch, suspension | Shared accounting and volume identity (N2, N3). Remote build minutes stay its subject |
| `research-provenance` | Retention, retirement, registers | The mapping of classes 2, 5 and 7; nothing is renamed |
| `release-governance` | Candidates, published bytes, rollback targets | Housekeeping treats every recorded candidate as class 3 |
| `development-coordination` | Claims, activity | Resource claims for shared locations (already possible); the proposal about an agent's own changes stays **unapproved** and is not used; a guarded execution form (run only if the check permits) is a separate proposal |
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
| Adopting the operational core | 4a (U6: yes) |
| README section for the family | 4f |
| Aligning domain vocabularies | Deferred: no need demonstrated |
| Tier 2 run across the skills | Deferred until Phase 4 completion, with separate cost authorization (U8) |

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

### 7.1 Cost, delegation and gating

Generalized from two noncompliance incidents in the design assignment (recorded privately): a metered documentation service was used although paid services were
prohibited, and a coordination check was displayed without deciding anything.

- **Metered use is paid use.** A connected service, bundled credits, a subscription or an existing credential is not an authorization. An external tool whose cost is
  unknown counts as metered. It needs the owner's words for that assignment, with a ceiling; the first sign of an unexpected charge stops the work.
- **Delegation inherits** every scope, cost, authorization and resource restriction of the parent assignment, stated in the delegation with a tool list and a ceiling. What
  cannot be restricted is not delegated. Delegated consumption is the parent's consumption.
- **A check gates or it is not a check.** A consequential operation runs only as the continuation of its preflight's permitting result, by its own exit status. Blocking and unknown
  stop. An explanation afterwards is not a permission before. An agent's own list of files is supporting evidence, not authorization.
- **Declare what is measurable.** A budget names the instrument of each line, and says which lines nothing measures. Unknown is never reported as zero.

These are requirements for how Phase 4 work is done. Nothing is configured by this document.

## 8. Implementation sequence

Accepted: 4a to 4f, in this order, as stacked draft PRs, each independently reviewed and useful alone. **Each increment needs its own implementation assignment**; U12 permits the
narrow changes of 4b and 4e inside theirs, and authorizes nothing before it. Phase 4 does not become a general storage management platform.

| PR | Content | Depends on |
|---|---|---|
| **4a** Housekeeping consolidation | C2 to C9 wording, D11, pointers, `macos-audio.md`, generalized description, operational core, scenarios and triggers for the existing skill. No behaviour change | Assignment |
| **4b** Missing-volume correction (N2) | [5.5](#55-external-volume-safety-f1) in `artifact_ops.py` and `budget.py`, optional identity fields | 4a |
| **4c** Lifecycle and inventory (N1) | `lifecycle.md`, the static inventory ([4.3](#43-read-only-discovery-f3)) with an **empty** executable allowlist, "before creating" in the core, the separate trigger proposal (U13) | 4a, 4b |
| **4d** Ecosystem references | Two PRs: Rust, Python, Node and web, Cloudflare; then native, Docker, Blender, research and AI. Only facts read from authoritative, non-metered sources, dated; the others stay marked unverified and their instruction is deferred | 4c |
| **4e** Shared accounting (N3) | [5.2](#52-accounting-f2), the optional storage class (U3), `shared-and-external.md` | 4b, 4c |
| **4f** Integration and qualification | Family README section, scenarios across skills, the platform statement of section 10 A | all |

N4 and N5 are not scheduled. Executable queries are separate changes after 4c.

## 9. Tests and mutation testing

- **Deterministic, offline, synthetic, bounded.** Temporary homes and projects; no real cache, container, simulator, external disk or account. Volumes are simulated inside the test process.
- **F1:** the list in [5.5](#55-external-volume-safety-f1).
- **F2:** each row of [5.2](#52-accounting-f2): overlapping operations of one project (one interval charged once, both records marked, contribution unknown) and of two projects; duplicate, nested and carved-out paths; a private path inside a shared
  location refused; hard links present in both measurements and added nowhere; baseline charged to nobody; shrinkage refunds nothing; an unwrapped writer's growth shown and charged to nobody between operations, and charged with
  unknown contribution when it coincides; no output calls the charge a bound or a cause.
- **F3:** program configuration is never executed (a fixture whose configuration would write a file); no process is started at all by the static version (a test that fails on any); only listed variables are read (a canary
  secret never appears in output); secret files are never opened; unresolvable values are unknown; nothing is created in the project or the temporary home.
- **F4:** documentation only; the canonical block's own test stays with `instruction-governance`.
- **Classes:** unknown never becomes disposable; a folder called `cache`, `build` or `target` that is cited, committed or registered is not class 5; local service state, named volumes, archives and releases never appear as removable.
- **Passing twins** for every refusal, differing in one thing, asserting the reason. Existing tests stay unmodified, except for additions.
- **Portability:** the same tests on macOS and Linux CI; platform-specific ones are skipped with a named reason, not silently.
- **Mutation:** targeted, on changed code only: about 25 for 4b, 15 for 4c and 30 for 4e. The harness reports detections **by kind**: assertion, exception, timeout. Acceptance counts assertions; the others are listed for
  review. Earlier campaigns are not rerun, and earlier evidence stays attached to its own revision.
- **Scenarios:** at least 8 positive and 4 negative for the skill; about 25 triggers. Tier 2 is deferred (U8).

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
3. An absent, wrong or unverifiable volume is unknown everywhere and refuses, before any directory, reservation or process; its loss during a run stops the
   operation and keeps partial results; a legitimately absent child of a verified volume still works (5.5).
4. No class is derived from a directory name alone; unknown is never proposable; classes 1 to 4 never appear in a proposal (tests).
5. The static inventory starts no process, writes nothing, reads only listed files and variables, and lists what it could not establish; no document
   calls an allowlist a sandbox.
6. Measured storage, observed growth, budget charge and causal contribution are separate in every record and message; the charge is never called a bound or
   a cause; a shared location's physical size is in no total; a declared shared location cannot grow without the project's limits and headroom
   applying; no text implies machine-wide exclusion.
7. Every ecosystem statement has an authoritative page, read without metered services, and the date; no [R] or [U] fact is prescribed, and what
   could not be read is marked unverified and its instruction deferred.
8. No personal path, product name or account identifier in public files; locations are configurable.
9. Existing audio, macOS and evidence guidance is preserved: each moved rule is traceable.
10. macOS and Linux self-tests, normally and under `-O`; Windows declared; mutation results reported by kind.
11. `SKILL.md` about 150 lines, references one level deep, generated copies in sync, growth estimated with copies.
12. Persistent build trees follow F4; the canonical instruction changes only through its own proposal.
13. Existing records stay readable, format changes are optional fields, existing regression tests pass unmodified.
14. Nothing is installed, configured, migrated, scheduled or adopted.

## 12. Deferred features and owner decisions

### 12.1 Deferred

Automatic maintenance; scheduling (a later [roadmap](07-roadmap.md#later-scheduled-maintenance) item); garbage collection; a machine record (N4); a cleanup-proposal record (N5); executable discovery queries; deduplication; relocation
and migration tools; symlink farms; remote cache services; Windows support; scanning homes or disks; CI cache management; a build
compatibility solver; changing the retention enum; merging digest recipes; adopting the coordination proposal; Tier 2.

### 12.2 Owner decisions (recorded 2026-11-29)

| # | Decision |
|---|---|
| U1 | Option A now, C documented, B deferred |
| U2 | Static discovery first; a narrowly verified executable allowlist |
| U3 | An optional, backward-compatible storage classification field |
| U4 | System volume identity preferred; an owner-approved marker fallback where appropriate |
| U5 | Canonical justified build trees, as in F4 |
| U6 | Housekeeping adopts the operational core |
| U7 | uv and pnpm are guidance for compatible new projects, not migration mandates |
| U8 | Tier 2 evaluation is deferred until Phase 4 completion and separate cost authorization |
| U9 | The cleanup proposal schema is deferred until a need is demonstrated |
| U10 | Private, ignored, project-local location configuration |
| U11 | The intended incremental adoption project is named privately; its proposal still needs separate approval |
| U12 | Narrow changes to accepted Phase 2 code, and optional backward-compatible format extensions, are permitted in the future 4b and 4e implementation assignments, subject to independent review. **This authorizes no implementation now.** Existing records, format compatibility and regression tests are preserved; earlier qualification evidence stays attached to its original revision |
| U13 | Canonical discovery and housekeeping consultation triggers are proposed through `instruction-governance`; installation needs separate approval |

### 12.3 Not verified in this report

Nothing was re-read for this revision: no metered retrieval was allowed, and no authoritative page was fetched. The labels are those of the first version.

Cargo target sharing and the claimed layout change in a future version; `rustup toolchain list`; a uv dry run or size command; Poetry and
Conda guidance from uv; sccache eviction; the exact trigger of Playwright's collection; other contents of `.wrangler`; Wrangler's global
registry; CMake build-tree relocation and dependency-folder sharing; CPM locking; `-derivedDataPath`; `simctl`; Docker Desktop's disk image on
macOS; geometry-nodes bakes; where Blender keeps its exit file; a macOS statement about the user caches folder.

## 13. Resource estimates

Planning inputs, not execution authorization. High values per increment; generated copies are counted. Each assignment declares its own budget, with the instrument of each line.

| PR | Elapsed | CPU | Repository growth | Of which copies | Mutants | CI runs |
|---|---|---|---|---|---|---|
| 4a | 2 h | 0.06 h | 35 KB | 9 KB (operational core) | 0 | 2 |
| 4b | 3 h | 0.20 h | 60 KB | 20 KB (`artifact_ops.py` once; formats in 4 skills) | 25 | 3 |
| 4c | 2.5 h | 0.12 h | 45 KB | 0 (static; no record checker, which alone would add 216 KB) | 15 | 2 |
| 4d (two) | 4 h | 0.08 h | 70 KB | 0 | 0 | 4 |
| 4e | 3 h | 0.20 h | 50 KB | 10 KB (formats) | 30 | 3 |
| 4f | 1.5 h | 0.06 h | 20 KB | 0 | 0 | 2 |
| **Total** | **16 h** | **0.72 h** | **280 KB** | **39 KB** | **70** | **16** |

| Line | Ceiling per increment | Measurable |
|---|---|---|
| Metered services | 0 unless the owner authorizes a named one with a ceiling | By construction: the list of tools used |
| Delegated model calls | 0 by default | Same |
| Full validation | One pair (normal and `-O`) on the final revision, one more if it fails | `budget.py run` (CPU of reaped children, elapsed time) |
| Temporary storage | 64 MiB | **Not measurable** without a project record in this repository: an owner decision per assignment |
| Network | Git and GitHub; authoritative pages by authorized, non-metered access only | Not measurable |
| Inference | The assignment's session | Not measurable |

Stop and ask at 1.25 times any measurable line. 4d's scope depends on what can be read without metered access: facts that cannot are left unverified, and its size shrinks accordingly.

## Sources

The retrieval behind both lists used a metered service that the assignment prohibited ([7.1](#71-cost-delegation-and-gating)). The facts are kept with their labels; none is prescribed, and each is re-read by authorized means in 4d or stays
unverified.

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
