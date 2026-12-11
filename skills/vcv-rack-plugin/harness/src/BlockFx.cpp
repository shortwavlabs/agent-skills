#include "plugin.hpp"
#include "BlockAdapter.hpp"

struct BlockFx : Module {
	enum ParamId { DRIVE_PARAM, PARAMS_LEN };
	enum InputId { AUDIO_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	// doc:begin blockfx
	static const int BLOCK = 64;
	BlockAdapter<BLOCK> block;

	BlockFx() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(DRIVE_PARAM, 0.f, 2.f, 1.f, "Drive");
		configInput(AUDIO_INPUT, "Audio");
		// Rack has no latency compensation: say it where the user sees it.
		configOutput(AUDIO_OUTPUT, "Audio")->description = "Delayed by 64 samples (block processing)";
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		block.reset();
	}

	void process(const ProcessArgs& args) override {
		float drive = params[DRIVE_PARAM].getValue();
		// Scale to the DSP core's nominal range: +/-5 V audio maps to +/-1.
		float x = inputs[AUDIO_INPUT].getVoltage() / 5.f;
		float y = block.process(x, [drive](const float* in, float* out, int n) {
			for (int i = 0; i < n; i++)
				out[i] = std::tanh(drive * in[i]);  // Saturation here is a design choice, not a safety clamp.
		});
		outputs[AUDIO_OUTPUT].setVoltage(5.f * y);
	}
	// doc:end blockfx
};

struct BlockFxWidget : ModuleWidget {
	BlockFxWidget(BlockFx* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 28.0)), module, BlockFx::DRIVE_PARAM));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 80.0)), module, BlockFx::AUDIO_INPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(10.16, 108.0)), module, BlockFx::AUDIO_OUTPUT));
	}
};

Model* modelBlockFx = createModel<BlockFx, BlockFxWidget>("BlockFx");
