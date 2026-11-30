# agent-skills

AI coding agent skills for audio development workflows.

## Installation

```bash
npx skills add shortwavlabs/agent-skills
```

## Validation

```bash
python3 scripts/validate_skills.py
```

Runs every skill script's `--self-test` (normally and under `python -O`), checks every relative Markdown link and anchor, validates SKILL.md frontmatter (including that each `description` is a one-line YAML scalar that parses as the complete intended string; `python3 scripts/validate_skills.py --self-test` runs the parser's fixtures) and `agents/openai.yaml`, and scans for leaked absolute user paths and embedded vendor model text. It applies the link and leak checks to the design documents in [`rfcs/`](rfcs/) and the shared operational sources in [`operational/`](operational/) too, rejects any new relative link from one skill into another ([`scripts/cross-skill-links.json`](scripts/cross-skill-links.json) lists the existing ones, and that list only shrinks), checks that generated copies of `operational/` sources are in sync (`scripts/operational_sync.py`, read-only by default) and that the example records are valid (`scripts/operational_records.py`). Standard library only; exits non-zero on any problem. The same command runs in GitHub Actions ([`.github/workflows/validate-skills.yml`](.github/workflows/validate-skills.yml)) on every pull request and on pushes to `main`.

## Design proposals

- [RFC 0001: Operational Skills](rfcs/0001-agent-operations/README.md) (revision 28): the operational family below. Phases 1 to 3a are complete, 3b is omitted; Phase 4's increments are merged and one correction is in review ([acceptance and platforms](rfcs/0001-agent-operations/11-phase-4-exit.md)). Nothing is adopted globally or by a product.
- [RFC 0002: Composable Workflows](rfcs/0002-composable-workflows/README.md): requirements recorded, including the release workflows and a pilot; not designed.

## Operational Skills

Cooperative rules and tools for coding agents that share checkouts. Each owns its decisions and points to the others; a record in one is never authority in another. They see what uses them, and confine nothing.

| Skill | Owns |
|---|---|
| [development-coordination](skills/development-coordination/SKILL.md) | Claims and activity in a checkout |
| [agent-handoff](skills/agent-handoff/SKILL.md) | Handing work over, checking authorizations at resume |
| [instruction-governance](skills/instruction-governance/SKILL.md) | Canonical instructions, trust policy |
| [research-provenance](skills/research-provenance/SKILL.md) | Sources, runs, findings, retirement |
| [resource-budgeting](skills/resource-budgeting/SKILL.md) | Limits, reservations, monitoring, shared accounting, scratch |
| [release-governance](skills/release-governance/SKILL.md) | Candidates, decisions, publication |
| [workspace-housekeeping](skills/workspace-housekeeping/SKILL.md) | Discovery, classes, reuse, preservation, every deletion |

Platforms: macOS (local) and Linux (hosted CI; scratch removal not qualified there); **Windows is unsupported.** This says nothing about audio plug-ins.

## Skills

### plugdata-patch

Generate Pure Data / plugdata audio patches (`.pd` files) programmatically. The skill understands the full `.pd` text format, 1,653+ objects across 8 libraries, compilation targets, and Lua scripting — enabling AI agents to create synthesizers, effects, MIDI processors, and DSP patches from natural language descriptions.

**Triggers on:** building synths, audio effects, MIDI patches, Pure Data/plugdata patches, `.pd` file generation, visual audio programming.

#### Structure

```
skills/plugdata-patch/
├── SKILL.md                    Main skill instructions & patch generation workflow
└── references/
    ├── pd-format.md            .pd file format specification
    ├── objects.md              Object catalog (1,653 objects, 8 libraries)
    ├── else.md                 ELSE library (595 objects) — oscillators, effects, modules
    ├── cyclone.md              Cyclone library (206 objects) — Max/MSP compatibility
    ├── hvcc.md                 Heavy compiler — targets, constraints, parameter annotations
    └── pd-lua.md               pd-lua API — custom objects in Lua
```

#### What it covers

| Area | Details |
|------|---------|
| **Patch format** | Complete `.pd` syntax: canvas, objects, connections, subpatches, arrays, GUI |
| **ELSE library** | 595 objects — bandlimited oscillators, 9 reverbs, 20 M.E.R.D.A. modules, MIDI, tuning, multichannel |
| **Cyclone library** | 206 objects — Max/MSP clones, `zl` polymode, non-alphanumeric operators |
| **hvcc compilation** | Vanilla + heavylib subset (~323 objects), `@hv_param` annotations, Daisy/DPF/C++ targets |
| **pd-lua scripting** | Custom objects in Lua: inlets/outlets, DSP, clocks, receivers, arrays, GUI graphics |
| **DAW integration** | `param`, `playhead`, `plugin_latency`, `adc~`/`dac~` patterns for 7 DAWs |

#### Source documentation

- [plugdata docs](https://plugdata.org/docs/) (`docs/plugdata/`)
- [ELSE library](https://github.com/porres/pd-else) by Alexandre Torres Porres
- [Cyclone library](https://github.com/porres/pd-cyclone) by Krzysztof Czaja, maintained by Porres
- [Heavy/hvcc compiler](https://wasted-audio.github.io/hvcc/) by Wasted Audio
- [pd-lua](https://agraef.github.io/pd-lua/tutorial/pd-lua-intro.html) by Albert Graf

### vcv-rack-plugin

Build VCV Rack v2 plugins and modules in C++. Covers the full development workflow from scaffolding to cross-platform release, with DSP patterns, widget construction, and Rack SDK API guidance tailored for AI coding agents.

**Triggers on:** VCV Rack, Rack plugins/modules, eurorack simulation, modular synthesizer plugins, `plugin.hpp`/`plugin.json` files, `plugin.mk` build system.

#### Structure

```
skills/vcv-rack-plugin/
├── SKILL.md                    Main skill instructions & module development workflow
└── references/
    ├── manifest-reference.md   plugin.json schema, fields, module tags
    ├── module-template.md      Copy-paste module templates with all features
    ├── dsp-patterns.md         DSP cookbook: oscillators, filters, envelopes, triggers
    ├── panel-design.md         SVG panel creation, component placement, dark theme
    ├── component-library.md    60+ built-in UI components (knobs, ports, switches)
    ├── testing.md              DSP unit testing: frameworks, mock strategies, coverage, benchmarks
    ├── ci-cd.md                GitHub Actions workflow for multi-platform builds
    └── rack-sdk-api.md         Key SDK API reference (engine, dsp, app, widget)
```

#### What it covers

| Area | Details |
|------|---------|
| **Module development** | Module/ModuleWidget pattern, process() DSP, config() API, enum IDs |
| **DSP patterns** | VCO, VCF, VCA, ADSR, delay, LFO, S&H, clock divider, mixer — with voltage conventions |
| **Panel design** | SVG specs (mm units, 128.5mm height), Inkscape workflow, component placeholder system |
| **Components** | 60+ built-in knobs, ports, switches, buttons, sliders, screws, lights |
| **Testing** | Custom test framework, Rack API mocking strategies, DSP test patterns, coverage, benchmarks |
| **Polyphony** | 16-channel support, per-voice engines, getPolyVoltage(), setChannels() |
| **Serialization** | JSON state persistence, dataToJson/dataFromJson, patch storage |
| **Build system** | Makefile + plugin.mk, Rack SDK, cross-compilation toolchain, Docker builds |
| **CI/CD** | GitHub Actions for lin-x64, win-x64, mac-x64, mac-arm64 with automated releases |
| **SDK utilities** | clamp(), rescale(), SchmittTrigger, PulseGenerator, BiquadFilter, and more |

#### Source documentation

- [VCV Rack Manual](https://vcvrack.com/manual/) (`docs/vcv/`)
- [Rack SDK](https://vcvrack.com/manual/PluginDevelopmentTutorial) — API headers, build system
- [VCV Community — Development](https://community.vcvrack.com/c/development/8) — forum discussions
- [vc-plugins-cli](https://github.com/stephanepericat/vc-plugins-cli) — project scaffolding tool
- [rack-plugin-toolchain](https://github.com/stephanepericat/rack-plugin-toolchain) — cross-compilation build system

### juce-plugin

Build JUCE audio plugins (VST3, AU, AAX, LV2, Standalone) in C++ with CMake. Covers the full development workflow from project scaffolding to multi-format builds — AudioProcessor lifecycle, parameter management with APVTS, DSP module chains, custom editor GUIs, WebView UIs with web technologies (React, Vue, Svelte, Three.js) and semantic GLB controls, state serialization, real-time audio safety, and cross-platform CI/CD.

**Triggers on:** JUCE, audio plugins, VST plugins, AU plugins, audio effects, synthesizers, MIDI processors, AudioProcessor, AudioProcessorEditor, Projucer, `juce_add_plugin`, PluginProcessor.cpp, PluginEditor.cpp, porting to Windows/Linux, code signing, notarization, plugin release packaging, user preset libraries, Gumroad license keys, plugin activation, demo mode.

#### Structure

```
skills/juce-plugin/
├── SKILL.md                    Main skill instructions & plugin development workflow
├── scripts/
│   └── webview_gesture_check.cpp  JUCE 9.0.1 gesture teardown regression check
└── references/
    ├── plugin-lifecycle.md     AudioProcessor contract: overrides, bus configs, Synthesiser framework
    ├── parameter-management.md APVTS patterns: parameter layout, attachments, state, groups, AU parameter order and version hints, factory programs
    ├── dsp-patterns.md         DSP cookbook: ProcessorChain, filters, oscillators, wavetable synthesis, delay, distortion
    ├── ui-patterns.md          Editor patterns: layout, custom widgets, LookAndFeel, meters, FFT spectrum analyser
    ├── webview-ui.md           JUCE 9 WebView2, offline resources, relays, frontend integration
    ├── threejs-webview-ui.md   Interactive guitar-gear GLBs, physical controls, APVTS, idle rendering
    ├── webview-gpu-memory-and-context-recovery.md  WebKit footprint measurement, releasing upload-only CPU copies, guarded-reload context recovery
    ├── audio-thread-safety.md  Real-time safety: processBlock rules, lock-free patterns, debugging
    ├── host-automation-and-editor-sync.md  Host automation on the audio thread, stock-attachment hazard, polled attachments, allocation gate
    ├── cmake-reference.md      Full CMake API: juce_add_plugin, SDK paths, CI/CD, platform specifics
    ├── production-plugin-practices.md  Product plugin practices: validation, assets, state restore, notices, JUCE licence type
    ├── user-presets.md         User preset files: per-platform folders, safe writes, validation, Trash, modified mark, WebKit select, tests
    ├── performance-investigation.md    CPU attribution, headless vs live callback, matrix, tooling, equivalence classes, gates, report
    ├── platform-builds.md      macOS vs Windows vs Linux: MSVC fixes, WebView2/WebKitGTK, glibc baseline, headless tests, x86 float differences, CI jobs and evidence
    ├── signing-and-notarization.md  macOS Developer ID, notarized .pkg, Windows Artifact Signing via GitHub OIDC, second-product reuse and install checks
    └── gumroad-licensing.md    Gumroad license keys: entitlement table, activation accounting, license-file protocol, shutdown, demo mode, WebView activation
```

#### What it covers

| Area | Details |
|------|---------|
| **Plugin development** | AudioProcessor/AudioProcessorEditor pattern, processBlock(), CMake project setup |
| **Parameter management** | APVTS: ParameterLayout, SliderAttachment, raw pointers, ParameterReferences struct; AU parameter-list order, version hints and the regression check that keeps Logic automation across releases; factory programs that survive project restore (stable numbers, a derived `getCurrentProgram`, the VST3 Program parameter) |
| **DSP module** | ProcessorChain, IIR/FIR/SVF filters, Oscillator, WaveShaper, Convolution, DelayLine, LadderFilter, wavetable synthesis, LFO at control rate, two-level chain architecture |
| **Editor/GUI** | Component layout (FlexBox, Grid), custom widgets, LookAndFeel, meters, FFT spectrum analyser, binary data |
| **WebView UIs (JUCE 9)** | Pinned compatibility guidance, WebView2, offline resources/CSP, relay lifetime, tested gesture cleanup, explicit dev mode |
| **Interactive 3D gear** | Blender → GLB → Three.js → WebView; physical controls, APVTS authority, accessibility, state-space checks, render-on-demand |
| **State serialization** | XML state save/load, non-parameter state via ValueTree children |
| **User presets** | A preset library on disk shared by every instance: per-platform folders, versioned files validated before applying, names valid on every system and compared case-insensitively, safe writes, the Trash, the modified mark across host threads, the WebKit `<select>` hazard, a test list |
| **Audio thread safety** | No-allocation rules, lock-free patterns, denormal prevention, debugging; host automation reaching listeners on the audio thread, the stock-attachment message-queue hazard (editor open), polled editor attachments, the allocation gate with AU automation delivered from the audio callback |
| **Synths** | Synthesiser/SynthesiserVoice/SynthesiserSound framework, polyphonic MIDI, gain ramping |
| **AudioProcessorGraph** | Processor chaining, graph nodes, dynamic rebuild, node bypass |
| **Build system** | CMake: juce_add_plugin, SDK paths, binary data, cross-platform, GitHub Actions CI/CD |
| **Plugin formats** | VST3, AU, AUv3, AAX, LV2, Standalone — format-specific categories and properties |
| **Production practices** | Separate plugin/test/measurement builds, asset/model loading, state restore, oversampled circuit-model plugins (rate policy, integer latency, bypass parameter, model revision), host validation, release gates, third-party notices and the JUCE licence type |
| **Platform builds** | What changes on Windows and Linux: per-platform formats and bundle layouts, MSVC portability fixes, WebView2 and WebKitGTK runtime behaviour, glibc baseline containers, headless editor tests, Intel-only snap-to-zero and other cross-CPU float differences, CI jobs, CI evidence and artifact identity checks, GitHub Actions behaviour |
| **Signing and notarization** | macOS Developer ID signing, notarized and stapled `.pkg` with installer choices and Dark Mode branding; Windows Microsoft Artifact Signing with GitHub OIDC (identity validation, certificate profile, federated credential, verification); secrets on the GitHub Free plan; a second product on the same identities, rehearsal without credentials and install checks (implemented but not yet fully qualified) |
| **Licensing (Gumroad)** | Selling with per-sale license keys: product set-up with the Gumroad MCP server, an entitlement decision table (refunds, chargebacks, memberships, imported customers), activation accounting with a non-incrementing preflight, a revision-checked license file shared across host processes, cancellation and shutdown without force-killing threads, HTTPS on all platforms (lazy libcurl on Linux), realtime demo dropouts, the WebView activation dialog, a test matrix and support procedures |
| **Performance investigation** | Where a plugin's CPU goes and how to prove a fix: attribution before optimization, headless versus live-callback measurement, equivalence classes, performance gates, and a report that keeps rejected candidates |

#### Source documentation

- [JUCE Framework](https://juce.com/) — C++ audio plugin framework by Raw Material Software
- [JUCE CMake API](https://github.com/juce-framework/JUCE/blob/master/docs/CMake%20API.md) — build system reference
- [JUCE Examples](https://github.com/juce-framework/JUCE/tree/master/examples) — official plugin and DSP examples
- [JUCE Development Forum](https://forum.juce.com/c/development/21) — community Q&A and best practices
- [JUCE Tutorials](https://juce.com/learn/tutorials/) — official tutorials on plugins, DSP, synth, MIDI, GUI, and more
- [Gumroad API: Licenses](https://gumroad.com/api#licenses) — license key verify endpoint used by the licensing reference
- [Pamplejuce](https://github.com/sudara/pamplejuce) — community CMake template for production plugins

### Interactive guitar-gear asset skills

Use these existing skills together for Blender-authored amps, pedals and rack gear. Keep the accepted master intact, validate the semantic GLB in a browser, then embed the same frontend in JUCE. The [16-phase integration workflow](skills/juce-plugin/references/threejs-webview-ui.md#implementation-sequence) connects the responsibilities below without duplicating their detailed instructions.

| Skill | Responsibility | Runtime reference |
|---|---|---|
| [guitar-gear-modeling](skills/guitar-gear-modeling/SKILL.md) | Real dimensions, reusable construction; runtime collections, semantic nodes, pivots and hit proxies | [Runtime export](skills/guitar-gear-modeling/references/runtime-export.md), [reproducible derivatives and geometry fidelity](skills/guitar-gear-modeling/references/runtime-derivative-and-geometry-fidelity.md) |
| [guitar-gear-materials](skills/guitar-gear-materials/SKILL.md) | Material identity and graphics; glTF-safe PBR baking, cloth and texture budgets from texel versus screen density | [Runtime PBR](skills/guitar-gear-materials/references/runtime-pbr.md), [wear, metals and LEDs](skills/guitar-gear-materials/references/runtime-wear-metal-and-led.md) |
| [guitar-gear-qa](skills/guitar-gear-qa/SKILL.md) | Blender audits; GLB/WebGL parity, runtime metrics, host acceptance and accept/reject studies for performance candidates that can change the picture | [Runtime QA/report](skills/guitar-gear-qa/references/runtime-qa.md), [visual oracle](skills/guitar-gear-qa/references/visual-oracle.md) |
| [guitar-product-render](skills/guitar-product-render/SKILL.md) | Product photography; runtime camera presets, framing and lighting intent | [Runtime presentation](skills/guitar-product-render/references/runtime-presentation.md), [lighting and probes](skills/guitar-product-render/references/runtime-lighting-and-probes.md) |
| [juce-plugin](skills/juce-plugin/SKILL.md) | Three.js bindings, offline WebView2, APVTS/gestures, physical switch/jack semantics and instance performance | [Three.js/WebView UI](skills/juce-plugin/references/threejs-webview-ui.md) |

**Triggers on:** exporting Blender guitar gear for an interactive plugin, semantic GLB controls, Three.js amp/pedal editors, runtime PBR/camera parity, JUCE WebView integration and validation.

#### Implementation and validation references

- [Project layout](skills/juce-plugin/references/threejs-webview-ui.md#minimal-project-layout) connects the Blender derivative, frontend assets and JUCE BinaryData.
- [Independent validation manifest](skills/guitar-gear-modeling/references/runtime-export.md#validation-manifest-example) specifies semantic nodes, unique names, hit targets and choice indices. The runtime camera file is separate from the QA-only `expected_camera_presets` snapshot.
- [Runtime QA](skills/guitar-gear-qa/references/runtime-qa.md) distinguishes static asset totals from frame metrics and covers legal state combinations, automation, restoration, accessibility, instance profiling and matched visual evidence for performance candidates.
- [Performance investigation](skills/juce-plugin/references/performance-investigation.md) attributes cost between DSP and editor before anything is optimized.
- [WebView compatibility and packaging](skills/juce-plugin/references/webview-ui.md) covers version checks, offline resources, production CSP and resource-copy costs.
- [Real-time-safe relay attachments](skills/juce-plugin/references/webview-ui.md#real-time-safe-relay-attachments) replace JUCE's web attachments in products (they post from the audio thread under host automation); the same reference covers the [macOS WKWebView teardown](skills/juce-plugin/references/webview-ui.md#wkwebview-teardown-on-macos-juce-903) and [windowed lifecycle testing](skills/juce-plugin/references/webview-ui.md#windowed-lifecycle-and-visible-window-testing).
- Portable asset tools, which need nothing from the case-study projects:
  - [`wear_library.py`](skills/guitar-gear-materials/scripts/wear_library.py), [`material_inspect.py`](skills/guitar-gear-materials/scripts/material_inspect.py) and [`pbr_bake.py`](skills/guitar-gear-materials/scripts/pbr_bake.py), run in Blender;
  - [`normal_audit.py`](skills/guitar-gear-modeling/scripts/normal_audit.py), [`glb_validate.py`](skills/guitar-gear-modeling/scripts/glb_validate.py) and [`image_compare.py`](skills/guitar-gear-qa/scripts/image_compare.py), in standard-library Python.
  - Each runs `--self-test`; the Blender tools also run `--blender-test`.
- [Native gesture regression check](skills/juce-plugin/scripts/webview_gesture_check.cpp) covers normal completion, cancellation-equivalent completion, active teardown and idle teardown. Its guard is a JUCE 9.0.1-specific workaround; see [build instructions and scope](skills/juce-plugin/references/webview-ui.md#gesture-cleanup-on-editor-destruction) before adapting it to another version.

Native gesture checks complement actual WebView keyboard, screen-reader and host testing; source verification alone is not a runtime test result.

### guitar-dsp

Design, implement, debug, train, and validate guitar amp/effects DSP systems. Covers realtime guitar plugin architecture, C++/JUCE DSP block modeling, nonlinear waveshaping, aliasing/oversampling, tone stacks, diode/fuzz circuits, tube-stage approximations, speaker cabinet dynamics, RTNeural/neural amp modeling, capture and export workflows, cabinet IRs, pedal chains, validation, and release checks.

**Triggers on:** guitar amp modelers, pedal emulations, neural audio model training/export, RTNeural loaders, cabinet simulators, tone stacks, diode clippers, fuzz circuits, tube stages, speaker dynamics, C++/JUCE guitar DSP blocks, measurement harnesses, guitar plugin latency/CPU/aliasing/tone quality, neural modeling math, ESR/ASR/loss theory.

#### Structure

```
skills/guitar-dsp/
├── SKILL.md                         Main workflow and reference routing
├── scripts/
│   ├── alias_probe_report.py         Harmonic/non-harmonic energy from sine renders
│   ├── compare_audio_metrics.py      WAV alignment, polarity, residual, ESR, correlation metrics
│   ├── model_package_summary.py      RTNeural package/model summary and warnings
│   └── receptive_field.py            Conv1D receptive-field calculator
└── references/
    ├── aliasing-oversampling.md      Aliasing diagnosis, oversampling islands, ADAA, alias probes
    ├── cpp-juce-dsp-modeling.md      C++/JUCE block modeling lessons for guitar effects
    ├── diode-and-fuzz-circuits.md    Diode clipping, feedback solvers, fuzz bias/loading behavior
    ├── example-prompts.md            Realistic prompts for testing and demonstrating skill use
    ├── failure-diagnosis.md          Symptom-to-cause-to-check debugging matrix
    ├── guitar-signal-chain.md       Guitar chain, gain staging, mono/stereo policy, block tests
    ├── nonlinear-waveshaping.md      Transfer curves, dynamic shaping, gain staging, compensation
    ├── neural-modeling-workflow.md  Capture, alignment, training presets, export packages
    ├── neural-modeling-math.md      Causal TCN math, metrics, losses, ASR, runtime theory
    ├── rtneural-runtime.md          RTNeural loading, metadata, sample-rate and latency policy
    ├── runtime-code-patterns.md      C++ runtime patterns for snapshots, handoff, smoothing
    ├── speaker-cabinet-dynamics.md  Speaker compression, resonance, breakup, dynamic cabinet behavior
    ├── task-playbooks.md             Common guitar DSP workflows
    ├── tone-stack-modeling.md        Passive/active tone stacks, loading, smoothing, response tests
    ├── triode-and-tube-stage-approximation.md  Tube-like curves, memory, sag, power-stage behavior
    └── validation-and-release.md    Tests, benchmarks, plugin validation, DAW smoke gates
```

#### What it covers

| Area | Details |
|------|---------|
| **Signal chain** | Input trim, gate, compressor, drives, neural amp, tone stack, EQ, cabinet, modulation, delay, reverb, utility output |
| **C++/JUCE DSP modeling** | Parameter snapshots, smoothing, realtime-safe class shape, circuit-to-DSP translation, block tests, measurement fixtures |
| **Neural modeling** | Dry/target capture contracts, latency alignment, WaveNet-family preset selection, RTNeural export packages |
| **Math theory** | Causal finite-memory models, Conv1D receptive field, ESR/RMSE/correlation, checkpoint scoring, pre-emphasis/STFT losses, ASR, RTF |
| **Runtime integration** | Embedded factory models, user-loaded package folders, per-channel model state, metadata warnings, sample-rate policy |
| **Cabinet and effects** | IR loading, resampling, normalization policy, convolution latency, nonlinear pedal tests, automation safety |
| **Nonlinear DSP** | Waveshaping families, diode/fuzz circuits, tube-stage approximation, aliasing analysis, local oversampling islands, ADAA tradeoffs |
| **Tone and speaker modeling** | Passive/active tone stacks, insertion loss, speaker compression, resonance, breakup, dynamic cabinet behavior |
| **Diagnosis and validation** | Failure matrix, Python/native parity, native benchmarks, aliasing reports, DSP unit tests, measurement harnesses, auval/pluginval, DAW smoke |
| **Performance** | Guitar-specific cases (mono source on a stereo track, silence) and routing to `juce-plugin` for the investigation method and `circuit-to-dsp` for model shortcuts |

### Circuit modeling skills (SPICE → KiCad → realtime DSP → JUCE)

Two skills cover circuit-accurate modeling end to end, and a third adds what bucket-brigade delay circuits need. They route to the existing skills rather than duplicating them. Each area has exactly one owner:

| Area | Owner |
|------|-------|
| Simulator setup and netlist mechanics, model provenance and hashing, numerical convergence, statement-order stress, device-model qualification, KiCad ↔ SPICE parity, golden-data generation | [spice-circuit-modeling](skills/spice-circuit-modeling/SKILL.md) |
| Circuit reduction, state inventory, reduced op-amps, nonlinear solvers and table proofs, integrator/rate/oversampling evidence, exact reset, automation, validation-gate design, end-to-end playbook | [circuit-to-dsp](skills/circuit-to-dsp/SKILL.md) |
| Reference-circuit verification and comparing DSP against a circuit reference: claim-specific source hierarchy, result axes, measurement contract (digital ↔ volts calibration, electrical vs panel pot position), stage comparison, golden captures, drift, release integrity | [circuit-to-dsp](skills/circuit-to-dsp/SKILL.md) ([circuit-reference-validation.md](skills/circuit-to-dsp/references/circuit-reference-validation.md)) |
| Guitar-specific signal chain, drive and control feel, tone and product decisions (the digital ↔ volts calibration contract itself lives in circuit-reference-validation) | [guitar-dsp](skills/guitar-dsp/SKILL.md) |
| Bucket-brigade (BBD) delay circuits: clock-to-delay conventions, two-phase transfer semantics, variable-clock rendering, OUT1/OUT2 summing, emphasis/anti-alias/reconstruction filters and compander around the BBD, feedback loop gain, controlled regeneration, BBD-specific verification | [bbd-modeling](skills/bbd-modeling/SKILL.md) |
| Measurement methodology: spectra, windows, coherent tones, sub-sample phase ensembles, error metrics | [dsp-engineer](skills/dsp-engineer/SKILL.md) |
| Realtime filter and numerical building blocks | [dsp](skills/dsp/SKILL.md) |
| AudioProcessor/APVTS, lifecycle, latency/bypass APIs, CMake, formats, host validation | [juce-plugin](skills/juce-plugin/SKILL.md) |
| Making a validated circuit model cheaper without changing it: identical-channel sharing, interleaving independent channels (true stereo), settled-state hold, composing shortcuts, call boundaries and code generation, what forces re-validation | [circuit-to-dsp](skills/circuit-to-dsp/SKILL.md) ([model-performance.md](skills/circuit-to-dsp/references/model-performance.md)) |
| Plugin CPU investigation: audio-thread versus editor attribution, headless versus live-callback measurement, tooling, harness build parity and measurement noise, generated code as evidence, performance gates, reporting | [juce-plugin](skills/juce-plugin/SKILL.md) ([performance-investigation.md](skills/juce-plugin/references/performance-investigation.md)) |

### bbd-modeling

Bucket-brigade device circuit modeling and real-time DSP: model BBD chorus, flanger, vibrato, analog delay, double-tracking and filter-matrix circuits as validated real-time engines. Covers BBD operation and the conventions to fix before any delay equation, clock oscillators and CV laws, variable-clock rendering as transfer events, OUT1/OUT2 image cancellation, clock drive compliance, bias and headroom, which non-idealities are identifiable, the emphasis / anti-alias / reconstruction / compander chain, feedback loop gain, controlled regeneration and self-oscillation as a separate contract, mode transitions, real-time architecture and CPU, golden references and bit-identity gates. Includes a labelled case study with failed experiments.

**Triggers on:** BBD, bucket brigade, MN3007/MN3008/MN3009/MN3207, SAD1024, analog chorus, flanger, vibrato, analog delay emulation, Polychorus-style multi-mode pedals, clock-to-delay, NE570/compander around a delay, feedback regeneration or self-oscillation in a delay loop.

#### Structure

```
skills/bbd-modeling/
├── SKILL.md                         Scope, routing, principles, twelve-step workflow, reference map, common mistakes
└── references/
    ├── bbd-fundamentals.md          Operation, conventions, delay/sampling/bandwidth, OUT1/OUT2, clock drive, bias/headroom, non-idealities, datasheets
    ├── circuit-to-dsp-workflow.md   Fact classification, twelve steps, gate discipline, functional BBD reference
    ├── clock-and-modulation.md      Clock laws, LFO and control network, variable-clock rendering, internal rate, pitch, control grid, transitions
    ├── filtering-and-companding.md  Emphasis, anti-alias/reconstruction, discretization, NE570-family compander, calibration, program dependence
    ├── feedback-and-regeneration.md Classic vs enhanced contracts, loop gain, regeneration law, bounding, per-mode laws, onset/sustain/recovery, mode changes
    ├── realtime-implementation.md   Engine shape, CPU, allocation/locks, block size and rates, precision, low-rank pot updates, lifecycle, tail
    ├── verification-and-golden-references.md  Identity tiers, goldens, freezing, equivalence matrices, regeneration measurements, hosted = offline
    ├── analog-character-research.md Hiss, clock instability, component variation: evidence needed (research agenda)
    └── prismatica-case-study.md     Labelled case study: phases, decisions, failed experiments, evidence, limitations
```

**Relationship:** uses `spice-circuit-modeling` for the oracle and `circuit-to-dsp` for reduction, solvers and gate design; plug-in integration and host real-time hazards are `juce-plugin`'s.

### spice-circuit-modeling

Build, qualify and freeze trustworthy SPICE/ngspice circuit references ("oracles") and KiCad schematic simulations. Covers artifact roles and device-model labelling (exact manufacturer, substitute, datasheet-calibrated project model...), hash manifests with used-card hashing and licensing of external model files, numerical qualification (`.ic` vs `.nodeset`, iteration limits and stepping fallbacks, solver choice, per-metric timestep studies), statement-order stress with unique keyed permutations, operating-state assertions for bistable circuits, op-amp and diode model qualification (isolated and in-circuit), matching simulator device laws, KiCad netlist mapping, adapter subcircuits, structural and numerical parity with mutation self-tests, and golden fixtures for DSP tests.

**Triggers on:** SPICE, ngspice, `.cir`/`.lib`/`.subckt` decks, model cards, op-amp/diode/transistor model selection, convergence failures ("timestep too small", first-step failure), wrong operating points, results that change with statement order, KiCad schematic simulation or SPICE export, ERC vs netlist parity, pinning simulator/model versions, generating SPICE reference data for DSP tests.

#### Structure

```
skills/spice-circuit-modeling/
├── SKILL.md                         Principles, workflow, reference routing, scripts
├── scripts/
│   ├── spice_manifest.py            Hash-pin files (strict_file or used_cards policy), used .model/.subckt cards, simulator version, features, deck text; fail before simulating
│   ├── netlist_compare.py           Fail-closed structural equivalence of a derived netlist (e.g. KiCad export) vs the oracle, with mutation self-check
│   └── spice_order_stress.py        Unique keyed statement-order permutations with a logical-statement identity proof; failures and wrong states per engine
└── references/
    ├── oracle-provenance.md         Artifact roles, source priority, model labels, freeze rules, manifests, licensing, reproducibility gates
    ├── numerical-qualification.md   Analyses, initial conditions, solver/tolerance settings, convergence studies, order stress, bistable states
    ├── device-model-qualification.md  Candidate search, op-amp benches, in-circuit qualification, project-authored models, device laws
    ├── kicad-spice-parity.md        Direction of truth, mapping, adapters, structural validation, mutation tests, numerical parity, KiCad pitfalls
    └── golden-fixtures.md           Independent SPICE golden data: pipeline, stimulus/boundary design, metadata, determinism, tiers
```

All scripts are standard-library Python with `--self-test`.

**Relationship:** hands its frozen oracle and fixtures to `circuit-to-dsp`, whose circuit-reference validation owns evidence taxonomies and release integrity; uses `dsp-engineer` for measurement methodology.

### circuit-to-dsp

Turn a validated analog circuit reference into a bounded realtime DSP model and prove it matches. Covers the offline-oracle principle, choosing the realtime formulation (shapers, nodal/state-space, DK, WDF), partitioning by physics with measured simplifications, omission registers, authoritative state inventories (continuous states vs nonlinear dimension), shared-node coupling, reduced op-amps, exact DC reset, time-varying controls, monotone scalar solvers, lookup-table proofs, integrator comparison and internal-rate selection, oversampling-factor policy and production-filter measurement, error decomposition, phase ensembles, population-level gates, hard gates versus quality targets, reducing the cost of a validated model without changing it, and a 20-step SPICE → KiCad → C++ → JUCE playbook. Includes a clearly labelled case study.

**Triggers on:** virtual analog, circuit-accurate emulation of pedals, preamps, filters, compressors or synth circuits, SPICE-to-realtime translation, diode/transistor/op-amp stage solvers, Newton solver robustness, integrator choice (trapezoidal, BDF, TR-BDF2), oversampling for stiff circuits, exact reset/initial state, automation fidelity, SPICE-referenced regression gates, CPU cost of a circuit model that already passes its gates.

#### Structure

```
skills/circuit-to-dsp/
├── SKILL.md                         Principles, end-to-end playbook with owners, reference routing
└── references/
    ├── circuit-reference-validation.md  Reference verification, source hierarchy, result axes, measurement contracts, stage comparison, golden captures, release integrity
    ├── circuit-reduction.md         Formulation choice, physics partition, simplification tests, state inventory, reduced op-amps, reset, automation, envelope
    ├── nonlinear-solvers.md         KCL residuals, feedback clipping, monotone scalar solvers, solver memory, fuzzing, device laws, table proofs
    ├── integrators-and-rates.md     Integrator comparison, internal rate, oversampling policy, production filters, latency/bypass, coefficient cadence, performance
    ├── validation-gates.md          Error decomposition, stage isolation, hard gates vs targets, phase ensembles, population gates, tiers, criteria changes
    ├── model-performance.md         Cheaper without changing the model: contract, order of work, identical-channel sharing, independent-channel interleaving, settled-state hold, call boundaries, evidence
    └── case-study-sd1-overdrive.md  Labelled case study: decisions and surprises from an op-amp diode-clipper overdrive plugin
```

**Relationship:** consumes the oracle and fixtures from `spice-circuit-modeling`; owns the instrument-agnostic circuit-reference validation (moved here from `guitar-dsp`, which keeps a pointer and its guitar-specific decisions); defers measurement methodology to `dsp-engineer`, building blocks to `dsp`, and plugin integration and host validation to `juce-plugin`.

### dsp

Digital signal processing algorithms and techniques for real-time audio in C/C++. Covers filter design, audio effects, sound synthesis, spectral analysis, and DSP utilities — derived from the musicdsp.org community archive of practitioner-tested algorithms spanning two decades.

**Triggers on:** audio DSP, digital filters, biquad/Moog/SVF filter code, delay/reverb/compressor/distortion effects, oscillator/wavetable/noise synthesis, FFT/envelope detection, fast math approximations, denormal prevention, interpolation, dithering, any real-time audio processing task.

#### Structure

```
skills/dsp/
├── SKILL.md                    Main skill instructions & implementation principles
└── references/
    ├── filters.md              Filter design: biquad/RBJ, Moog ladder, SVF, FIR, crossover, DC block
    ├── effects.md              Effects: delay, reverb, dynamics, modulation, distortion, stereo
    ├── synthesis.md            Synthesis: oscillators, bandlimited waveforms, FM/PM, noise, envelopes
    ├── analysis.md             Analysis: FFT, DFT, Goertzel, envelope following, beat detection, LPC
    └── utilities.md            Utilities: fast math, interpolation, clipping, denormals, dithering, MIDI
```

#### What it covers

| Area | Details |
|------|---------|
| **Filter design** | RBJ/biquad cookbook (LP, HP, BP, notch, peaking, shelf), state variable (Dattorro, Chamberlin, double-sampled), Moog ladder (basic, nonlinear, RC-style), windowed-sinc FIR, Linkwitz-Riley crossover, DC blocker, formant filter, tilt EQ, parameter smoothing, all-pass |
| **Audio effects** | Static/feedback delay with cubic interpolation, reverb techniques (Schroeder to FDN), RMS compressor, lookahead limiter, 6-stage phaser, waveshapers (Bram de Jong, soft saturation, variable-hardness, gloubi-boulga, polynomial), decimator/bit-crusher, stereo width/rotation/enhancement, dynamic convolution, fold-back distortion |
| **Sound synthesis** | SVF/recurrence/Taylor/wavetable oscillators, bandlimited synthesis (sinc-train, additive mip-mapping, DSF BLIT, Tomisawa PWM), FM vs PM, noise (Gaussian Box-Muller, XOR-shift, pink auto-correlated), exponential/quadratic envelopes, Chebyshev waveshaping, MinBLEP generation, AM formantic synthesis, granular time-stretching, chaotic LFOs (Rossler/Lorenz) |
| **Spectral analysis** | DFT partial analysis, FFT overview, Walsh-Hadamard transform, Goertzel single-frequency detection, envelope detection (attack/release, RMS, peak), beat detection pipeline, LPC/Levinson-Durbin, binary-tree lookahead limiting, bit-reversed counting |
| **DSP utilities** | Fast exp/log/sin/sqrt approximations, IEEE 754 bit manipulation (abs/neg/sign/power/root), interpolation (linear, cubic, Hermite, spline), branchless clipping, denormal prevention (3 methods), triangular-PDF dithering with noise shaping, MIDI/frequency conversion, exponential parameter mapping, cycle-accurate benchmarking, lock-free FIFO |

#### Source documentation

- [musicdsp.org Archive](https://www.musicdsp.org/) — community-contributed DSP algorithms and code (2001-2012)

### dsp-engineer

Think DSP-inspired signal-processing engineering guide for C++ implementations. Covers concept-first DSP workflows: Signal/Wave/Spectrum modeling, spectra, spectrograms, harmonics, aliasing, noise, autocorrelation, DCT/DFT, convolution, LTI systems, modulation, sampling, interpolation, and C++ translations of Think DSP's Python/NumPy examples.

**Triggers on:** Think DSP, translating DSP examples from Python/NumPy to C++, signal analysis, spectral decomposition, FFT/DFT/DCT explanations, spectrograms, autocorrelation pitch estimation, convolution theorem, impulse responses, sampling theorem, aliasing, modulation, educational DSP prototypes.

#### Structure

```
skills/dsp-engineer/
├── SKILL.md                         Main skill workflow and reference routing
├── references/
│   ├── thinkdsp-concepts.md         Chapter-by-chapter concept map from Think DSP
│   ├── cpp-patterns.md              C++ translations of core Think DSP examples
│   └── engineering-checks.md        Validation, scaling, aliasing, and production checks
└── assets/
    └── thinkdsp.hpp                 Self-contained educational C++ DSP header
```

#### What it covers

| Area | Details |
|------|---------|
| **DSP mental model** | Signal/Wave/Spectrum/Spectrogram object model, unit-first workflow, sample rate and bin spacing discipline |
| **Spectral analysis** | DFT/IDFT conventions, one-sided real spectra, harmonic structure, phase, DC handling, spectrogram resolution |
| **C++ translations** | Sine/cosine synthesis, triangle/square/sawtooth waves, chirps, windows, direct DFT, DCT-IV, convolution, filters, noise, autocorrelation, AM, sampling |
| **Signal phenomena** | Leakage, aliasing, Nyquist/folding frequency, Gabor limit, pink/Brownian noise slopes, spectral differentiation/integration |
| **Systems view** | Convolution theorem, LTI systems, impulse responses, transfer functions, linear versus circular convolution |
| **Engineering validation** | Round-trip tests, amplitude scaling checks, alias fold tests, pitch-lag tests, coherent-tone and sub-sample-phase error measurement, FFT replacement guidance, real-time safety notes |

#### Source documentation

- Think DSP by Allen B. Downey, Green Tea Press — CC BY-NC-SA 4.0

### vult-dsp

Write DSP algorithms in the Vult language — a transcompiled language designed for high-performance audio signal processing. Vult compiles to plain C/C++ (or JavaScript/Lua) and excels at writing audio effects, synthesizers, and real-time DSP for VCV Rack plugins, Teensy/Arduino microcontrollers, PureData externals, and WebAudio. The language's unique `mem` variable and implicit function context system eliminates the boilerplate of manual state management in DSP code.

**Triggers on:** Vult, vultc, Vult DSP code generation, audio DSP for VCV Rack with Vult, embedded audio on Teensy/Arduino with Vult, fixed-point audio DSP, transcompiling DSP to C/C++, Vult filters/oscillators/envelopes/effects, `.vult` files.

#### Structure

```
skills/vult-dsp/
├── SKILL.md                    Main skill instructions & DSP development workflow
└── references/
    ├── language-reference.md   Complete syntax: types, mem variables, function context, tags, arrays
    ├── dsp-patterns.md         DSP cookbook: biquad, ladder, SVF filters, oscillators, ADSR, LFO, delay, saturation
    └── code-generation.md      Compilation, C/C++ output, integration patterns, fixed-point, polyphony
```

#### What it covers

| Area | Details |
|------|---------|
| **Language syntax** | Static typing with inference, `int`/`real`/`bool`/`unit`, explicit casting, `val`/`mem` variables |
| **Function context** | Implicit state via `mem`, named contexts for stereo/oversampling, `and` for shared state |
| **Filters** | Biquad (Direct Form 2), Audio EQ Cookbook lowpass, SVF (LP/HP/BP/notch), diode ladder (Euler/Heun) |
| **Oscillators** | Phase accumulator, saw, square, triangle, BLIT-based bandlimited |
| **Envelopes** | ADSR state machine with gate triggering, shape-selectable LFO with reset |
| **Effects** | Simple delay, feedback delay, soft saturation, decimator/bitcrusher |
| **Tags** | `@[init]` custom init, `@[table]` lookup tables, `@[wave]` WAV file embedding |
| **Oversampling** | 2x/4x patterns using named contexts, frequency scaling |
| **Pitch/frequency** | CV↔pitch↔frequency conversion, rate calculation with table optimizations |
| **Compilation** | `vultc` CLI: `-ccode`, `-jscode`, `-luacode`, `-real fixed`, `-template pd/teensy` |
| **Code generation** | C/C++ naming conventions, context types, return value access, runtime files |
| **Integration** | VCV Rack (RackPlayground), JUCE/audio plugins, Teensy Audio, Arduino, PureData, WebAudio |
| **Fixed-point** | q16.16 format, range/scaling strategies, mixed float/fixed, `fix16` type |
| **Polyphony** | Context struct arrays, voice sharing optimizations |

#### Source documentation

- [Vult Language Reference](https://github.com/vult-dsp/vult/wiki/Language-Reference) — official syntax guide
- [Vult Tutorials](https://vult-dsp.github.io/vult/tutorials/) — basics through advanced DSP
- [Vult Examples](https://github.com/vult-dsp/vult/tree/master/examples) — filters, oscillators, envelopes, effects, utilities
- [Vult Compiler (GitHub)](https://github.com/vult-dsp/vult) — compiler source and releases
- [VCV Rack Playground](https://github.com/vult-dsp/RackPlayground) — Vult + VCV Rack template

### faust-dsp

Write DSP algorithms in Faust — a functional, block-diagram programming language that compiles to optimized C/C++, WebAssembly, LLVM IR, Rust, and more. Covers the full Faust workflow from signal processing design to cross-platform deployment: VST/AU plugins, standalone JACK apps, PureData/Max externals, SuperCollider, Csound, WebAudio, iOS/Android, Bela, Teensy, ESP32, and JUCE integration. The skill covers Faust's five composition operators, standard libraries (30+ libraries with 500+ functions), UI primitives, MIDI/polyphony, and the complete compilation pipeline.

**Triggers on:** Faust, faust code, `.dsp` files, functional audio programming, block-diagram DSP, faust2xx scripts, compiling DSP to audio plugins, cross-platform audio from a single source, signal processing block diagrams, any real-time audio DSP task that could be expressed functionally.

#### Structure

```
skills/faust-dsp/
├── SKILL.md                    Main skill instructions & Faust development workflow
└── references/
    ├── dsp-patterns.md         DSP cookbook: oscillators, filters, delays, dynamics, modulation, distortion, reverb, synthesis, envelopes, analysis
    ├── libraries.md            Standard library reference: 30+ libraries (basics, maths, oscillators, filters, delays, reverbs, envelopes, compressors, etc.)
    └── compilation.md          Compiler options, faust2xx scripts, architecture files, plugin targets, code generation modes
```

#### What it covers

| Area | Details |
|------|---------|
| **Language syntax** | Five composition operators (parallel, sequential, split, merge, recursive), iterations (par/seq/sum/prod), pattern matching, lexical environments (`with`, `environment`, `letrec`), foreign functions |
| **Primitives** | Numbers, identity (`_`), cut (`!`), delay (`@`, `'`), tables (rdtable, rwtable), waveform, soundfile, route, select2/3, math.h equivalents |
| **Standard libraries** | 30+ libraries via stdfaust.lib: oscillators, filters, delays, reverbs, envelopes, compressors, noises, signals, analyzers, physical models, DX7, wavetable, ambisonics, and more |
| **DSP patterns** | Oscillators (sine, saw, square, wavetable), filters (one-pole, resonant, SVF, Moog, parametric EQ, Butterworth), delay/echo/comb, dynamics (compressor, limiter, gate), modulation (chorus, flanger, phaser, tremolo, vibrato), distortion (soft/hard clip, bitcrusher), reverb (Zita, Freeverb, Schroeder), synthesis (additive, FM, Karplus-Strong, subtractive, physical modeling), envelopes (AR, ADSR) |
| **User interface** | UI primitives (hslider, vslider, nentry, button, checkbox, groups, bargraphs), metadata for styling, parameter smoothing with `si.smoo` |
| **MIDI & polyphony** | MIDI CC/note/velocity/pitchwheel mapping, polyphonic voice allocation, `freq`/`gain`/`gate` standard params, shared `effect` line, sustain pedal |
| **Compilation** | `faust` CLI options, code generation modes (scalar, vector, OpenMP, scheduler), precision (single/double/quad/fixed-point) |
| **Targets** | VST2, AU, LV2, JACK, ALSA, CoreAudio, PureData, Max/MSP, SuperCollider, Csound, WebAudio/WASM, iOS, Android, Bela, Teensy, ESP32, Raspberry Pi, JUCE, Unity, Cmajor, JSFX, RNBO |
| **faust2xx scripts** | 30+ one-step compilation scripts: faust2faustvst, faust2au, faust2jaqt, faust2puredata, faust2supercollider, faust2android, faust2ios, faust2bela, faust2api, etc. |
| **Architecture files** | Audio driver + GUI bridges: ALSA, JACK, CoreAudio, VST, AU, LV2, WebAudio, Android, iOS, Bela; embedding via libfaust LLVM JIT |

#### Source documentation

- [Faust Documentation](https://faustdoc.grame.fr/) — official manual, syntax reference, compiler guide, tutorials
- [Faust Libraries](https://faustlibraries.grame.fr/) — complete library function reference (30+ libraries)
- [Faust GitHub](https://github.com/grame-cncm/faust) — compiler source, examples, architecture files
- [Faust Examples](https://faustdoc.grame.fr/examples/) — categorized examples (ambisonics, reverb, physical modeling, etc.)
- [Faust Wiki](https://github.com/grame-cncm/faust/wiki) — tutorials, platform-specific guides, workshops

### development-coordination

Coordinate cooperating coding agents that share one git checkout, without a daemon, database or service. The first
Operational Skills skill ([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 1b).
- **Claims:** a session-level checkout claim (or a narrower branch, paths or resource claim), acquired through a
  serialized advisory registry in `.agent-state/` (`fcntl.flock`, bounded retry, atomic publication); renewal,
  release, transfer to a successor and recovery after holder death under the same lock, with an audited history.
- **Ownership and lifetime:** holder identity by session, host, PID and process start time (PID reuse and reboots
  detected), validated as a session boundary without consulting process names; a token alone is never ownership; an
  expired claim is stale only when its holder is provably dead; an unverifiable holder is unknown.
- **Activity check:** working directories and open files of every readable process (a generated copy of
  `workspace-housekeeping`'s in-use check), other agents' claims, git operations in progress, uncommitted work;
  idle, busy or unknown, with partial visibility reported as unknown; passive interactive shells reported separately,
  with owner acceptance pinned to one process identity for reversible operations only.
- **Safe execution** of disruptive and destructive operations, and documented fallbacks for Windows, network
  filesystems and containers.

Claims bind cooperating agents only; the skill documents what git, the operating system and branch protection enforce
independently.

**Triggers on:** switching branches, committing, resetting, rebasing, cleaning or rebuilding in a shared checkout;
starting or stopping a shared dev server; pushing to someone else's branch; another agent's activity; a harness
offering an isolated worktree.

#### Structure

```
skills/development-coordination/
├── SKILL.md                    Principles, session workflow, scopes, enforcement, platforms, example
├── agents/openai.yaml
├── scripts/
│   ├── coordination.py         acquire, renew, release, transfer, accept, adopt, status, check, archive-stale;
│   │                           real-process self-test
│   ├── path_in_use.py          Generated copy of workspace-housekeeping's in-use check (do not edit)
│   └── process_identity.py     Generated copy of operational/process_identity.py (do not edit)
└── references/
    ├── operational-core.md     Generated copy of operational/core.md (do not edit)
    ├── protocol.md             Registry, claim record, holder identity, lifetime, ownership lifecycle, overlap rules
    ├── activity-check.md       What is inspected, verdicts, own-session exclusion, passive processes, blind spots
    └── procedures.md           Session lifecycle, handing over a claim, safe execution, busy checkouts, fallback
```

Behavioral scenarios and activation triggers: [`evals/development-coordination/`](evals/development-coordination/).

### agent-handoff

Hand unfinished coding work from one agent session to another and resume it safely. The second Operational Skills
skill ([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 1c).
- **The record:** a local, self-ignoring `.agent-state/handoffs/<branch>.md` with objective and scope, repository
  state, done and pending work with evidence labels, artifacts with digests, decisions and rejected approaches, tests,
  defects, running jobs (PID and start time), the claim and its transfer token, authorization references, budget and
  resume steps; a redacted PR summary draft for review.
- **Verified resumption:** the record is evidence, not authority. `handoff.py check` compares it with the repository
  (branch, HEAD, upstream, working tree, artifact digests, jobs, claim) and reports every difference; jobs are never
  restarted, duplicated or stopped, and expensive work with unchanged inputs is not repeated.
- **Runtime authorization verification:** a pure evaluator of standing authorizations for one structured operation
  (trusted repository, owner identity, host-recorded approval or merge of the exact content by the PR that introduced
  it, a pinned default-branch revision, revocation, change and reinstatement established by ancestry, expiry, listed
  actions, risk level and structured scope including spending limits), with a narrow GitHub facts adapter. Only `verified` grants authority; owners and
  trusted repositories come from the owner-installed trust policy (`instruction-governance`), and without one
  standing references report unknown. Verification is advisory: only the executor enforces.
- **Continuity** across compaction, interruption, outages, quota exhaustion, model and agent switches, restarts and
  long-running jobs; an extension point for lessons, skill defects and proposals.

**Triggers on:** ending a session with unfinished work, approaching the context limit, switching agent or model,
leaving a job running, blocking on an owner decision, resuming someone else's work.

#### Structure

```
skills/agent-handoff/
├── SKILL.md                      Principles, writing and resuming, authorization at resume, example
├── agents/openai.yaml
├── scripts/
│   ├── handoff.py                new, check, verify-auth, summary; self-test with real repositories and processes
│   ├── authorization.py          The portable runtime evaluator; self-test against the runtime fixtures
│   ├── github_facts.py           The narrow GitHub facts adapter (gh api, read-only, ancestry-based provenance)
│   ├── operational_records.py    Generated copy of scripts/operational_records.py (do not edit)
│   ├── process_identity.py       Generated copy of operational/process_identity.py (do not edit)
│   └── trust_policy.py           Generated copy of operational/trust_policy.py (do not edit)
└── references/
    ├── operational-core.md       Generated copy of operational/core.md (do not edit)
    ├── formats.json              Generated copy of operational/formats.json (do not edit)
    ├── authorization-runtime.json Generated copy of the runtime fixtures (do not edit)
    ├── record.md                 Location, format, fields, artifacts and jobs, claim transfer, what stays local
    ├── resume.md                 The eight resumption steps, reading check output, claims, jobs, qualification
    ├── authorization.md          The model, its conditions in order, actions, the GitHub adapter, the trusted policy
    └── continuity.md             Harness events, harnesses, long-running jobs, lessons and proposals
```

Behavioral scenarios and activation triggers: [`evals/agent-handoff/`](evals/agent-handoff/).

### instruction-governance

Keep coding agents' instructions consistent, portable and trustworthy across Claude Code, Codex, OpenCode and future
runtimes. The fourth Operational Skills skill ([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 1d).
- **Hierarchy:** system and harness constraints; owner instructions; verified standing authorizations; canonical
  policy; project guidance; third-party documentation; agent-generated records. Conflicts resolve by authority,
  scope and risk; nothing grants itself authority, and no agent amends its own permissions.
- **Trust policy:** owner identities by stable account ID, trusted repositories (with stable IDs where practical) and
  their authorizations files, installed by the owner as a root-owned file; fail-closed verification, with rollback,
  replacement and trust expansion refused until reviewed. A protected configuration, not an enforcement boundary.
- **Owner versus agent credentials:** agents prepare authority changes; the owner approves them with the owner's own
  account.
- **Instruction files:** one canonical set of instruction blocks, marked blocks in each runtime's file, read-only drift
  audits, exact-diff updates approved by digest, backups and rollback, verification of installed skills.

**Triggers on:** conflicting instructions, documents or skills claiming authority, changes to instruction files,
authorizations or the trust policy, adding an agent runtime, requests for an agent to approve its own permissions.

#### Structure

```
skills/instruction-governance/
├── SKILL.md                      Principles, trust policy, instruction files, composition, example
├── agents/openai.yaml
├── scripts/
│   ├── policy_audit.py           audit, diff, apply, rollback, block; self-test with fixture homes
│   └── trust_policy.py           Generated copy of operational/trust_policy.py (do not edit)
└── references/
    ├── operational-core.md       Generated copy of operational/core.md (do not edit)
    ├── instructions.md           Generated copy of operational/instructions.md: the canonical blocks (do not edit)
    ├── adapters.json             Each runtime's global instruction file and the blocks it carries
    ├── hierarchy.md              The seven levels, conflict resolution, what never counts as authority
    ├── trust-policy.md           Protection versus verification versus enforcement, format, bootstrap, limits
    ├── identity.md               Accounts versus people, who may approve authority changes
    ├── governance.md             Layers, harness conventions, markers, drift, updates, rollback, adoption
    └── workflow-integration.md   The RFC 0002 integration contract (requirements only)
```

Behavioral scenarios and activation triggers: [`evals/instruction-governance/`](evals/instruction-governance/).

### research-provenance

Keep research evidence trustworthy and reusable. The fifth Operational Skills skill
([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 2a).
- **Original sources:** schematics, datasheets, manuals, measurements and netlists, registered by digest with their
  origin and revision, and copied into a read-only, content-addressed store that the tool never commits.
- **Findings:** each with a class (measured, documented, inferred, hypothetical) kept apart from its evidence label;
  contradictions, limitations, negative results and rejected approaches stay in the record.
- **Run manifests** written before a run: purpose, source commit, inputs and configuration by digest, frozen criteria,
  estimate and cost (unknown stays unknown).
- **Qualification:** a clean, committed source, criteria frozen before the run, and evidence independent of what it
  qualifies.
- **Retention:** classes on outputs; `retire` records why an output is no longer kept, and never claims it is present.
- **Reuse:** `cite` walks a finding's lineage and re-checks every identity; earlier research reads as REPORTED.

**Triggers on:** collecting or relying on circuit evidence, disagreeing sources, runs whose result may be cited,
changes to acceptance criteria, failed experiments, citing or reusing results.

#### Structure

```
skills/research-provenance/
├── SKILL.md                      Principles, the tool, rules, composition
├── agents/openai.yaml
├── scripts/
│   ├── provenance.py             source add, finding add/update, run start/finish, retire, check, cite; self-test
│   └── operational_records.py    Generated copy of scripts/operational_records.py (do not edit)
└── references/
    ├── operational-core.md       Generated copy of operational/core.md (do not edit)
    ├── formats.json              Generated copy of operational/formats.json (do not edit)
    ├── authorization-runtime.json  Generated copy of the runtime fixtures (do not edit)
    ├── register.md               Sources, findings, class and label, contradictions, check, citing and reuse
    ├── runs.md                   Run manifests, purposes, qualification, independence, amendments, cost
    ├── methodology.md            What to keep, streaming, reuse, graders, retirement
    └── circuit-research.md       Worked examples from analog-circuit research
```

Behavioral scenarios and activation triggers: [`evals/research-provenance/`](evals/research-provenance/).

### resource-budgeting

Keep compute, storage, network, CI and inference spending visible and inside agreed budgets. The sixth Operational
Skills skill ([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 2b).
- **Budgets:** task limits per dimension, and one project storage budget shared by every branch and session of a
  checkout. Restrictions are free; relaxations, and work at the owner's thresholds, need the owner's words.
- **Live storage enforcement:** free space and growth watched while a command runs; its process group is stopped near a
  declared limit or when it can no longer be measured. Overshoot and the monitor's own cost are recorded. Not a quota.
- **Shared locations:** growth of a registered package store, cache or model folder is charged to a project by a fixed rule, apart from its size, unattributed growth and the unknown cause. No exclusion between checkouts.
- **Bounded scratch:** marked, run-owned, with its own temporary directory; eligibility kept apart from authorization;
  verified cleanup with the owner's words; `remediation-required` and owner suspensions.
- **A cumulative ledger** per task (by default, per branch), shared across operations and agent sessions, private and
  written atomically under a lock.
- **Measured and reported actuals:** elapsed and CPU time and disk growth of commands it runs (stopped at the hard
  wall-time limit); GitHub Actions spending estimated from job durations and a dated price list; inference spending as
  reported. Unknown stays unknown: the known sum is a lower bound.
- **Verdicts:** within, unknown, reassess (past 1.25 x the high estimate), needs-authorization, hard-stop,
  remediation-required, suspended.

**Triggers on:** long, paid or repeated compute, CI changes, paid API batches, large transfers, persistent storage
growth, jobs past their estimate, questions about what a task has cost.

#### Structure

```
skills/resource-budgeting/
├── SKILL.md                      Principles, the tool, verdicts, rules, composition
├── agents/openai.yaml
├── scripts/
│   ├── budget.py                 declare, check, run, record, settle, ingest, ci, status, project, workspace; self-test
│   ├── artifact_ops.py           Generated copy of workspace-housekeeping's artifact_ops.py (do not edit)
│   ├── path_in_use.py            Generated copy of workspace-housekeeping's path_in_use.py (do not edit)
│   ├── operational_records.py    Generated copy of scripts/operational_records.py (do not edit)
│   └── process_identity.py       Generated copy of operational/process_identity.py (do not edit)
└── references/
    ├── operational-core.md       Generated copy of operational/core.md (do not edit)
    ├── formats.json              Generated copy of operational/formats.json (do not edit)
    ├── authorization-runtime.json  Generated copy of the runtime fixtures (do not edit)
    ├── storage.md                Retrospective, accounting, project record, live enforcement, scratch, suspensions
    ├── ledger.md                 Files, dimensions, operations, verdicts, unknowns, declaring budgets, sessions
    └── measuring.md              Local commands, hard stops, GitHub Actions, inference, storage, jobs, estimates
```

Behavioral scenarios and activation triggers: [`evals/resource-budgeting/`](evals/resource-budgeting/).

### release-governance

Decide which exact bytes may be released, and publish only what the owner approved. The seventh Operational Skills skill
([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 3a).
- **Candidates:** development, audition and release-candidate builds; immutable manifests with digests, source, build and reproduction evidence. A release
  is the candidate's exact bytes; a rebuilt or re-signed file is a new candidate.
- **Gates:** pinned before results, including signing, notarization, installer and licensing evidence. A result belongs to the bytes it tested; failures stay.
- **Issues and waivers:** blockers are resolved with evidence or waived by the owner: one gate, one result, one candidate, until a date.
- **Publication:** the owner confirms each kind of step by a fixed line whose code covers the product, version, price, files, texts, images, destinations, and every decision and
  failure so far. Preparing, qualifying, reviewing or deciding never authorizes publishing.
- **Partial publication:** everything stops, across the checkout's releases at that address, until what is there is settled with evidence. Corrections are separate, confirmed plans.
- **Rollback and withdrawal:** confirmed every time, for a named target that is qualified now, unambiguous, and covered by the confirmation as it is.

```bash
python3 skills/release-governance/scripts/release.py check ops/releases/1.4.0-rc.2/release.json
python3 skills/release-governance/scripts/release.py review ops/releases/1.4.0-rc.2/plan.json
```

Advisory: it never builds, signs, uploads, publishes or withdraws, and it cannot verify a quotation. Behavioral scenarios and activation triggers:
[`evals/release-governance/`](evals/release-governance/).

### workspace-housekeeping

Keep a workspace of many projects recoverable and lean without blocking development or losing evidence. It owns retention, preservation, backups and every
deletion ([RFC 0001](rfcs/0001-agent-operations/README.md), Phase 4a).
- **Discover before creating:** a static, read-only inventory of explicitly given folders (no process, no network, no secret file, nothing written) and the rows that must be known equal now before something is reused. Its output is private by default.
- **Classes by evidence:** eight storage classes; a folder's name is a hint, and unknown never means disposable. Reproducible, re-obtainable and unique are kept apart.
- **Backups:** private, remotely verified git-bundle backups of unpublished work; an independent, restored and compared copy of what cannot be regenerated.
- **Never publish unreviewed work**, including through "preservation" pushes.
- **Preserved binaries:** whole-tree preservation (contents, permissions, symlinks) of approved, cited and released builds, with SHA-256 provenance.
- **Research evidence:** failed experiments that a decision cites stay; frozen evidence changes only by versioned amendment.
- **Destructive operations:** owner-approved deletion manifests, revalidated before execution against the filesystem and, with a tested in-use check,
  against the working directories and open files of every process. No blanket or automatic cleaning.
- **Builds:** one canonical build tree per justified configuration.
- **Checkouts:** no unauthorized worktrees or duplicate checkouts; worktrees are never force-removed.
- **macOS and audio projects:** APFS-aware recoverable space, Restic, audition builds, in their own reference.

Project-specific retention rules always take precedence. Eight ecosystem references, with dated sources. Not implemented yet: executable inventory queries, a machine-wide record.

**Triggers on:** creating an environment, toolchain, store or build tree; cleaning or pruning anything; removing worktrees, builds, caches, environments or research output; another clone or build tree; backing up work in
progress; citing a binary or research result; reporting disk usage. Scenarios and triggers: [`evals/workspace-housekeeping/`](evals/workspace-housekeeping/).

#### Structure

```
skills/workspace-housekeeping/
├── SKILL.md                    Principles, classes, workflow and pitfalls
├── agents/openai.yaml
├── scripts/
│   ├── path_in_use.py          Is any process using a path? Working directories and open files of every process,
│   │                           explicit visibility, CLEAR / IN USE / UNKNOWN; self-test covers git worktree removal
│   ├── inventory.py            Static, read-only inventory of given folders
│   └── artifact_ops.py         Measure, count and search without overclaiming; removes only a run's own marked scratch
└── references/
    ├── policy.md               The full workspace policy (revision 6)
    ├── procedures.md           WIP snapshots, bundle backups and remote verification, whole-tree digests,
    │                           restore verification, removing worktrees, pre-deletion revalidation
    ├── lifecycle.md, shared-and-external.md, eco-*.md   Before creating; shared storage; eight ecosystems
    ├── macos-audio.md          Audition builds and plug-in bundles, Restic, APFS clones, macOS details
    └── operational-core.md     Generated copy of operational/core.md (do not edit)
```
