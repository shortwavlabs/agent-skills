# Module template

A complete one-module plugin: the sampler in this skill's `harness/sampler/` folder, which builds with
`make dist` against Rack SDK 2.6.6 from exactly the files on this page. Its playback, clear, reset and
failed-load behaviour ran in tests linking `libRack` (`harness/tests/test_examples.cpp`, run by
`harness/check.sh`; see [testing.md](testing.md)), and it loads in Rack 2.6.6, headless from a disposable profile
(`harness/smoke.sh`); the `configParam` and event snippets at the end were only compiled. It shows append-only IDs, the event-bearing `onReset`, validated JSON state, background loading, state
shared with the UI, an `mm2px` widget and registration. The VCO widget further down comes from the larger examples
plugin in `harness/`, whose other modules (VCO, VCF, block FX, host and expander, envelope) back the other
references.

## Layout

```text
plugin.json          manifest: slug, version, modules[] (see manifest-reference.md)
Makefile             includes $(RACK_DIR)/plugin.mk
src/plugin.hpp       extern Plugin* pluginInstance; extern Model* modelSampler;
src/plugin.cpp       init(): p->addModel(modelSampler);
src/Sampler.hpp      the Module
src/Sampler.cpp      the ModuleWidget and the Model definition
src/AsyncLoader.hpp  background loading (realtime-patterns.md)
res/Sampler.svg      panel, in millimetres
```

`$RACK_DIR/helper.py createplugin <slug>` creates the folder with `plugin.json` (after prompting for name,
version, licence, brand, author and URLs), the Makefile below in a longer form, `src/plugin.hpp` and
`src/plugin.cpp` declaring no modules (the `extern` and `addModel` lines are commented examples), an empty `res/`
and a `.gitignore`, then runs `git init`. `helper.py createmodule <slug> [res/<Module>.svg] [src/<Module>.cpp]`
adds the module's entry to `plugin.json` (prompting for name, description and tags); only when given a panel does
it also generate source from the panel's `components` layer (written to the named file, or printed) and print the
`extern` and `addModel` lines for you to add. The rest is written by hand: the module's behaviour,
`AsyncLoader.hpp`, the widget's menu and the panel artwork. Existing projects may differ: keep their layout
([SKILL.md](../SKILL.md#1-detect-the-layout-before-generating-or-registering-anything)).

## plugin.json

<!-- harness: sampler/plugin.json -->
```json
{
  "slug": "SamplerExample",
  "name": "Sampler Example",
  "version": "2.0.0",
  "license": "CC0-1.0",
  "brand": "Example",
  "author": "Example",
  "modules": [
    {
      "slug": "Sampler",
      "name": "Sampler",
      "description": "One-shot and looping sample player",
      "tags": ["Sampler"]
    }
  ]
}
```

## Makefile

The scaffolder's Makefile has `RACK_DIR ?= ../..`, empty `FLAGS`, `CFLAGS`, `CXXFLAGS` and `LDFLAGS` lines,
`SOURCES += $(wildcard src/*.cpp)`, and `DISTRIBUTABLES` for `res`, `LICENSE*` and `presets`, then includes
`plugin.mk`. The sampler's, minimal:

<!-- harness: sampler/Makefile -->
```make
RACK_DIR ?= ../..
SOURCES += $(wildcard src/*.cpp)
DISTRIBUTABLES += res
include $(RACK_DIR)/plugin.mk
```

## src/plugin.hpp and src/plugin.cpp

<!-- harness: sampler/src/plugin.hpp -->
```cpp
#pragma once
#include <rack.hpp>

using namespace rack;

extern Plugin* pluginInstance;

extern Model* modelSampler;
```

<!-- harness: sampler/src/plugin.cpp -->
```cpp
#include "plugin.hpp"

Plugin* pluginInstance;

void init(Plugin* p) {
	pluginInstance = p;
	p->addModel(modelSampler);
}
```

A module is registered in three places that must agree: the `extern` here, `p->addModel()` in `init()`, and a
`modules[]` entry in `plugin.json` whose `slug` equals the string passed to `createModel<>()`.
`helper.py createmodule` writes only the `plugin.json` entry; the other two are yours to add.

## The module: src/Sampler.hpp

<!-- harness: sampler/src/Sampler.hpp -->
```cpp
#pragma once
#include "plugin.hpp"
#include "AsyncLoader.hpp"
#include <atomic>
#include <cstdio>
#include <vector>

/** Immutable once published: the engine only reads it. */
struct SampleData {
	uint32_t generation = 0;
	float sampleRate = 48000.f;
	std::vector<float> frames;

	/** Runs on the loader's worker thread; nullptr when the file cannot be read. An empty path gives an empty
	sample (a clear). To need no decoder, this example reads raw 32-bit float mono files at 48 kHz; a real loader
	decodes WAV or FLAC here and takes the file's own sample rate. */
	static SampleData* load(const std::string& path) {
		SampleData* s = new SampleData;
		if (path.empty())
			return s;
		if (FILE* f = std::fopen(path.c_str(), "rb")) {
			float buffer[1024];
			size_t n;
			while ((n = std::fread(buffer, sizeof(float), 1024, f)) > 0)
				s->frames.insert(s->frames.end(), buffer, buffer + n);
			std::fclose(f);
		}
		if (s->frames.empty()) {
			delete s;
			return nullptr;
		}
		return s;
	}
};

/** Playback starts only on a trigger (a rising edge at TRIGGER or a press of PLAY) once the sample asked for last
is loaded. A trigger before then is ignored, and a gate held high through a load does not start it afterwards.
One-shot plays to the end and stops; loop repeats until the next trigger restarts it.
- A new sample, a clear or a reset silences the old sample at once; the new one waits for a trigger.
- Clear (and reset) forgets the path: nothing to play and nothing saved.
- A failed load keeps the path, so the patch still names the file, stays silent and reports the failure. */
struct Sampler : Module {
	// Released IDs are append-only: never reorder, remove or reuse them.
	enum ParamId { PLAY_PARAM, PARAMS_LEN };
	enum InputId { TRIGGER_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };
	// Values saved in patches: append new modes, never renumber.
	enum Mode { MODE_ONE_SHOT, MODE_LOOP, MODES_LEN };

	// Written by the UI (menu, reset, patch load) while the engine reads it: atomic.
	std::atomic<int> mode{MODE_ONE_SHOT};
	// UI thread only: menu actions, dataToJson(), dataFromJson(), onReset().
	std::string samplePath;
	// Engine thread only: process() is the one writer.
	uint32_t playingGeneration = 0;
	bool playing = false;
	double playhead = 0.0;
	dsp::SchmittTrigger trigger;

	AsyncLoader<SampleData> loader;

	Sampler() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configButton(PLAY_PARAM, "Play");
		configInput(TRIGGER_INPUT, "Trigger");
		configOutput(AUDIO_OUTPUT, "Audio");
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);  // keeps the default behaviour: params return to their defaults
		resetState();
	}

	/** Custom state only; params are reset by Module::onReset(). */
	void resetState() {
		mode.store(MODE_ONE_SHOT);
		clearSample();
	}

	void setSample(const std::string& path) {
		samplePath = path;
		loader.request(path);
	}

	void clearSample() {
		setSample("");
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "mode", json_integer(mode.load()));
		json_object_set_new(rootJ, "samplePath", json_string(samplePath.c_str()));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		// A missing, mistyped or out-of-range field keeps the current (default) value.
		json_t* modeJ = json_object_get(rootJ, "mode");
		if (json_is_integer(modeJ)) {
			json_int_t m = json_integer_value(modeJ);
			if (m >= 0 && m < MODES_LEN)
				mode.store((int) m);
		}
		json_t* pathJ = json_object_get(rootJ, "samplePath");
		if (json_is_string(pathJ))
			setSample(json_string_value(pathJ));
	}

	void process(const ProcessArgs& args) override {
		const SampleData* sample = loader.adopt();
		// Only the sample asked for last plays: nothing while a newer one loads, after a failure or after a clear.
		if (sample && sample->generation != loader.wantedGeneration())
			sample = nullptr;
		uint32_t generation = sample ? sample->generation : 0;
		if (generation != playingGeneration) {
			// Playback never carries over to another sample.
			playingGeneration = generation;
			playing = false;
			playhead = 0.0;
		}

		// Track edges even when nothing can play, so that a gate held high through a load is not a trigger later.
		bool triggered = trigger.process(inputs[TRIGGER_INPUT].getVoltage() + 10.f * params[PLAY_PARAM].getValue(), 0.1f, 1.f);
		if (triggered && sample && !sample->frames.empty()) {
			playing = true;
			playhead = 0.0;
		}

		float out = 0.f;
		if (playing) {
			size_t n = sample->frames.size();
			if (playhead >= n) {
				if (mode.load(std::memory_order_relaxed) == MODE_LOOP)
					playhead -= n * std::floor(playhead / n);
				else
					playing = false;
			}
			if (playing) {
				out = sample->frames[(size_t) playhead];
				// Play at the file's own rate whatever the engine's rate is.
				playhead += sample->sampleRate * args.sampleTime;
			}
		}
		outputs[AUDIO_OUTPUT].setVoltage(5.f * out);
	}
};
```

`src/AsyncLoader.hpp` is in [realtime-patterns.md](realtime-patterns.md#loading-files-without-blocking-the-engine).
Each field has one writer: `mode` is atomic because the menu writes it while `process()` reads it, `samplePath`
stays on the UI thread, and only `process()` touches the playback state, resetting it whenever the generation it
plays changes. A clear or a reset bumps the loader's generation, so the old sample is silent from the next frame
even while the worker has yet to free it.

Checked in the tests, with files holding distinct values so the output shows which sample plays: nothing plays
before a trigger; one-shot plays every frame once; after a completed one-shot, a replacement of the same length
or longer waits for a trigger and then plays whole; loop repeats; of two requests in a row only the second ever
plays; a failed load silences the old sample, keeps the path and reports the failure; triggers before the sample
is ready, and a gate held high through the load, start nothing; clear and reset are silent at once, before the
unload completes.

## The widget: src/Sampler.cpp

<!-- harness: sampler/src/Sampler.cpp -->
```cpp
#include "Sampler.hpp"
#include <osdialog.h>

struct SamplerWidget : ModuleWidget {
	SamplerWidget(Sampler* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Sampler.svg")));
		addParam(createParamCentered<VCVButton>(mm2px(Vec(10.16, 28.0)), module, Sampler::PLAY_PARAM));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Sampler::TRIGGER_INPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Sampler::AUDIO_OUTPUT));
	}

	// Menu actions run on the UI thread without the engine lock: they write only atomics and UI-thread state.
	void appendContextMenu(Menu* menu) override {
		Sampler* module = getModule<Sampler>();
		if (!module)
			return;
		menu->addChild(new MenuSeparator);
		std::string status = module->samplePath.empty() ? "No sample" : system::getFilename(module->samplePath);
		if (module->loader.failed())
			status += " (could not be loaded)";
		menu->addChild(createMenuLabel(status));
		menu->addChild(createMenuItem("Load sample...", "", [=] {
			char* path = osdialog_file(OSDIALOG_OPEN, NULL, NULL, NULL);
			if (path) {
				module->setSample(path);
				std::free(path);
			}
		}));
		menu->addChild(createMenuItem("Clear sample", "", [=] { module->clearSample(); }, module->samplePath.empty()));
		menu->addChild(createIndexSubmenuItem("Mode", {"One-shot", "Loop"},
			[=] { return (size_t) module->mode.load(); },
			[=](size_t mode) { module->mode.store((int) mode); }));
	}
};

Model* modelSampler = createModel<Sampler, SamplerWidget>("Sampler");
```

The panel, 4 HP (20.32 by 128.5 mm), left blank here:

<!-- harness: sampler/res/Sampler.svg -->
```xml
<svg xmlns="http://www.w3.org/2000/svg" width="20.32mm" height="128.5mm" viewBox="0 0 20.32 128.5">
  <rect width="20.32" height="128.5" fill="#e6e6e6"/>
</svg>
```

From the larger examples plugin, a widget with screws and themed ports:

<!-- harness: src/Vco.cpp -->
```cpp
#include "Vco.hpp"

struct VcoWidget : ModuleWidget {
	VcoWidget(Vco* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));

		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, RACK_GRID_HEIGHT - RACK_GRID_WIDTH)));

		// Millimetres from the panel's top-left corner, as measured in the SVG.
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 28.0)), module, Vco::PITCH_PARAM));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 64.0)), module, Vco::PITCH_INPUT));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Vco::FM_INPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Vco::SAW_OUTPUT));
	}
};

Model* modelVco = createModel<Vco, VcoWidget>("Vco");
```

`mm2px(Vec(x, y))` converts millimetres, measured from the panel's top-left corner in the SVG, into Rack's pixel
units (75 px per inch). `create*Centered` places the component's centre there; `create*` places its top-left
corner. In the widget constructor `module` is null when Rack draws the module browser, so check it before using
module state (as `appendContextMenu` does above).

## IDs, slugs and saved state never change meaning

Patches store params by their numeric `id` and cables by port index, and refer to plugins and modules by slug.
After a release:

- Never rename the plugin slug or a module slug. Rename the display `name` instead.
- Append new params, inputs, outputs and lights before the `*_LEN` value; never reorder, remove or reuse one. To
  retire a control, keep its ID and stop using it (or hide it).
- Treat saved enum values (like `Mode` above) the same way.
- In `dataFromJson()`, check each field's type with `json_is_integer`, `json_is_real`, `json_is_number`,
  `json_is_string` or `json_is_boolean` before reading it, range-check numbers, and keep the current value (the
  default) when a field is missing or invalid. Rack calls `dataFromJson()` only when the saved module has a `"data"`
  object, so defaults must already be set by the constructor.
- Checked: a round trip keeps mode and path; `{}`, wrong types, mode 7, mode -1, mode 1.5 and a JSON array all
  leave the defaults; a patch with invalid saved data loads in Rack without errors.

## configParam and friends

<!-- harness: tests/snippets.cpp#config -->
```cpp
struct ConfigExample : Module {
	enum ParamId { GAIN_PARAM, FREQ_PARAM, WAVE_PARAM, RESET_PARAM, PARAMS_LEN };
	enum InputId { AUDIO_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { RESET_LIGHT, LIGHTS_LEN };

	ConfigExample() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		// configParam(id, min, max, default, name, unit, displayBase, displayMultiplier, displayOffset)
		configParam(GAIN_PARAM, 0.f, 1.f, 0.5f, "Gain", "%", 0.f, 100.f);               // base 0: v * 100
		configParam(FREQ_PARAM, -4.f, 4.f, 0.f, "Frequency", " Hz", 2.f, dsp::FREQ_C4);  // base > 0: FREQ_C4 * 2^v
		configSwitch(WAVE_PARAM, 0.f, 2.f, 0.f, "Wave", {"Sine", "Triangle", "Saw"});    // snaps, labelled values
		configButton(RESET_PARAM, "Reset");                                               // momentary 0/1
		configInput(AUDIO_INPUT, "Audio");
		configOutput(AUDIO_OUTPUT, "Audio")->description = "Shown in the port tooltip";
		configLight(RESET_LIGHT, "Reset");
		configBypass(AUDIO_INPUT, AUDIO_OUTPUT);                                          // passed through when bypassed
		getParamQuantity(FREQ_PARAM)->randomizeEnabled = false;                          // excluded from Randomize
	}
};
```

Display value: with base 0 it is `value * multiplier + offset`; with a negative base it is
`log(value) / log(-base) * multiplier + offset`; with a positive base it is `base^value * multiplier + offset`.

## Event callbacks

Override the event-bearing forms; the no-argument `onReset()`, `onRandomize()`, `onSampleRateChange()`, `onAdd()`
and `onRemove()` are deprecated.

<!-- harness: tests/snippets.cpp#events -->
```cpp
struct EventsExample : Module {
	float sampleRate = 48000.f;

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);  // resets params to their defaults; then reset custom state
	}
	void onRandomize(const RandomizeEvent& e) override {
		Module::onRandomize(e);  // randomizes params whose randomizeEnabled is true
	}
	void onSampleRateChange(const SampleRateChangeEvent& e) override {
		sampleRate = e.sampleRate;  // also called once when the module is added to the engine
	}
	void onAdd(const AddEvent& e) override {}            // after the module joins the engine (and after dataFromJson)
	void onRemove(const RemoveEvent& e) override {}      // before it leaves the engine
	void onBypass(const BypassEvent& e) override {}
	void onUnBypass(const UnBypassEvent& e) override {}
	void onExpanderChange(const ExpanderChangeEvent& e) override {
		// e.side: 0 = left, 1 = right. Engine thread at the start of a block, or UI thread with the engine
		// locked when a neighbour is removed; never during process().
	}
	void onPortChange(const PortChangeEvent& e) override {
		// e.connecting, e.type (Port::INPUT or Port::OUTPUT), e.portId
	}
	void onSave(const SaveEvent& e) override {}          // before the patch is saved: flush patch-storage files here
};
```

Which thread calls each one is in [realtime-patterns.md](realtime-patterns.md).
