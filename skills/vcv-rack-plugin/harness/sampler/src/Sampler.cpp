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
		// doc:begin mode-menu
		menu->addChild(createIndexSubmenuItem("Mode", {"One-shot", "Loop"},
			[=] { return (size_t) module->mode.load(); },
			[=](size_t mode) { module->mode.store((int) mode); }));
		// doc:end mode-menu
	}
};

Model* modelSampler = createModel<Sampler, SamplerWidget>("Sampler");
