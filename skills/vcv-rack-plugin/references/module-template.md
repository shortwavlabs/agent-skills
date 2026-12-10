# Module template

A complete module as it compiled against Rack SDK 2.6.6 with the SDK's `plugin.mk`, and loaded in Rack 2.6.6
(headless, disposable profile); the `configParam` and event snippets at the end were only syntax-checked. It
shows append-only IDs, `configParam` and friends, the event-bearing `onReset`,
validated JSON state, background loading, an `mm2px` widget and registration.

## Layout

```text
plugin.json          manifest: slug, version, modules[] (see manifest-reference.md)
Makefile             includes $(RACK_DIR)/plugin.mk
src/plugin.hpp       extern Plugin* pluginInstance; extern Model* model...;
src/plugin.cpp       init(): p->addModel(model...);
src/<Module>.cpp     Module, ModuleWidget, and the Model definition
res/<Module>.svg     panel, in millimetres
```

This is what `$RACK_DIR/helper.py createplugin <slug>` generates (it prompts for name, version, licence, brand,
author and URLs, refuses to overwrite an existing folder, and runs `git init`). Existing projects may differ: keep
their layout ([SKILL.md](../SKILL.md#1-detect-the-layout-before-generating-or-registering-anything)).

## Makefile

The scaffolder's Makefile has `RACK_DIR ?= ../..`, empty `FLAGS`, `CFLAGS`, `CXXFLAGS` and `LDFLAGS` lines,
`SOURCES += $(wildcard src/*.cpp)`, and `DISTRIBUTABLES` for `res`, `LICENSE*` and `presets`, then includes
`plugin.mk`. The harness used here, minimal:

```make
RACK_DIR ?= ../..
FLAGS += -Isrc
SOURCES += $(wildcard src/*.cpp)
DISTRIBUTABLES += res
include $(RACK_DIR)/plugin.mk
```

## src/plugin.hpp and src/plugin.cpp

```cpp
#pragma once
#include <rack.hpp>

using namespace rack;

extern Plugin* pluginInstance;

extern Model* modelVco;
extern Model* modelVcf;
extern Model* modelBlockFx;
extern Model* modelSampler;
extern Model* modelHost;
extern Model* modelHostExpander;
extern Model* modelEnvelope;
```

```cpp
#include "plugin.hpp"

Plugin* pluginInstance;

void init(Plugin* p) {
	pluginInstance = p;
	p->addModel(modelVco);
	p->addModel(modelVcf);
	p->addModel(modelBlockFx);
	p->addModel(modelSampler);
	p->addModel(modelHost);
	p->addModel(modelHostExpander);
	p->addModel(modelEnvelope);
}
```

A module is registered in three places that must agree: the `extern` here, `p->addModel()` in `init()`, and a
`modules[]` entry in `plugin.json` whose `slug` equals the string passed to `createModel<>()`.
`helper.py createmodule` adds the `plugin.json` entry and writes the source, but prints the `extern` and
`addModel` lines for you to add.

## The module: src/Sampler.hpp

```cpp
#pragma once
#include "plugin.hpp"
#include "AsyncLoader.hpp"
#include <vector>

/** Immutable once published: the engine only reads it. */
struct SampleData {
	uint32_t generation = 0;
	float sampleRate = 48000.f;
	std::vector<float> frames;

	/** Runs on the loader's worker thread. A real loader would decode the file here. */
	static SampleData* load(const std::string& path) {
		SampleData* s = new SampleData;
		if (!path.empty())
			s->frames.assign(4800, 0.f);
		return s;
	}
};

struct Sampler : Module {
	// Released IDs are append-only: never reorder, remove or reuse them.
	enum ParamId { PLAY_PARAM, PARAMS_LEN };
	enum InputId { TRIGGER_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };
	// Values saved in patches: append new modes, never renumber.
	enum Mode { MODE_ONE_SHOT, MODE_LOOP, MODES_LEN };

	int mode = MODE_ONE_SHOT;
	std::string samplePath;
	double playhead = 0.0;
	dsp::SchmittTrigger trigger;
	AsyncLoader<SampleData> loader;

	Sampler() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configButton(PLAY_PARAM, "Play");
		configInput(TRIGGER_INPUT, "Trigger");
		configOutput(AUDIO_OUTPUT, "Audio");
	}

	/** Custom state only; params are reset by Module::onReset(). */
	void resetState() {
		mode = MODE_ONE_SHOT;
		samplePath.clear();
		playhead = 0.0;
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);  // keeps the default behaviour: params return to their defaults
		resetState();
		loader.request(samplePath);
	}

	void setSample(const std::string& path) {
		samplePath = path;
		loader.request(path);
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "mode", json_integer(mode));
		json_object_set_new(rootJ, "samplePath", json_string(samplePath.c_str()));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		// A missing, mistyped or out-of-range field keeps the current (default) value.
		json_t* modeJ = json_object_get(rootJ, "mode");
		if (json_is_integer(modeJ)) {
			json_int_t m = json_integer_value(modeJ);
			if (m >= 0 && m < MODES_LEN)
				mode = (int) m;
		}
		json_t* pathJ = json_object_get(rootJ, "samplePath");
		if (json_is_string(pathJ))
			setSample(json_string_value(pathJ));
	}

	void process(const ProcessArgs& args) override {
		const SampleData* sample = loader.adopt();
		if (trigger.process(inputs[TRIGGER_INPUT].getVoltage() + 10.f * params[PLAY_PARAM].getValue(), 0.1f, 1.f))
			playhead = 0.0;

		float out = 0.f;
		if (sample && !sample->frames.empty()) {
			size_t n = sample->frames.size();
			if (mode == MODE_LOOP && playhead >= n)
				playhead -= n * std::floor(playhead / n);
			if (playhead < n) {
				out = sample->frames[(size_t) playhead];
				// Play at the file's own rate whatever the engine's rate is.
				playhead += sample->sampleRate * args.sampleTime;
			}
		}
		outputs[AUDIO_OUTPUT].setVoltage(5.f * out);
	}
};
```

`AsyncLoader` is in [realtime-patterns.md](realtime-patterns.md#loading-files-without-blocking-the-engine).

## The widget: src/Sampler.cpp

```cpp
#include "Sampler.hpp"

struct SamplerWidget : ModuleWidget {
	SamplerWidget(Sampler* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addParam(createParamCentered<VCVButton>(mm2px(Vec(10.16, 28.0)), module, Sampler::PLAY_PARAM));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Sampler::TRIGGER_INPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Sampler::AUDIO_OUTPUT));
	}

	void appendContextMenu(Menu* menu) override {
		Sampler* module = getModule<Sampler>();
		if (!module)
			return;
		menu->addChild(new MenuSeparator);
		menu->addChild(createIndexPtrSubmenuItem("Mode", {"One-shot", "Loop"}, &module->mode));
	}
};

Model* modelSampler = createModel<Sampler, SamplerWidget>("Sampler");
```

A widget with screws and themed ports (the panel is 4 HP, 20.32 by 128.5 mm):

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
		// e.side: 0 = left, 1 = right
	}
	void onPortChange(const PortChangeEvent& e) override {
		// e.connecting, e.type (Port::INPUT or Port::OUTPUT), e.portId
	}
	void onSave(const SaveEvent& e) override {}          // before the patch is saved: flush patch-storage files here
};
```

Which thread calls each one is in [realtime-patterns.md](realtime-patterns.md).
