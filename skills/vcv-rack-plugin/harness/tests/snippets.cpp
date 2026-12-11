// Short API examples shown in the skill's references. Compiled (not run) against the SDK, so every name
// and signature in them is checked. Regions between "doc:begin NAME" and "doc:end NAME" are rendered into the docs.
#include "plugin.hpp"
#include "SnapshotBuffer.hpp"
#include "SimdOsc.hpp"

// doc:begin config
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
// doc:end config

// doc:begin events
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
// doc:end events

// doc:begin helpers
void helpers(float x, float cv, float a, float b, float t) {
	float unit = math::rescale(cv, -5.f, 5.f, 0.f, 1.f);       // bipolar CV to 0..1 (not clamped)
	float bounded = math::clamp(x, -10.f, 10.f);
	float mix = math::crossfade(a, b, t);                       // a + (b - a) * t
	float fastHz = dsp::FREQ_C4 * dsp::exp2_taylor5(cv);       // fast 2^x approximation
	float curve = dsp::quadraticBipolar(x);                     // sign(x) * x^2, for attenuverter feel
	float safe = std::isfinite(x) ? x : 0.f;                    // never output NaN or infinity
	std::string label = string::f("%.2f V", x);                 // printf-style formatting
	(void) unit; (void) bounded; (void) mix; (void) fastHz; (void) curve; (void) safe; (void) label;
}
// doc:end helpers

// doc:begin filters
struct SmoothingExample {
	dsp::ExponentialFilter smoother;  // one-pole lag: process(deltaTime, target)
	dsp::SlewLimiter slew;            // rate limit in units per second
	dsp::RCFilter dcBlocker;          // one-pole RC pair; cutoff normalized to the sample rate
	dsp::ClockDivider lowRate;        // run expensive work every N samples

	SmoothingExample() {
		smoother.setTau(0.01f);          // 10 ms time constant (or setLambda(1 / tau))
		slew.setRiseFall(1000.f, 100.f); // rise 1000 V/s, fall 100 V/s
		lowRate.setDivision(32);
	}

	float process(float in, float target, float sampleTime) {
		float smoothed = smoother.process(sampleTime, target);
		float limited = slew.process(sampleTime, in);
		dcBlocker.setCutoffFreq(10.f * sampleTime);  // 10 Hz: cutoff Hz / sample rate
		dcBlocker.process(limited);                  // returns void: read lowpass() or highpass()
		if (lowRate.process()) {
			// update coefficients, meters, lights
		}
		return dcBlocker.highpass() * smoothed;
	}
};
// doc:end filters


// doc:begin display
// The module captures 64 samples, one every 8 frames, and publishes them as one frame.
struct ScopeModule : Module {
	enum InputId { SIGNAL_INPUT, INPUTS_LEN };
	SnapshotBuffer<64> scope;
	int index = 0;
	dsp::ClockDivider divider;

	ScopeModule() {
		config(0, INPUTS_LEN, 0, 0);
		divider.setDivision(8);
	}

	void process(const ProcessArgs& args) override {
		if (!divider.process())
			return;
		scope.writeBuffer()[index++] = inputs[SIGNAL_INPUT].getVoltage();
		if (index == 64) {
			index = 0;
			scope.publish();
		}
	}
};

// Draws the newest complete frame; only this UI-thread widget calls latest().
struct ScopeDisplay : Widget {
	ScopeModule* module = nullptr;

	void drawLayer(const DrawArgs& args, int layer) override {
		// Layer 1 is drawn on top of the room lighting, so it stays bright with the lights dimmed.
		if (layer == 1 && module) {
			const float* values = module->scope.latest();
			nvgBeginPath(args.vg);
			for (int i = 0; i < 64; i++) {
				float x = box.size.x * i / 63;
				float y = box.size.y * (0.5f - 0.1f * math::clamp(values[i], -5.f, 5.f));
				if (i == 0)
					nvgMoveTo(args.vg, x, y);
				else
					nvgLineTo(args.vg, x, y);
			}
			nvgStrokeColor(args.vg, nvgRGB(0x29, 0xb2, 0xef));
			nvgStrokeWidth(args.vg, 1.5f);
			nvgStroke(args.vg);
		}
		Widget::drawLayer(args, layer);
	}
};

// In the ModuleWidget constructor (module is null in the module browser):
void addScope(ModuleWidget* mw, ScopeModule* module) {
	ScopeDisplay* scope = createWidget<ScopeDisplay>(mm2px(Vec(2.0, 14.0)));
	scope->box.size = mm2px(Vec(16.32, 20.0));
	scope->module = module;
	mw->addChild(scope);
}
// doc:end display

// doc:begin theme
bool darkPanels() {
	return settings::preferDarkPanels;  // the user's "Use dark panels if available" setting
}
// doc:end theme

// doc:begin json
json_t* saveState(float gain, int mode, const std::string& path, bool enabled) {
	json_t* rootJ = json_object();
	json_object_set_new(rootJ, "gain", json_real(gain));
	json_object_set_new(rootJ, "mode", json_integer(mode));
	json_object_set_new(rootJ, "path", json_string(path.c_str()));
	json_object_set_new(rootJ, "enabled", json_boolean(enabled));
	return rootJ;
}
// doc:end json

// doc:begin themed-widget
struct ThemedExampleWidget : ModuleWidget {
	ThemedExampleWidget(ConfigExample* module) {
		setModule(module);
		setPanel(createPanel(
			asset::plugin(pluginInstance, "res/MyModule.svg"),
			asset::plugin(pluginInstance, "res/MyModule-dark.svg")));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 64.0)), module, ConfigExample::AUDIO_INPUT));
	}
};
// doc:end themed-widget

// doc:begin components
struct PanelExample : Module {
	enum ParamId { FREQ_PARAM, FINE_PARAM, MODE_PARAM, RANGE_PARAM, SYNC_PARAM, LEVEL_PARAM, PARAMS_LEN };
	enum InputId { PITCH_INPUT, INPUTS_LEN };
	enum OutputId { OUT_OUTPUT, OUTPUTS_LEN };
	enum LightId { SYNC_LIGHT, LEVEL_LIGHT, ACTIVE_LIGHT, CLIP_LIGHT = ACTIVE_LIGHT + 2, LIGHTS_LEN };  // GreenRedLight uses 2 IDs
	PanelExample() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(FREQ_PARAM, -4.f, 4.f, 0.f, "Frequency", " oct");
		configParam(FINE_PARAM, -1.f, 1.f, 0.f, "Fine");
		configSwitch(MODE_PARAM, 0.f, 2.f, 0.f, "Mode", {"Sine", "Triangle", "Saw"});
		configSwitch(RANGE_PARAM, 0.f, 1.f, 1.f, "Range", {"Low", "Audio"});
		configButton(SYNC_PARAM, "Sync");
		configParam(LEVEL_PARAM, 0.f, 1.f, 0.8f, "Level", "%", 0.f, 100.f);
	}
};

struct PanelExampleWidget : ModuleWidget {
	PanelExampleWidget(PanelExample* module) {
		setModule(module);
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, RACK_GRID_HEIGHT - RACK_GRID_WIDTH)));
		addParam(createParamCentered<RoundLargeBlackKnob>(mm2px(Vec(15.24, 20.0)), module, PanelExample::FREQ_PARAM));
		addParam(createParamCentered<Trimpot>(mm2px(Vec(7.62, 34.0)), module, PanelExample::FINE_PARAM));
		addParam(createParamCentered<RoundBlackSnapKnob>(mm2px(Vec(22.86, 34.0)), module, PanelExample::MODE_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(7.62, 48.0)), module, PanelExample::RANGE_PARAM));
		// A button with a light inside: one param ID and one light ID.
		addParam(createLightParamCentered<VCVLightBezel<WhiteLight>>(mm2px(Vec(22.86, 48.0)), module,
			PanelExample::SYNC_PARAM, PanelExample::SYNC_LIGHT));
		addParam(createLightParamCentered<VCVLightSlider<YellowLight>>(mm2px(Vec(15.24, 70.0)), module,
			PanelExample::LEVEL_PARAM, PanelExample::LEVEL_LIGHT));
		addChild(createLightCentered<SmallLight<GreenRedLight>>(mm2px(Vec(25.0, 90.0)), module, PanelExample::ACTIVE_LIGHT));
		addChild(createLightCentered<MediumLight<RedLight>>(mm2px(Vec(5.5, 90.0)), module, PanelExample::CLIP_LIGHT));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(7.62, 108.0)), module, PanelExample::PITCH_INPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(22.86, 108.0)), module, PanelExample::OUT_OUTPUT));
	}
};
// doc:end components
