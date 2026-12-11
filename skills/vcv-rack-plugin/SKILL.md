---
name: vcv-rack-plugin
description: Build, test and package VCV Rack 2 plugins in C++. Takes an existing Rack project to a verified local build (layout detection, Rack SDK build, host-free tests, disposable-profile install and log check), then covers DSP (1 V/oct pitch, MinBLEP, biquad bounds, block latency), engine-thread rules (polyphony, expanders, background loading, JSON state, reset and sample-rate events), panels and components, cross-builds with rack-plugin-toolchain, CI and releases, and VCV Library submission. Use whenever the user mentions VCV Rack, Rack plugins or modules, or works in a codebase with plugin.json, a Makefile that includes plugin.mk, or Module and ModuleWidget structs, even if they only say "make a module".
---

# VCV Rack plugin development

A Rack plugin is a shared library (`plugin.dylib`, `plugin.so` or `plugin.dll`) plus `plugin.json` and `res/`, built
against the Rack SDK's `plugin.mk`. Each module pairs a `Module` (engine thread: state and `process()`, once per
sample) with a `ModuleWidget` (UI thread: panel and controls), registered with `createModel<>()`.

Everything here was checked against Rack SDK 2.6.6 (Rack `v2.6.6`, commit `061ccf63`): the example modules build
with the SDK's own `plugin.mk` flags (`-std=c++11`) and their timing, pitch, state, threading and polyphony
behaviour runs in focused tests; the shorter snippets are compiled against the headers. The code lives in
[`harness/`](harness/README.md), where one command rebuilds and retests it and checks that the references still
match it. Before relying on an API name for another SDK version, check `$RACK_DIR/include`.

## Three entry points

| Task | Use | Reference |
|---|---|---|
| Local development, tests, native smoke test | The Rack SDK for your platform, with `make` | [build-and-install.md](references/build-and-install.md) |
| Packages for Linux, Windows and macOS from one machine; cppcheck | `VCVRack/rack-plugin-toolchain` (native Linux or Docker) | [toolchain.md](references/toolchain.md) |
| Shortwav Labs project scaffolding | `vcp`, optional; every step has an SDK equivalent | [vcp.md](references/vcp.md) |

## From an existing project to a verified build

### 1. Detect the layout before generating or registering anything

```bash
cat plugin.json | head -20                      # slug, version, modules[] slugs
grep -n "RACK_DIR\|plugin.mk\|SOURCES\|FLAGS" Makefile
ls src/plugin.hpp src/plugin.cpp plugin.hpp plugin.cpp 2>/dev/null
grep -rn "addModel\|extern Model" --include=*.cpp --include=*.hpp . | grep -v dep/
ls dep/Rack-SDK 2>/dev/null; git status --short
```

Follow what is there. The SDK scaffolder (`$RACK_DIR/helper.py createplugin`, interactive) generates
`src/plugin.hpp` and `src/plugin.cpp`; older projects may keep them at the root. A model is registered in three
places: the `extern Model* modelX;` declaration, `p->addModel(modelX);` in `init()`, and the `modules[]` entry in
`plugin.json`, whose `slug` must equal the string passed to `createModel`. Never rename a released plugin or module
slug, and never reorder or remove released param, input, output or light IDs: patches store them by number.

### 2. Build against the SDK

```bash
export RACK_DIR=/path/to/Rack-SDK               # e.g. Rack-SDK-2.6.6-mac-arm64, unzipped
make dep                                        # only if the Makefile lists DEPS (libraries built from source)
make -j4                                        # plugin.dylib / .so / .dll
make dist                                       # dist/<slug>-<version>-<os>-<cpu>.vcvplugin
```

`make dep` (from the SDK's `dep.mk`) builds the targets the project's Makefile lists in `DEPS`, such as a
bundled library compiled into `dep/`; `make` and `make dist` do not run it, and the toolchain and the VCV Library
build run it before `dist`. With no `DEPS` it does nothing.

Projects that vendor the SDK pass `RACK_DIR=dep/Rack-SDK`. Treat new compiler warnings as failures. On macOS the
SDK's `-mmacosx-version-min=10.9` makes current Xcode print "The selected platform is no longer supported by
libc++"; that one is expected.

### 3. Run the tests that need no Rack

Keep DSP in plain C++ headers and test it with an ordinary executable; test `Module` subclasses by linking the
SDK's `libRack` with no window or engine. See [testing.md](references/testing.md). A test runner must exit
nonzero when any test fails.

### 4. Install into a disposable profile and launch it

```bash
PROFILE=$(mktemp -d)
RACK_USER_DIR="$PROFILE" make install           # copies the package to $PROFILE/plugins-<os>-<cpu>/
"/Applications/VCV Rack 2 Pro.app/Contents/MacOS/Rack" -u "$PROFILE"   # or ...Free.app; -h for headless
```

`make install` runs `dist`, which runs `all`: it compiles what changed, deletes `dist/` and packages again, then
copies the package into the user folder. It never runs `clean`, and it does not run `dep`. On macOS, `dist` signs
the packaged library ad hoc (`codesign -f -s -`) unless `CODESIGN` is set otherwise. Never install into the
user's real Rack folder without asking. Rack extracts the package at startup and deletes the `.vcvplugin`. For an
unattended check, run headless with a patch that places the modules: `sleep 3 | Rack -u "$PROFILE" -h patch.vcv`
exits when stdin closes (details in [build-and-install.md](references/build-and-install.md)).

### 5. Read the log

```bash
grep -n "<slug>\|error\|warn" "$PROFILE/log.txt"
```

Expect `Loaded plugin <slug> <version>` and one `Creating module` line per module in the patch, with no errors.

The build is verified when: it compiles without new warnings, the host-free tests pass, and the package loads in a
disposable profile with a clean `log.txt`. Release packages for other platforms come from the toolchain or CI.

## Engine-thread rules

- `process()` must not allocate, lock, wait, do file I/O, join threads or destroy heavy objects. Load files on
  another thread and hand results over as in [realtime-patterns.md](references/realtime-patterns.md).
- Pitch is 1 V/oct around C4: `dsp::FREQ_C4 * std::exp2(semitones / 12.f + volts)`.
- Use the event callbacks: `onReset(const ResetEvent& e)` calling `Module::onReset(e)` (which resets params), and
  `onSampleRateChange(const SampleRateChangeEvent& e)` reading `e.sampleRate`. Rack also calls the latter when the
  module is added.
- Polyphony: the primary input sets the voice count, `std::max(1, inputs[X].getChannels())`; read other inputs with
  `getPolyVoltage(c)` (mono cables broadcast, missing channels read 0 V); call `outputs[Y].setChannels(n)`.
- Levels: audio ±5 V, CV 0 to 10 V or ±5 V, gates 10 V, triggers 10 V for 1 ms. Nominal level and clipping are
  separate decisions: do not clamp outputs to ±5 V; saturate only as a deliberate sound. Replace NaN or infinity
  with `std::isfinite(out) ? out : 0.f`.
- `dataFromJson()` must check each field's JSON type and range and keep the default when a field is missing or bad.

## References

| File | Contents |
|---|---|
| [build-and-install.md](references/build-and-install.md) | SDK archives, make targets, plugin folders, `RACK_USER_DIR`, Rack's `-u`, headless smoke test |
| [toolchain.md](references/toolchain.md) | `rack-plugin-toolchain`: native and Docker targets, `plugin-build/`, cppcheck, what each check proves |
| [ci-cd.md](references/ci-cd.md) | GitHub Actions: four SDK archives, PR artifacts, tag releases, VCV Library submission |
| [vcp.md](references/vcp.md) | What the optional `vcp` CLI runs, and the SDK command for each step |
| [module-template.md](references/module-template.md) | A complete module: IDs, `configParam`, events, validated JSON, `mm2px` widget, registration |
| [dsp-patterns.md](references/dsp-patterns.md) | Oscillator and MinBLEP, biquad bounds, block processing and latency, envelopes, triggers, levels |
| [realtime-patterns.md](references/realtime-patterns.md) | Thread rules and data races, background loading, UI snapshots, expander messages, polyphony |
| [rack-sdk-api.md](references/rack-sdk-api.md) | Verified `Module`, `Port`, `dsp`, `simd`, `math` and event API |
| [component-library.md](references/component-library.md) | Knobs, ports, switches, buttons, lights that exist in the SDK |
| [panel-design.md](references/panel-design.md) | SVG panels, the `createmodule` components layer, `mm2px`, themes, custom drawing |
| [manifest-reference.md](references/manifest-reference.md) | `plugin.json` fields and tags |
| [testing.md](references/testing.md) | Host-free DSP tests, module tests against `libRack`, golden vectors, benchmarks |
| [examples.md](references/examples.md) | Pinned open-source plugins by engineering problem, and how to record reuse |
| [harness/README.md](harness/README.md) | The buildable code behind the references, its tests, and how to rerun them |
