# Skill catalog

24 skills in two families. The name in the first column is the stable identifier: the folder, the `name` in the skill's metadata and the name to ask an agent for. One-line descriptions come from each skill's `agents/openai.yaml`; the full scope and triggers are in its `SKILL.md`.

- [Operational skills](#operational-skills)
- [Circuits and signal processing](#circuits-and-signal-processing)
- [Plug-ins, languages and patching](#plug-ins-languages-and-patching)
- [Guitar-gear assets in Blender](#guitar-gear-assets-in-blender)
- [How skills work together](#how-skills-work-together)
- [Sources and credits](#sources-and-credits)

## Operational skills

How an agent works, whatever the work is. Each owns its decisions and points to the others; a record of one is never authority in another. [How they are meant to work](operational-governance.md).

| Skill | What it does | Owns |
|---|---|---|
| [`development-coordination`](../skills/development-coordination/SKILL.md) | Claims and activity checks for agents sharing a checkout | Claims and activity in a checkout |
| [`agent-handoff`](../skills/agent-handoff/SKILL.md) | Hand work to another agent session and resume it safely | Handing work over; checking authorizations at resume |
| [`instruction-governance`](../skills/instruction-governance/SKILL.md) | Consistent, trustworthy instructions across agent runtimes | Canonical instructions; the trust policy |
| [`research-provenance`](../skills/research-provenance/SKILL.md) | Preserve research sources and classify findings by their evidence | Sources, runs, findings, retirement of evidence |
| [`resource-budgeting`](../skills/resource-budgeting/SKILL.md) | Estimate, measure and cap compute, CI and inference spending per task | Limits, reservations, monitoring, accounting of shared storage, scratch |
| [`release-governance`](../skills/release-governance/SKILL.md) | Qualify exact release candidates and bind publication approval to them | Candidates, gates, decisions, publication |
| [`workspace-housekeeping`](../skills/workspace-housekeeping/SKILL.md) | Preserve evidence, keep checkouts and builds lean | Discovery, storage classes, preservation, backups, every deletion |

## Circuits and signal processing

From a schematic to a validated real-time model, and the methods underneath.

| Skill | What it does |
|---|---|
| [`spice-circuit-modeling`](../skills/spice-circuit-modeling/SKILL.md) | Trustworthy SPICE/ngspice and KiCad circuit references |
| [`circuit-to-dsp`](../skills/circuit-to-dsp/SKILL.md) | Circuit/SPICE references to proven realtime DSP |
| [`bbd-modeling`](../skills/bbd-modeling/SKILL.md) | Bucket-brigade delay circuits to validated realtime DSP |
| [`guitar-dsp`](../skills/guitar-dsp/SKILL.md) | Guitar amp, pedal, and plugin DSP |
| [`dsp-engineer`](../skills/dsp-engineer/SKILL.md) | Think DSP concepts with C++ recipes |
| [`dsp`](../skills/dsp/SKILL.md) | Real-time audio DSP algorithms |
| [`vintage-dsp-modeling`](../skills/vintage-dsp-modeling/SKILL.md) | Model vintage digital audio machines with provenance |
| [`firmware-reverse-engineering`](../skills/firmware-reverse-engineering/SKILL.md) | Investigate authorized embedded audio ROMs with verifiable evidence |

## Plug-ins, languages and patching

Building and shipping instruments and effects on a platform, or in a language of its own.

| Skill | What it does |
|---|---|
| [`juce-plugin`](../skills/juce-plugin/SKILL.md) | JUCE audio plugin development |
| [`vcv-rack-plugin`](../skills/vcv-rack-plugin/SKILL.md) | VCV Rack module development |
| [`plugdata-patch`](../skills/plugdata-patch/SKILL.md) | Pure Data and plugdata patches |
| [`faust-dsp`](../skills/faust-dsp/SKILL.md) | Faust audio DSP development |
| [`vult-dsp`](../skills/vult-dsp/SKILL.md) | Vult language DSP development |

## Guitar-gear assets in Blender

Pedals, amplifiers and cabinets: modelled, finished, checked, rendered, and used as interactive plug-in interfaces.

| Skill | What it does |
|---|---|
| [`guitar-gear-modeling`](../skills/guitar-gear-modeling/SKILL.md) | Model dimensionally accurate pedals, amps, and hardware |
| [`guitar-gear-materials`](../skills/guitar-gear-materials/SKILL.md) | Build realistic materials and graphics for guitar gear |
| [`guitar-gear-qa`](../skills/guitar-gear-qa/SKILL.md) | Audit guitar-gear Blender scenes before final delivery |
| [`guitar-product-render`](../skills/guitar-product-render/SKILL.md) | Light and render polished commercial guitar product shots |

## How skills work together

### A circuit, from SPICE to a plug-in

Each area has one owner; the others link to it.

| Area | Owner |
|---|---|
| Simulator set-up, netlists, device models, numerical convergence, KiCad and SPICE parity, golden data | [`spice-circuit-modeling`](../skills/spice-circuit-modeling/SKILL.md) |
| Reduction, solvers, integrators and rates, exact reset, validation gates, comparing a model with its reference, making a validated model cheaper | [`circuit-to-dsp`](../skills/circuit-to-dsp/SKILL.md) |
| Bucket-brigade delays: clocks, transfer, emphasis and compander, feedback, their verification | [`bbd-modeling`](../skills/bbd-modeling/SKILL.md) |
| Guitar signal chain, drive and control feel, tone, neural models, product decisions | [`guitar-dsp`](../skills/guitar-dsp/SKILL.md) |
| Measurement method: spectra, windows, coherent tones, error metrics | [`dsp-engineer`](../skills/dsp-engineer/SKILL.md) |
| Filters and numerical building blocks | [`dsp`](../skills/dsp/SKILL.md) |
| Writing the model in Vult or Faust instead of C++, and integrating what they generate | [`vult-dsp`](../skills/vult-dsp/SKILL.md), [`faust-dsp`](../skills/faust-dsp/SKILL.md) |
| Parameters, lifecycle, formats, builds, host validation, and where a plug-in's CPU goes | [`juce-plugin`](../skills/juce-plugin/SKILL.md) |

The end-to-end playbook, with owners, is in `circuit-to-dsp`.

### A vintage digital machine, from an image or a manual to a model

Three skills, in the order the work passes through them. Each takes the previous one's record as its input and names what it hands on.

| Area | Owner |
|---|---|
| Identifying the processor, reading an authorized image, recovering a programme and its arithmetic, qualifying a decoder | [`firmware-reverse-engineering`](../skills/firmware-reverse-engineering/SKILL.md) |
| Building, grading and naming a model of the machine; its rates, converters and control path; what an emulation costs on a target | [`vintage-dsp-modeling`](../skills/vintage-dsp-modeling/SKILL.md) |
| The general rules behind the numbers: fixed-point arithmetic, integer loops, fractional delay, reverberator design, resource budgets | [`dsp`](../skills/dsp/SKILL.md) |

The modeling skill is written and not yet qualified on its target model; its [qualification reference](../skills/vintage-dsp-modeling/references/qualification.md) says what has and has not been run.

### Interactive gear in a plug-in editor

The accepted Blender master stays intact; a semantic GLB is derived from it, validated in a browser, then embedded. The [integration sequence](../skills/juce-plugin/references/threejs-webview-ui.md#implementation-sequence) connects the parts.

| Responsibility | Owner | Runtime reference |
|---|---|---|
| Dimensions, construction, semantic nodes, pivots and hit areas | [`guitar-gear-modeling`](../skills/guitar-gear-modeling/SKILL.md) | [Runtime export](../skills/guitar-gear-modeling/references/runtime-export.md) |
| Materials and graphics; glTF-safe baking | [`guitar-gear-materials`](../skills/guitar-gear-materials/SKILL.md) | [Runtime PBR](../skills/guitar-gear-materials/references/runtime-pbr.md) |
| Audits; GLB and WebGL parity, host acceptance | [`guitar-gear-qa`](../skills/guitar-gear-qa/SKILL.md) | [Runtime pipeline](../skills/guitar-gear-qa/references/runtime-pipeline.md) (the order of work and its gates), [Runtime QA](../skills/guitar-gear-qa/references/runtime-qa.md) |
| Photography; camera presets and lighting intent | [`guitar-product-render`](../skills/guitar-product-render/SKILL.md) | [Runtime presentation](../skills/guitar-product-render/references/runtime-presentation.md) |
| Bindings, offline WebView, parameters and gestures | [`juce-plugin`](../skills/juce-plugin/SKILL.md) | [Three.js and WebView UI](../skills/juce-plugin/references/threejs-webview-ui.md) |

### Operational skills together

[Operational governance](operational-governance.md#who-decides-what) shows who decides what. The [cross-skill scenarios](../evals/demos/cross_skill.py) run the real tools together.

## Sources and credits

Public material that the domain skills draw on. Skills also name their sources where they use them; circuit and product case studies have theirs in the references.

| Skill | Sources |
|---|---|
| `dsp` | [musicdsp.org archive](https://www.musicdsp.org/), community algorithms and code (2001 to 2012) |
| `vintage-dsp-modeling` | The [MAME project](https://github.com/mamedev/mame), whose Alesis MIDIverb driver, a BSD-3-Clause file, is the secondary source of its one modelled machine; manufacturer manuals named in its references, cited and not redistributed |
| `dsp-engineer` | *Think DSP* by Allen B. Downey, Green Tea Press (CC BY-NC-SA 4.0) |
| `faust-dsp` | Faust [documentation](https://faustdoc.grame.fr/), [libraries](https://faustlibraries.grame.fr/), [examples](https://faustdoc.grame.fr/examples/), [source](https://github.com/grame-cncm/faust) and [wiki](https://github.com/grame-cncm/faust/wiki) |
| `juce-plugin` | [JUCE](https://juce.com/) by Raw Material Software: [CMake API](https://github.com/juce-framework/JUCE/blob/master/docs/CMake%20API.md), [examples](https://github.com/juce-framework/JUCE/tree/master/examples), [tutorials](https://juce.com/learn/tutorials/), [forum](https://forum.juce.com/c/development/21); [Gumroad licence API](https://gumroad.com/api#licenses); [Pamplejuce](https://github.com/sudara/pamplejuce) |
| `plugdata-patch` | [plugdata](https://plugdata.org/docs/); [ELSE](https://github.com/porres/pd-else) by Alexandre Torres Porres; [Cyclone](https://github.com/porres/pd-cyclone) by Krzysztof Czaja, maintained by Porres; [Heavy/hvcc](https://wasted-audio.github.io/hvcc/) by Wasted Audio; [pd-lua](https://agraef.github.io/pd-lua/tutorial/pd-lua-intro.html) by Albert Gräf |
| `vcv-rack-plugin` | [VCV Rack manual](https://vcvrack.com/manual/) and [plugin tutorial](https://vcvrack.com/manual/PluginDevelopmentTutorial), [community](https://community.vcvrack.com/c/development/8); [Rack](https://github.com/VCVRack/Rack) source and SDK 2.6.6; [rack-plugin-toolchain](https://github.com/VCVRack/rack-plugin-toolchain) |
| `vult-dsp` | Vult [language reference](https://github.com/vult-dsp/vult/wiki/Language-Reference), [tutorials](https://vult-dsp.github.io/vult/tutorials/), [examples](https://github.com/vult-dsp/vult/tree/master/examples), [compiler](https://github.com/vult-dsp/vult); [RackPlayground](https://github.com/vult-dsp/RackPlayground) |
