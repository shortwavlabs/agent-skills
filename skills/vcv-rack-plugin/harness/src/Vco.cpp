#include "Vco.hpp"

struct VcoWidget : ModuleWidget {
	VcoWidget(Vco* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));

		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, RACK_GRID_HEIGHT - RACK_GRID_WIDTH)));

		// Millimetres from the panel's top-left corner, as measured in the SVG.
		// doc:begin mm2px
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 28.0)), module, Vco::PITCH_PARAM));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 64.0)), module, Vco::PITCH_INPUT));
		// doc:end mm2px
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Vco::FM_INPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Vco::SAW_OUTPUT));
	}
};

Model* modelVco = createModel<Vco, VcoWidget>("Vco");
