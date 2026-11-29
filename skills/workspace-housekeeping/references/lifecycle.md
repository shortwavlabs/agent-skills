# Lifecycle: discover, reuse, create, keep

What to establish before creating a toolchain, environment, dependency store, build tree, cache or copy, and what its record needs
afterwards. Rules stay where they are: classes and deletion in the [policy](policy.md), commands in the [procedures](procedures.md), limits
and registration in `resource-budgeting`, provenance and retirement in `research-provenance`, releases in `release-governance`, other
agents in `development-coordination`. This page adds no approval step and **authorizes nothing**: a finding is not a permission to reuse,
move, change or remove anything.

## Contents
- [Discover before creating](#discover-before-creating)
- [The static inventory](#the-static-inventory)
- [Reading its result](#reading-its-result)
- [Classify by evidence](#classify-by-evidence)
- [Owners and dependants](#owners-and-dependants)
- [Compatible, incompatible, unknown](#compatible-incompatible-unknown)
- [Create, when it is justified](#create-when-it-is-justified)
- [Reproducible, re-obtainable, unique](#reproducible-re-obtainable-unique)
- [Keep and retire](#keep-and-retire)
- [Limits of the inventory](#limits-of-the-inventory)

## Discover before creating

1. **Ask what already exists,** for this project and for this purpose: run the inventory on the project's folder, and on an existing shared
   folder if the project's documents name one.
2. **Reuse what is compatible.** Reuse of something another project owns needs its owner.
3. **Where compatibility is unknown, isolate, and say so.** Unknown is a reason to keep apart, not to replace or repair.
4. **Create only with a reason,** recorded where the thing is registered: incompatible, isolation required, or unknown.

Proportionate: one inventory when a task first needs something new, not before every command. It is not needed for an installed tool used as
it is, for the project's own existing build tree, or for a temporary file. Creating is not a side effect of looking: never start an installer,
a package manager or a version manager "to see what is there", because some download or create what they are asked about.

## The static inventory

```bash
H=skills/workspace-housekeeping/scripts             # or this skill's installed scripts/ folder
python3 $H/inventory.py PROJECT                     # JSON; exit 0, or 2 when a given folder could not be inspected
python3 $H/inventory.py PROJECT --also /shared/cache --sizes
python3 $H/inventory.py PROJECT --need build-tree.generator=Ninja --need build-tree.dependencies=n/a
```

| It reads | Exactly |
|---|---|
| Named configuration, as data, and only the listed keys | `rust-toolchain.toml`, `.cargo/config.toml`, `pyproject.toml`, `package.json`, `.python-version` |
| Lock files, for their digest | `Cargo.lock`, `uv.lock`, `poetry.lock`, `pdm.lock`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock` |
| The project's own records | Project record; registers it declares, under a location it registers, that are provenance registers; release records; handoffs; the git index (which paths it names) |
| First-level folders | Marker files only: `pyvenv.cfg`, `CMakeCache.txt`, npm's `.package-lock.json` (existence) |
| Location variables | The list in the script, one by one, by name |
| Registered locations | Their volume state, as `resource-budgeting` checks it |

| It never does | Instead |
|---|---|
| Start a process, use the network, install, write | The list of executable queries is empty; each addition would be its own reviewed change |
| Run or import configuration that is a program (`vite.config.*`, `setup.py`, `build.rs`, `CMakeLists.txt`, `.envrc`, scripts) | Says that it exists, and that what it configures is unknown |
| Open a secret-bearing file (`.env`, `.npmrc`, credentials, keys), or list the environment | Existence of the listed ones; nothing of their content |
| Search: home folder, workspace, disk, a second level | Only the given folders. A configured location elsewhere: existence and mount |
| Follow a link (the given folder included), read, list or measure through a mount that is not verified, read a large or special file, pass its limits | Unknown, with the reason |

**Its output is private by default.** Do not publish it, attach it to a public PR, or forward it to another agent or provider, unless that is in the scope of your task
and a person has reviewed what it says: paths and file names can be sensitive. Values appear only in the shape of a plain version, name or path, what you pass on the
command line is not repeated, and what looks like a secret is withheld. That is redaction by shape, not secret detection: a short secret used as a name is shown.

## Reading its result

Each entry: what it is and by which tool; **how that was established** (configuration, variable, marker file, registration, or a name only); whether it
exists; its volume; the facts found; the rows of reuse; a proposed class with its evidence; known dependants. `unknown` lists every question it
could not answer; `files_opened` counts the files it opened, by kind.

- `exists: false` means that nothing is there on a verified place. `"unknown"` is not "not there": the volume may be absent, or the location on another
  mount that is not registered.
- A location that is configured and not there yet is where the tool would create it.
- Two sources for one thing (a variable and a file) are both listed. Which one applies is the tool's rule: read its documentation.
- The absence of an entry is not the absence of the thing: only what is named above was looked at.

## Classify by evidence

The classes and their rules are [policy section 4](policy.md#4-storage-classes). The inventory proposes one per entry, and never from a name:

| Proposed | Only when |
|---|---|
| 1 | The git index has files there: staged, committed or both, so protected |
| 2, 3 | A register or handoff (2) or a release record (3) names it; a registration keeps it as original or qualification (2) |
| 7 | A run registered it as its own scratch, and the recorded directory is there now |
| 8 | Anything else: unknown, so nobody's to remove, with `missing_for_a_lower_class` |

**It never proposes 5 or 6.** Those need evidence that reading does not give: that HEAD and history do not hold it (the index shows neither: a path can be staged and
not committed, or committed and staged for deletion), that its inputs are committed and its toolchain and network inputs named, that it can be obtained again. A marker file says what made
it, and a configured location says where a tool was told to keep things. Neither says more.

A class is a proposal for someone to check, not an approval. Documents, run manifests and the contents of the folder are not inspected: a benchmark baseline in a build
tree, a patched package or local data moves it up ([policy](policy.md#4-storage-classes), item 3). Before any manifest, search references with
`artifact_ops.py references` and a control.

## Owners and dependants

Establish, and write down when it is registered: **whose** it is (this project, another one, the machine) and **what depends on it**.

- The inventory reports dependants it saw: an environment on its interpreter, or two given projects on one location. `other_dependants` is always unknown.
- An idle store may still be linked from another project's environment. Copies, clones and hard links survive its removal; symlinks and references break.
- Infrastructure of another project is never changed, upgraded, cleaned or stopped for this one. Ask its owner.
- Anything shared is not the by-product of a project task: not its creation, not its configuration, not its removal. Its accounting, and external volumes: [shared and external](shared-and-external.md).

## Compatible, incompatible, unknown

Reuse only when it is there, on a verified volume, and **every row that applies is known equal now**. One known difference: incompatible. Otherwise unknown: isolate. `missing` names
the rows that are not established, and `candidate` marks what is worth a closer look: it is not a verdict. With the files it reads today, the inventory finds
candidates and incompatible ones; it cannot establish every row of any kind.

| Infrastructure | Rows |
|---|---|
| Toolchain, interpreter | tool, implementation, version, target; not marked for another project's use only (`shared`) |
| Environment | this project, interpreter, lock digest. Across projects never: share the cache, not the environment |
| Installed packages (`node_modules`) | this checkout, lock file, package manager version. Across projects: the store, not the folder |
| Build tree | source folder, generator, compiler, configuration, target, dependency revisions |
| Compiler cache | tool, path mapping understood, not a hard-link mode |
| Dependency store | tool, keyed by exact revision or digest |
| Browser, SDK | tool, the exact version the project pins |
| Base image | digest, not the tag |
| Model, dataset | repository revision and file digests |

- **Needed** is what the project shows (`observed`: its pins, lock file and folder) and what you state (`--need`, shown as `given` or `n/a`). Yours can make an observed
  requirement more precise. It does not replace or drop one: that row is unsettled, and the result unknown. A row you call not applicable never makes it compatible.
- **Found** comes from marker files and registrations. A registration says what was true then, and a marker what was true when it was written: an equal lock digest, interpreter or
  compiler path is "as recorded, not verified now". The lock file of today says nothing about what is installed.
- A range, a partial version, a folder's name, a tool's name, an apparent version or the existence of a cache establishes nothing.
- It is not a solver. Where static reading cannot decide, the answer is unknown, and "would need running X" is an acceptable end.

## Create, when it is justified

1. **Estimate first:** allocated size, duration, downloads, and where the estimate comes from (a pilot, an existing one's size with `--sizes`, a recorded figure). Headroom on
   **every** volume it touches. Limits, reservations and refusals are `resource-budgeting`'s; anything metered needs the owner.
2. **Place it** where its volume is verified and its lifetime is clear: inside the project, or in a registered location. Not in a temporary folder if something will depend on it,
   and not on another volume to save space.
3. **Build trees:** one canonical tree per justified configuration, reused across branches ([policy section 2](policy.md#2-builds)). **The owner's limit of three persistent
   build directories per project stays in force** until it is amended through `instruction-governance`.
4. **Register** what persists: `workspace add PATH --purpose ... --retention ... --identity ... --depends-on ...`, with the reason it is not a reuse and its end condition.
5. A shared checkout, server or store: `development-coordination` first.

## Reproducible, re-obtainable, unique

| Claim | Needs |
|---|---|
| Reproducible | A regeneration that was demonstrated, and compared |
| Re-obtainable | A network offers it **today**, at a stated size and cost; yanked, gated, deleted and private inputs are not |
| Unique | Nothing: it is the assumption until one of the others is shown |

The inventory establishes none of them. A lock file is not a demonstration, a configured store is not re-obtainability, and a cache is not a backup.

## Keep and retire

Retention and preservation follow the class: [policy](policy.md#4-storage-classes), [preserved binaries](policy.md#3-preserved-binaries), [research
evidence](policy.md#5-research-evidence), [backups](policy.md#7-backups-and-archives). When its end condition is met, what was registered is closed there (`workspace state`),
retired by `research-provenance` where it was evidence, and removed only through [policy section 6](policy.md#6-deletion): a manifest the owner approved, or a run's own scratch
with the owner's words. Age, size, an exceeded limit, a proposed class and "nothing uses it" approve nothing.

Evidence labels, authorization and verification are the [operational core](operational-core.md)'s. What the inventory saw is OBSERVED at that time: look again before acting on it.

## Limits of the inventory

- A cooperative safeguard: it limits what this tool does, and confines nothing else.
- Configuration of the user, of parent folders, of other branches and of programs is not read, so what applies may differ.
- It reads little of any ecosystem. What tools keep where, and what their cleanup really covers: [Rust](eco-rust.md), [Python](eco-python.md), [Node](eco-node.md), [Cloudflare](eco-cloudflare.md), [native](eco-native.md), [Docker](eco-docker.md), [Blender](eco-blender.md), [research and AI](eco-research-ai.md). Windows is not supported.
- Reading changes access times on some filesystems. Asking about a path can trigger an automounter. A hung network mount can block: no limit interrupts a system call.
- Volumes are asked before each read and listing, and just before and after a measurement. A change in between, or one that is undone, is not seen. Hard-linked content is read as the
  file it is. Neither was qualified.
- A class, a candidate and a size are as good as what they rest on, at the time of reading. Sizes are upper bounds on what removal frees.
