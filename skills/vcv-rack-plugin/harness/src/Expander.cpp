#include "Expander.hpp"

struct HostWidget : ModuleWidget {
	HostWidget(Host* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Host::AUDIO_INPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Host::AUDIO_OUTPUT));
	}
};

struct HostExpanderWidget : ModuleWidget {
	HostExpanderWidget(HostExpander* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 28.0)), module, HostExpander::LEVEL_PARAM));
		addChild(createLightCentered<MediumLight<GreenLight>>(mm2px(Vec(10.16, 40.0)), module, HostExpander::CONNECTED_LIGHT));
	}
};

Model* modelHost = createModel<Host, HostWidget>("Host");
Model* modelHostExpander = createModel<HostExpander, HostExpanderWidget>("HostExpander");
