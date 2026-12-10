# Build and install with the Rack SDK

Use the SDK for local development, host-free tests and native smoke tests. For packages for other platforms, see
[toolchain.md](toolchain.md) or [ci-cd.md](ci-cd.md).

## Get a pinned SDK

```text
https://vcvrack.com/downloads/Rack-SDK-<version>-<os>-<cpu>.zip
```

At 2.6.6 the archives exist for `lin-x64`, `win-x64`, `mac-x64` and `mac-arm64` (checked 2026-12-10; `lin-arm64`
and `win-arm64` return 404). `latest` URLs redirect to the newest version, so pin the version in scripts and CI.
Each archive unzips to a folder named `Rack-SDK`; rename it per platform if you keep several.

Build with the SDK whose major version matches `plugin.json`'s `version` (2.x for Rack 2). The SDK's minor version
sets the newest API you can call; check `$RACK_DIR/include` before using a newer one.

Platform prerequisites, from the VCV manual's Building page:

- **macOS**: Xcode command line tools, and Homebrew `git wget cmake autoconf automake libtool jq python zstd pkg-config`.
- **Windows**: MSYS2, building in the **MinGW 64-bit** shell (not the default MSYS shell), with
  `pacman -Syu git wget make tar unzip zip mingw-w64-x86_64-gcc mingw-w64-x86_64-gdb mingw-w64-x86_64-cmake autoconf automake libtool jq python zstd mingw-w64-x86_64-pkgconf`.
- **Linux**: a C++ compiler, `make`, `unzip`, `zip`, `jq` and `zstd`; the manual lists the full Ubuntu and Arch
  package sets for building Rack itself.

## Make targets (from `plugin.mk`)

```bash
export RACK_DIR=/path/to/Rack-SDK
make dep        # build dependencies declared by the plugin's Makefile (most plugins have none)
make -j4        # build plugin.dylib / plugin.so / plugin.dll
make dist       # dist/<slug>-<version>-<os>-<cpu>.vcvplugin (a zstd tar of dist/<slug>/)
make install    # make dist, then copy the package into $(RACK_USER_DIR)/plugins-<os>-<cpu>/
make clean      # remove build/, the library and dist/
```

`install` depends on `dist`, which depends on `all`, and none of them on `clean` or `dep`: run `make dep` first
when the Makefile lists `DEPS`. On macOS `dist` signs the packaged library ad hoc by default (`CODESIGN ?=
codesign -f -s -` in `plugin.mk`); set `CODESIGN` to sign with another identity. Ad-hoc signing is not
notarization. Checked with the sampler example: `make dep` with no `DEPS` does nothing; `make install` after
touching a source compiled it, deleted `dist/`, signed ad hoc and copied the package. The SDK compiles with `-O3 -funsafe-math-optimizations` and
`-std=c++11`; a project that needs a newer standard appends `CXXFLAGS += -std=c++17` after the
`include $(RACK_DIR)/plugin.mk` line (the last `-std` wins). `DISTRIBUTABLES += res` (plus presets, licences and so
on) lists what `dist` copies besides the library. On macOS `dist` rewrites the packaged library's `libRack.dylib`
reference to `/tmp/Rack2/libRack.dylib`. The SDK's own `libRack.dylib` has a bare install name, so a test
executable linked against it runs with `DYLD_LIBRARY_PATH=$RACK_DIR` (`LD_LIBRARY_PATH` on Linux).

## Where plugins live

| OS | Default `RACK_USER_DIR` (in `plugin.mk`) | Plugin folder |
|---|---|---|
| Linux | `$XDG_DATA_HOME/Rack2`, default `~/.local/share/Rack2` | `plugins-lin-x64` |
| macOS | `~/Library/Application Support/Rack2` | `plugins-mac-x64` or `plugins-mac-arm64` |
| Windows | `%LOCALAPPDATA%/Rack2` | `plugins-win-x64` |

At startup Rack extracts every `.vcvplugin` in its plugin folder, deletes the package, and loads the folder.
Rack before 2.4.0 used a plain `plugins` folder; on x64, later versions rename it at startup. Development mode
(below) still uses plain `plugins`.

## Smoke test in a disposable profile

Do not install into the user's real Rack folder unless they ask. `RACK_USER_DIR` redirects `make install`;
Rack's `-u` redirects Rack itself (settings, autosave, log and plugins), so the user's own patches and plugins are
untouched.

```bash
PROFILE=$(mktemp -d)
RACK_USER_DIR="$PROFILE" make install
RACK="/Applications/VCV Rack 2 Pro.app/Contents/MacOS/Rack"      # or VCV Rack 2 Free.app; Rack.exe on Windows
"$RACK" -u "$PROFILE"                                            # interactive: add the modules, then quit
grep -n "Loaded plugin\|Creating module\|error\|warn" "$PROFILE/log.txt"
```

Unattended: `-h` (headless) runs without a window and waits for a line on stdin, so piping a delay gives the engine a
few seconds. Pass a patch that places your modules; a plain JSON file loads as a legacy patch:

```json
{"version": "2.6.6",
 "modules": [{"id": 1, "plugin": "<slug>", "model": "<module slug>", "version": "2.0.0", "params": [], "pos": [0, 0]}],
 "cables": []}
```

```bash
sleep 3 | "$RACK" -u "$PROFILE" -h smoke.vcv
```

Rack is the last command of the pipeline, so its exit status is the pipeline's, and a script that ends with this line
exits with it. Anything added after it must check `$?` first. A crash can come after a clean log, so the exit status
counts as much as the log. The skill's `harness/smoke.sh` passes only when Rack exits 0, `log.txt` has
`Loaded plugin <slug> <version>` for both of its plugins and one `Creating module` line per module in the patch, and
no line in the log is a warning or an error. It does not check the `Creating module widget` lines: read those
separately when the widgets matter. Adding saved `"data"` with wrong types to a module's entry checks that
`dataFromJson` survives bad input in the real host. This proves the package loads and constructs on this OS and CPU
only; it does not exercise other platforms or audio quality.

Other Rack options: `-d` development mode (user folder = system folder, plugins loaded from `plugins/`), `-a` safe
mode (loads nothing from the plugin folder), `-s DIR` system folder, `-t ZOOM` screenshot every module, `-v` version. Rack also
reads a `RACK_USER_DIR` environment variable; `-u` takes precedence.
