#include "Envelope.hpp"

struct EnvelopeWidget : ModuleWidget {
	EnvelopeWidget(Envelope* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 20.0)), module, Envelope::ATTACK_PARAM));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 34.0)), module, Envelope::DECAY_PARAM));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 48.0)), module, Envelope::SUSTAIN_PARAM));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 62.0)), module, Envelope::RELEASE_PARAM));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 76.0)), module, Envelope::GATE_INPUT));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 86.0)), module, Envelope::AUDIO_INPUT));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 96.0)), module, Envelope::LEVEL_INPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 106.0)), module, Envelope::ENV_OUTPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 114.0)), module, Envelope::VCA_OUTPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 122.0)), module, Envelope::EOC_OUTPUT));
	}
};

Model* modelEnvelope = createModel<Envelope, EnvelopeWidget>("Envelope");
