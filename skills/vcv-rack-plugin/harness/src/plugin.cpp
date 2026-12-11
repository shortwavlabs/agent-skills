#include "plugin.hpp"

Plugin* pluginInstance;

void init(Plugin* p) {
	pluginInstance = p;
	p->addModel(modelVco);
	p->addModel(modelVcf);
	p->addModel(modelBlockFx);
	p->addModel(modelHost);
	p->addModel(modelHostExpander);
	p->addModel(modelEnvelope);
}
