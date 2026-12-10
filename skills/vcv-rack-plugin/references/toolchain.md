# Cross-builds and static analysis with rack-plugin-toolchain

[`VCVRack/rack-plugin-toolchain`](https://github.com/VCVRack/rack-plugin-toolchain) builds packages for
`lin-x64`, `win-x64`, `mac-x64` and `mac-arm64` from one Linux host (natively) or any Docker host, and runs
cppcheck. Facts below are from its Makefile and README at commit
[`11597815`](https://github.com/VCVRack/rack-plugin-toolchain/tree/11597815877b01427962c62792d9cf522f6c208e), which
pins `RACK_SDK_VERSION := 2.6.6`, Docker image tag `19` and macOS SDK 12.3. Check the current Makefile before
copying a version.

## Setup (one time)

- Clone it in a path **without spaces**.
- On a Mac, extract `MacOSX12.3.sdk.tar.xz` from Xcode 14.0.1 with osxcross's `tools/gen_sdk_package.sh` and put it
  in the clone's root (README, "Obtain the macOS SDK 12.3"). The exact version is required.
- Native Linux: `make dep-ubuntu` or `make dep-arch-linux` (these run `sudo`), then `make toolchain-all` (about an
  hour per toolchain, 8 GB RAM, 15 GB disk while building) and `make rack-sdk-all`.
- Docker: `make docker-build` (use `JOBS=$(nproc) make docker-build`). Never run the Docker targets with `sudo`.
- Update SDKs without rebuilding toolchains: `make rack-sdk-clean && make rack-sdk-all`.

## Targets

Run from the toolchain clone. `PLUGIN_DIR` is the plugin checkout; give an absolute path (Docker mounts it).

| Native Linux | Docker | Builds |
|---|---|---|
| `make plugin-build PLUGIN_DIR=...` | `make docker-plugin-build PLUGIN_DIR=...` | all four platforms |
| `make plugin-build-lin-x64 ...` | `make docker-plugin-build-lin-x64 ...` | one platform; also `-win-x64`, `-mac-x64`, `-mac-arm64` |
| `make plugin-build-mac ...` | | both macOS packages (`plugin-build-win`, `plugin-build-lin` also exist) |
| `make plugin-analyze PLUGIN_DIR=...` | `make docker-plugin-analyze PLUGIN_DIR=...` | cppcheck only |

On macOS the README notes the Docker targets may need `MAKE=make make -j$(nproc) docker-plugin-build PLUGIN_DIR=...`.

## What the targets do to your checkout

Each single-platform build runs, in `PLUGIN_DIR`: `make clean`, `make cleandep`, `make dep`, `make dist`, copies
`dist/*.vcvplugin` to the toolchain's **`plugin-build/`** folder, then `make clean` again. So:

- the plugin checkout's `build/`, `dist/`, library and built dependencies are deleted, before and after. Do not run
  it on a checkout whose build output you still need, or while another session builds there;
- packages are collected in `<toolchain>/plugin-build/`, not in the plugin's `dist/`;
- `make plugin-build-clean` deletes `plugin-build/`.

The Docker wrapper runs `docker run --rm --interactive --tty`, so it needs a terminal: from a CI job, an agent's
non-interactive shell or a pipe it fails with "the input device is not a TTY". In those contexts use the native
targets inside a Linux environment, or the CI workflow in [ci-cd.md](ci-cd.md).

## What each check establishes

| Check | Establishes | Does not establish |
|---|---|---|
| `plugin-build` / `docker-plugin-build` | The source compiles and links for each platform against the pinned SDK; packages are produced | That the package loads or runs on that platform |
| `plugin-analyze` (cppcheck `src/ -isrc/dep --std=c++11 --error-exitcode=1`) | No cppcheck findings in `src/` (excluding `src/dep`) | Correct DSP, realtime safety, or anything in headers outside `src/` |
| Native SDK build plus smoke test ([build-and-install.md](build-and-install.md)) | The package loads and constructs its modules in Rack on this OS and CPU | Other platforms |
| Host-free tests ([testing.md](testing.md)) | The DSP and module logic under test behave as asserted | Rack integration |

A release needs all four packages built from the same commit, plus at least one native load check; report the
platforms that were only cross-compiled as such.
