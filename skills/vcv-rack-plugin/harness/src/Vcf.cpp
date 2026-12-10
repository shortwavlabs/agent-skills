#include "Vcf.hpp"

struct VcfWidget : ModuleWidget {
	VcfWidget(Vcf* module) {
		setModule(module);
		setPanel(createPanel(asset::plugin(pluginInstance, "res/Vco.svg")));
		addParam(createParamCentered<RoundLargeBlackKnob>(mm2px(Vec(10.16, 28.0)), module, Vcf::CUTOFF_PARAM));
		addParam(createParamCentered<Trimpot>(mm2px(Vec(10.16, 46.0)), module, Vcf::Q_PARAM));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 64.0)), module, Vcf::CUTOFF_INPUT));
		addInput(createInputCentered<PJ301MPort>(mm2px(Vec(10.16, 80.0)), module, Vcf::AUDIO_INPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(10.16, 108.0)), module, Vcf::AUDIO_OUTPUT));
	}
};

Model* modelVcf = createModel<Vcf, VcfWidget>("Vcf");
