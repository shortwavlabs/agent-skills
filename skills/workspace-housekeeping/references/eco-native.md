# Native: C++, CMake, JUCE and Apple tooling

Build trees, dependency sources, compiler caches, archives and installed plug-ins. A fact carries its source ([X1] to [X8], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is
not this machine's setting. Creation and reuse: [lifecycle](lifecycle.md). Build trees, preserved binaries and deletion: [policy](policy.md#2-builds). Audition builds, plug-in bundles, APFS: [macos-audio](macos-audio.md), which stays as
it is. **Nothing on this page authorizes a command.**

## Discover

| What | Configured by | Documented default |
|---|---|---|
| CMake build tree | `-B`, a preset in `CMakePresets.json` or `CMakeUserPresets.json` [X1] | None. `CMakeCache.txt` identifies a directory as one [X1] |
| FetchContent's content | `FETCHCONTENT_BASE_DIR`; `FETCHCONTENT_SOURCE_DIR_<NAME>` for one dependency [X2] | `_deps` in the build tree [X2] |
| CPM source cache | `CPM_SOURCE_CACHE`, the CMake option over the variable [X3] | None: an option [X3] |
| ccache | `CCACHE_DIR`, `cache_dir` in several configuration files [X4] | `~/.ccache` if it exists, else `$XDG_CACHE_HOME/ccache`, else `~/Library/Caches/ccache` (macOS), `~/.cache/ccache` [X4] |
| sccache | See [eco-rust](eco-rust.md#discover) | |
| JUCE plug-in copies | `COPY_PLUGIN_AFTER_BUILD`, `JUCE_COPY_PLUGIN_AFTER_BUILD`, `VST3_COPY_DIR`, `AU_COPY_DIR` and others [X5] | Not copied (`FALSE`) [X5]; the default folders: [U] |
| Xcode output | The Locations preferences; `SYMROOT`, `DSTROOT` for one command [X6] | DerivedData's place and rules: [U] |
| Simulator runtimes and other components | Xcode's Components settings, `xcodebuild` downloads [X7] | — |

- The inventory reads `CMakeCache.txt` of first-level folders (source, generator, C++ compiler path, build type, macOS architectures), and `CPM_SOURCE_CACHE`, `CCACHE_DIR`, `SCCACHE_DIR`. It does not read presets, toolchain files, `ccache.conf` or Xcode's
  settings, and `CMakeLists.txt` is a program: unknown.
- **Do not configure to find out.** Configuring can download dependencies [X2][X3], and Xcode tools can download components [X7].

## What it is

| Found | Usually, by evidence |
|---|---|
| A directory with `CMakeCache.txt` | A build tree: persistent configuration and outputs [X1]. **In-source builds** put it in the source directory (discouraged, supported [X1]): then nothing is separable by folder |
| `_deps` | Downloaded sources and their builds [X2]. A `FETCHCONTENT_SOURCE_DIR_` points elsewhere, perhaps at someone's own checkout: **source** |
| CPM cache folders | Named by a hash of the arguments, or by `CUSTOM_CACHE_KEY` [X3] |
| `.xcarchive`, dSYM | Apple: keep the archive **of each build you distribute**; a dSYM fits only the binary with the same build UUID, and the same source with another Xcode or settings gives another [X8]. Release artifacts, never with intermediates |
| Simulator devices | May hold application data: persistent state until shown otherwise [U] |
| Installed plug-ins | Outside the build tree, when copying is on [X5]: removing the tree leaves them, and removing them is no build cleanup |
| Audition, cited or approved binaries | Never intermediates ([policy](policy.md#3-preserved-binaries)) |

## Reuse and isolation

- **One canonical tree per justified configuration, reused across branches;** the limit of three persistent build directories stays ([policy](policy.md#2-builds)). Reconfigure rather than start another.
- A tree is compatible when source, generator, compiler, configuration, target **and dependency revisions** are known equal. The cache file shows the first five at most; a compiler's path is not its version, and no dependency revision is in what the inventory reads.
- A cross-compiled tree is its own configuration: a toolchain file sets the compilers early [X1b]. For Apple device platforms, `CMAKE_SYSTEM_NAME` selects the target, and CMake recommends the Xcode generator [X1b].
- Dependencies by branch or tag can move; CMake advises a commit hash for `GIT_TAG` when you do not control the server [X2].
- **Not prescribed [U]:** moving a build tree, sharing `FETCHCONTENT_BASE_DIR` between trees, changing the generator of an existing tree. CMake says it is generally best to leave those directories to the module [X2].
- **ccache** by default trusts the compiler's modification time and size, not its content; `compiler_check = content` hashes it [X4]. `base_dir` makes checkouts share results; `sloppiness` accepts false hits for speed [X4]. A qualified or released build uses neither unless its record says so.
- `hard_link` (off by default): changing an output **changes the cache entry**; the size check does not see a change that keeps the size. `file_clone` (off by default) has no such effect [X4]. Clones share blocks, not inodes: counting inodes does not deduplicate them.

## Who depends on it

- A build tree: tests, debuggers, hosts that load a plug-in straight from it, another build that points into it.
- CPM and ccache caches: every project configured for them, and offline configuration with CPM [X3].
- Installed plug-ins: the owner's sessions and projects in every host.
- Archives and dSYMs: every crash report of that build [X8].
- Xcode components: every project for that platform.

## Growth

- Each tree has its own `_deps` unless configured otherwise. No cleanup of the CPM cache is documented in its README [X3].
- ccache keeps itself under 5 GiB by default, **removing entries by itself** in approximately least-recently-used order, not always the oldest first [X4].
- DerivedData, simulator devices: [U]. Xcode's settings show what removing a component would recover [X7].

## What removes it

| Command or action | Documented scope | Dry run | Also affects |
|---|---|---|---|
| Deleting a build tree | Everything in it, `_deps` included | — | Not installed plug-ins, not archives |
| `cmake --fresh` (3.24) | `CMakeCache.txt` and `CMakeFiles/`; with policy CMP0168 (3.30) FetchContent downloads again [X1] | None documented | Options set by hand in the cache |
| `ccache -c`, `--evict-older-than`, `--evict-namespace` | Down to the limits; by age; one namespace [X4] | `--dry-run` performs no writes [X4]; what it then reports was not read | Other projects' entries |
| `ccache -C` | The **entire** cache [X4] | as above | Every project |
| Removing an Xcode component | That component [X7] | None documented | Every project. Owner |
| Clearing DerivedData, deleting simulators | Not read | [U] | [U]: no guidance |

## Pitfalls

| Mistake | Correction |
|---|---|
| A fresh tree per branch, agent or experiment | Not a configuration |
| "The archive can be rebuilt" | Another UUID, so its dSYM no longer fits [X8] |
| A compiler cache behind a release | Record it: cache, options, compiler check |

## Sources

All read 2026-11-29. A release named here is the latest then, which does not establish that an unversioned page describes it.

| Key | Page | Version |
|---|---|---|
| X1, X1b | [cmake(1)](https://cmake.org/cmake/help/latest/manual/cmake.1.html), [toolchains](https://cmake.org/cmake/help/latest/manual/cmake-toolchains.7.html) | CMake 4.5.1 |
| X2 | [FetchContent](https://cmake.org/cmake/help/latest/module/FetchContent.html) | CMake 4.5.1 |
| X3 | [CPM README](https://github.com/cpm-cmake/CPM.cmake/blob/master/README.md) | `master`; release 0.43.2 |
| X4 | [ccache manual](https://github.com/ccache/ccache/blob/master/doc/manual.adoc) | `master`; release 4.14.3 |
| X5 | [JUCE CMake API](https://github.com/juce-framework/JUCE/blob/master/docs/CMake%20API.md) | `master`; release 9.0.6 |
| X6 | [Apple TN2339](https://developer.apple.com/library/archive/technotes/tn2339/_index.html) | archived, 2017 |
| X7, X8 | Apple: [Xcode components](https://developer.apple.com/documentation/xcode/downloading-and-installing-additional-xcode-components), [debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information) | not stated |

**Not verified, so no guidance:** DerivedData and simulators (two Apple pages were not there); generator changes, moved trees and shared `_deps`; CPM locking; JUCE's default copy folders; Conan and vcpkg.
