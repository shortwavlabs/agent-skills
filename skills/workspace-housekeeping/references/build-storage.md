# Build storage, by framework

One policy for every build system, then what it means in each. Facts about a tool's behaviour are in the ecosystem
references with their sources; this page is the policy. Sizes and figures here are the owner's reports unless a
measurement is named.

## The policy

1. **Active configurations only.** One build tree per configuration that is in use now, at most three per project.
   Another one is an exception with a reason and an end, recorded in the project.
2. **Source and release artifacts are kept; intermediates are not.** What compiles from committed source and a lock
   file is regenerable: list its folder as disposable in `ops/storage.json`, have the owner authorize the file, and let
   the storage guard clean it.
3. **A build tree is not a place to keep things.** No source that exists only there, no recording, no research
   output, no audition or release build as its only copy. `storage_guard.py scan` lists files in build trees that
   look unique; move them out before anything is cleaned. Preserved binaries go where the policy on preserved
   binaries says.
4. **Reuse pinned dependencies and caches,** by content: a package store, a compiler cache, a fetched framework at a
   pinned revision. Never a second project's build output.
5. **Shared caches are bounded** (30 GB together by default) and are evicted by their own tool, never by path.
6. **Nothing compiled or generated in bulk is committed.** Test executables, object files, rendered audio and
   simulation output stay ignored. Small fixtures that a test needs are tracked deliberately.
7. **Cross-platform release builds come from CI,** from a tagged commit. A local tree is for development.
8. **A temporary worktree ends with its investigation:** results written up, commits pushed, then a plain
   `git worktree remove`. `scan` lists every worktree beyond the primary checkout.

## By framework

| Framework | Intermediates (disposable once classified) | Keep | Bound it by |
|---|---|---|---|
| JUCE and CMake | The build tree: objects, `*_artefacts`, generated projects, `_deps` | Source, presets, the signed release bundle outside the tree | One tree per configuration; a multi-config generator holds Debug and Release in one. Fetch JUCE once at a pinned revision into a shared source cache instead of once per tree. A compiler cache with a size limit |
| Rust and Cargo | `target/`: every profile and target side by side, incremental data | `Cargo.lock`, source, the released binary copied out | `cargo clean` for a profile or target no longer in use; one `target` per workspace |
| Tauri | `src-tauri/target/` (Cargo), `node_modules/`, the front end's `dist/` | Source, lock files, the installers from `target/release/bundle` copied out or built in CI | Both of the above. Debug and release trees together reach many gigabytes: keep the one in use |
| Node.js and front ends | `node_modules/`, `.next`, `.nuxt`, `.output`, `.vite`, `.turbo`, `dist/` | Lock file, source | A content-addressed package store shared by projects, pruned by its own command |
| SPICE and numerical tools | Raw waveform files, per-case working folders, sweep output | Netlists, models, the measurements, manifests | Write raw output into the session's scratch, reduce it there, keep the numbers. No raw file per case by default |
| Blender | Intermediate frames, bake and simulation caches, temporary textures | The `.blend` source, textures that were painted or bought, the delivered stills or GLB | Render intermediates into the session's scratch; keep finals. Caches beside the `.blend` are regenerable only if their inputs are kept |

## Shared Cargo target directories and compilation caches

Evaluated for the case that recovered about 10 GB from one Tauri project (REPORTED by the owner).

| Option | Verdict | Why |
|---|---|---|
| One `CARGO_TARGET_DIR` for several projects | **Not adopted** | No tool bounds it or evicts from it; one `cargo clean` empties every project's build; projects with different features and flags rebuild each other's dependencies. Cargo's own documentation recommends a compiler cache for sharing between workspaces (the Rust reference of this skill, with sources). Its locking under concurrent builds was not established here |
| A compiler cache (`sccache`) as `RUSTC_WRAPPER` | **Adopted as an option, per machine** | Shares compiled dependencies between projects, with a size limit (`SCCACHE_CACHE_SIZE`, 10 GB by default) that makes it a bounded cache. It does not cache binaries, `cdylib` or procedural macros, nor incremental builds, and its local storage serves one server at a time. For a qualified release build, build without it or show that it is excluded |
| One `target/` per workspace, classified disposable | **The default** | Isolation is what makes a build correct to reason about. The guard bounds it: the project budget stops growth, and `clean --disposable` removes it when the tree is not in use |
| Incremental compilation off for one-off and CI builds | **Worth a measurement** | Incremental data is a large part of a debug tree. Not measured here: measure in the project before adopting |

Build isolation and correctness come first: a cache is adopted only where a wrong hit cannot reach a qualified build.

## Detecting drift

```bash
python3 <resource-budgeting>/scripts/storage_guard.py scan      # read-only
```

It reports build trees by evidence (a `CMakeCache.txt`, a `target` beside a `Cargo.toml`, a `node_modules` beside a
`package.json`), their allocated size, more trees than the project keeps, a tree over half the project's budget,
unique-looking files inside a tree, and worktrees. A folder merely named like a build is not reported. It proposes
nothing for removal: classification is the project's committed file, and everything unclassified keeps the rules of
the [policy](policy.md#6-deletion).
