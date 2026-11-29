# Rust and Cargo

Where Cargo, rustup and sccache keep things, what may be reused, and what their cleanup really covers. A fact carries its source ([R1]
to [R12], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is not this machine's setting. Creation and reuse:
[lifecycle](lifecycle.md). Classes, approval and deletion: [policy](policy.md#6-deletion). **Nothing on this page authorizes a command.**

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Final artifacts (target directory) | `CARGO_TARGET_DIR`, `build.target-dir`, `--target-dir` [R1] | `target` at the workspace root [R1] |
| Intermediates (build directory) | `CARGO_BUILD_BUILD_DIR`, `build.build-dir`, with templates that can place it in the Cargo home [R1][R2] | The target directory [R2] |
| Cargo home: registry, git, installed programs, credentials | `CARGO_HOME` | `~/.cargo` [R3] |
| Toolchains and rustup's own settings | `RUSTUP_HOME` | `~/.rustup` [R6] |
| Which toolchain | In this order: `+toolchain`, `RUSTUP_TOOLCHAIN`, a directory override, `rust-toolchain.toml`, the default; the middle two are looked for up the folder tree, the nearest first [R5] | rustup's default [R5] |
| sccache | `RUSTC_WRAPPER` or `build.rustc-wrapper` [R1]; `SCCACHE_DIR` | `~/Library/Caches/Mozilla.sccache` (macOS), `~/.cache/sccache` (Linux) [R8] |

- The inventory reads `.cargo/config.toml` (`build.target-dir` only), `rust-toolchain.toml` (channel), the digest of `Cargo.lock`, and `CARGO_HOME`, `CARGO_TARGET_DIR`, `RUSTUP_HOME`,
  `SCCACHE_DIR`. It does not read `build-dir`, the wrapper, the Cargo home's own configuration, parent folders, or directory overrides (kept in rustup's home [R5]): unknown.
- **Do not run `cargo`, `rustc` or `rustup` to find out.** The proxies install the active toolchain when it is absent, by default (`RUSTUP_AUTO_INSTALL=1` [R6]).

## What it is

| Found | Usually, by evidence |
|---|---|
| Target and build directory | A build tree. Profiles and targets are subfolders (`debug`, `release`, `<tuple>/...`), `doc` and `package` beside them; the build directory's layout is internal, and changed in Cargo 1.100 [R1]. Binaries that are cited, released or under test, benchmark baselines and research output left inside are not intermediates |
| `registry/`, `git/` in the Cargo home | Downloaded archives, their unpacked sources, index, bare clones and checkouts [R3]: re-obtainable only while still offered (yanked, deleted and private sources are not) |
| `bin/`, `.crates.toml`, `.crates2.json` | Installed programs and their records [R3], not a cache |
| `credentials.toml` | Registry logins [R3]: secret, never opened |
| A toolchain | Shared. One named by `path` in a toolchain file is a local toolchain [R5]: it may exist nowhere else |
| `pkg/` | wasm-pack's output; git-ignored by default [R9], which makes nothing disposable. Published or cited: a release artifact |

## Reuse and isolation

- **One target directory per project** already holds several profiles and targets side by side [R1]: another profile or `--target` is no reason for a second tree. Another toolchain or other flags in the same
  directory: what is rebuilt was not read [U].
- Without `--target`, dependencies are shared with build scripts and procedural macros, and `RUSTFLAGS` reaches all of them; with it they are separate [R1]. Compare configurations with that in mind.
- **A target directory shared between projects is not prescribed:** locking, collisions and rebuilds were not established [U].
- Sharing compiled dependencies across workspaces is what sccache is for [R1]. Not cached: `bin`, `dylib`, `cdylib` and `proc-macro` crates, and incremental ones by default [R7]. Its local storage supports **one server at a time**;
  concurrent ones race and cause build failures [R8]. `SCCACHE_BASEDIRS` can give a crate another checkout's path, baked into its output [R7]: not for qualified builds unless that is excluded.
- `stable`, `beta` and `nightly` **float:** updating moves them to the latest release [R12], so the same channel name on two machines or days establishes no identical compiler. A toolchain is compatible when the exact version, or the dated
  channel, with the components and targets of the toolchain file [R5], is there, and no other project's override depends on changing it.

## Who depends on it

- The Cargo home and the toolchains: every Rust project of the user. Git checkouts inside serve particular commits [R3].
- A toolchain: each project whose toolchain file, override or environment names it. No page read lists them for you.
- Programs in `bin/`: anything that runs them, build commands included.
- The `.d` files beside artifacts name absolute paths by default [R1]: a moved target directory still points to its old place.

## Growth

- A target directory grows per profile, target and incremental session. Cargo does not track build artifacts for automatic cleanup yet [R2].
- The Cargo home holds a crate twice, archive and unpacked [R3].
- **Cargo deletes from the Cargo home by itself:** what must be downloaded again after 3 months without use, what it can regenerate after 1 month, checked at most once a day by default, during commands that already do much work, and not
  with `--offline` or `--frozen` [R2]. So a cache is no archive: a yanked or private dependency that must survive is preserved elsewhere (`cargo vendor` exists; not assessed here).
- sccache: 10 GB by default, `SCCACHE_CACHE_SIZE` [R8]. How it evicts: [U].

## What removes it

| Command or mechanism | Documented scope | Dry run | Also affects |
|---|---|---|---|
| `cargo clean` | The **entire target directory** without options; limited by `-p`, `--workspace`, `--release`, `--profile`, `--target`, `--doc` [R4] | `--dry-run`, with `--verbose` for the files [R4] | Everything anyone left in there. Whether a separate build directory is included: [U] |
| Automatic cache cleaning | The Cargo home, as above; `cache.auto-clean-frequency = "never"` stops it [R2] | None documented | Every project. The setting is the owner's |
| `cargo clean gc` | The global cache; **unstable**, needs `-Zgc` [R11] | Not read [U] | Every project. Not used |
| Removing parts of the Cargo home | "Cargo will do its best to restore sources" [R3]: a statement about Cargo, not about what is still offered or about credentials and programs | — | Every project |
| Uninstalling a toolchain | Not read [U] | [U] | Projects that pin it |

A target directory is proposed whole or by profile only after its contents were looked at; the owner approves the literal path. The shared ones are the owner's, never a by-product of one project.

## Pitfalls

| Mistake | Correction |
|---|---|
| "`target` is always disposable" | It is where cited binaries, baselines and packages end up. Look inside first |
| Reading a toolchain file as proof that the toolchain is there | It is what a proxy would install [R6] |
| A build command that installs | wasm-pack's `--panic-unwind` installs a nightly toolchain, `rust-src` and a target through rustup [R9]; the documented Worker builds call `cargo install`, and `worker-build` installs toolchains for `--panic-unwind` and `--emscripten` [R10]. Read the command before running it |
| Two sccache servers on one cache | One server [R8] |
| Counting the target directory of one profile as all of it | Other profiles and targets are beside it [R1] |

## Sources

All read 2026-11-29 from the published page or the upstream repository. Latest Rust release then: 1.100.1.

| Key | Page | Version |
|---|---|---|
| R1 | [Cargo Book: build cache](https://doc.rust-lang.org/stable/cargo/reference/build-cache.html) | stable |
| R2 | [Cargo Book: configuration](https://doc.rust-lang.org/stable/cargo/reference/config.html) | stable |
| R3 | [Cargo Book: Cargo home](https://doc.rust-lang.org/stable/cargo/guide/cargo-home.html) (its structure "is not stabilized") | stable |
| R4 | [cargo clean](https://doc.rust-lang.org/stable/cargo/commands/cargo-clean.html) | stable |
| R5 | [rustup: overrides](https://rust-lang.github.io/rustup/overrides.html) | not stated |
| R6 | [rustup: environment variables](https://rust-lang.github.io/rustup/environment-variables.html) | not stated |
| R12 | [rustup: channels](https://rust-lang.github.io/rustup/concepts/channels.html) | not stated |
| R7, R8 | [sccache: Rust](https://github.com/mozilla/sccache/blob/main/docs/Rust.md), [local storage](https://github.com/mozilla/sccache/blob/main/docs/Local.md) | `main`; latest release 0.20.1, so it may describe more |
| R9 | [wasm-pack: build](https://github.com/rustwasm/wasm-pack/blob/master/docs/src/commands/build.md) | `master`; release not read |
| R10 | [workers-rs README](https://github.com/cloudflare/workers-rs/blob/main/README.md) | `main`; latest release 0.9.0 |
| R11 | [Cargo Book: unstable features](https://doc.rust-lang.org/stable/cargo/reference/unstable.html) | stable book, nightly feature |

**Not verified, so no guidance:** target sharing between projects; rebuilds when a toolchain or flags change; `cargo clean` with a separate build directory; since which release `build-dir` is stable;
sccache's eviction; uninstalling toolchains; where `worker-build` writes beyond the documented `build/index.js`.
