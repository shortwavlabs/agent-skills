#pragma once
#include "plugin.hpp"

/** What HostExpander (on the right) sends to Host (on the left). Host, the receiver, owns both buffers. */
struct HostMessage {
	float level = 1.f;
	int64_t frame = -1;     // args.frame when it was written
	int64_t senderId = -1;  // Module::id of the module that wrote it
};

struct Host : Module {
	enum ParamId { PARAMS_LEN };
	enum InputId { AUDIO_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	float lastLevel = 1.f;

	Host() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configInput(AUDIO_INPUT, "Audio");
		configOutput(AUDIO_OUTPUT, "Audio");
		// The receiver allocates its double buffer: senders write producerMessage, the engine swaps the two.
		rightExpander.producerMessage = new HostMessage;
		rightExpander.consumerMessage = new HostMessage;
	}

	~Host() {
		delete static_cast<HostMessage*>(rightExpander.producerMessage);
		delete static_cast<HostMessage*>(rightExpander.consumerMessage);
	}

	void process(const ProcessArgs& args) override {
		float level = 1.f;  // neutral: no expander, or no fresh message from it
		Module* sender = rightExpander.module;
		// Look at the buffer only while the right neighbour is the expected model.
		if (sender && sender->model == modelHostExpander) {
			const HostMessage* msg = static_cast<const HostMessage*>(rightExpander.consumerMessage);
			// Use only what this neighbour wrote in the previous frame. The buffer keeps its last message when the
			// sender is bypassed, moved away or replaced, so an old message, or one from another module, is ignored.
			if (msg->frame == args.frame - 1 && msg->senderId == sender->id)
				level = msg->level;
		}
		lastLevel = level;
		outputs[AUDIO_OUTPUT].setVoltage(level * inputs[AUDIO_INPUT].getVoltage());
	}
};

struct HostExpander : Module {
	enum ParamId { LEVEL_PARAM, PARAMS_LEN };
	enum InputId { INPUTS_LEN };
	enum OutputId { OUTPUTS_LEN };
	enum LightId { CONNECTED_LIGHT, LIGHTS_LEN };

	HostExpander() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(LEVEL_PARAM, 0.f, 1.f, 1.f, "Level", "%", 0.f, 100.f);
	}

	void process(const ProcessArgs& args) override {
		Module* host = leftExpander.module;
		bool connected = host && host->model == modelHost;
		if (connected) {
			HostMessage* msg = static_cast<HostMessage*>(host->rightExpander.producerMessage);
			msg->level = params[LEVEL_PARAM].getValue();
			msg->frame = args.frame;
			msg->senderId = id;
			// The engine swaps Host's buffers after this frame; Host reads the message one sample later.
			host->rightExpander.requestMessageFlip();
		}
		lights[CONNECTED_LIGHT].setBrightness(connected ? 1.f : 0.f);
	}
};
