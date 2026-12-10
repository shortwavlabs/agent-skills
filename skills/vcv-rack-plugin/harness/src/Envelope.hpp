#pragma once
#include "plugin.hpp"

// doc:begin adsr
// Linear ADSR. Times are seconds for a full 0..1 ramp; sustain is 0..1.
struct Adsr {
	enum Stage { IDLE, ATTACK, DECAY, SUSTAIN, RELEASE };
	Stage stage = IDLE;
	float level = 0.f;
	bool ended = false;  // true after the call in which a release reached zero

	float process(bool gate, float dt, float attack, float decay, float sustain, float release) {
		ended = false;
		if (gate && (stage == IDLE || stage == RELEASE))
			stage = ATTACK;  // retrigger rises from the current level: no click
		if (!gate && stage != IDLE)
			stage = RELEASE;
		switch (stage) {
			case ATTACK:
				level += dt / attack;
				if (level >= 1.f) { level = 1.f; stage = DECAY; }
				break;
			case DECAY:
				level -= dt / decay;
				if (level <= sustain) { level = sustain; stage = SUSTAIN; }
				break;
			case SUSTAIN:
				level = sustain;
				break;
			case RELEASE:
				level -= dt / release;  // rate independent of sustain, so sustain 0 still ends
				if (level <= 0.f) { level = 0.f; stage = IDLE; ended = true; }
				break;
			case IDLE:
				break;
		}
		return level;
	}
};
// doc:end adsr

struct Envelope : Module {
	enum ParamId { ATTACK_PARAM, DECAY_PARAM, SUSTAIN_PARAM, RELEASE_PARAM, PARAMS_LEN };
	enum InputId { GATE_INPUT, AUDIO_INPUT, LEVEL_INPUT, INPUTS_LEN };
	enum OutputId { ENV_OUTPUT, VCA_OUTPUT, EOC_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	dsp::SchmittTrigger gateTrigger;
	dsp::PulseGenerator endPulse;
	Adsr adsr;

	Envelope() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(ATTACK_PARAM, 0.001f, 10.f, 0.01f, "Attack", " s");
		configParam(DECAY_PARAM, 0.001f, 10.f, 0.1f, "Decay", " s");
		configParam(SUSTAIN_PARAM, 0.f, 1.f, 0.5f, "Sustain", "%", 0.f, 100.f);
		configParam(RELEASE_PARAM, 0.001f, 10.f, 0.2f, "Release", " s");
		configInput(GATE_INPUT, "Gate");
		configInput(AUDIO_INPUT, "Audio");
		configInput(LEVEL_INPUT, "Level CV (unpatched: 10 V)");
		configOutput(ENV_OUTPUT, "Envelope");
		configOutput(VCA_OUTPUT, "Audio");
		configOutput(EOC_OUTPUT, "End of release trigger");
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		adsr = Adsr();
	}

	// doc:begin envelope-process
	void process(const ProcessArgs& args) override {
		// Schmitt trigger: low 0.1 V, high 2 V; isHigh() is the debounced gate.
		gateTrigger.process(inputs[GATE_INPUT].getVoltage(), 0.1f, 2.f);
		float env = adsr.process(gateTrigger.isHigh(), args.sampleTime,
			params[ATTACK_PARAM].getValue(), params[DECAY_PARAM].getValue(),
			params[SUSTAIN_PARAM].getValue(), params[RELEASE_PARAM].getValue());
		// From the release itself: a gate shorter than the release can enter and finish it in one call.
		if (adsr.ended)
			endPulse.trigger(1e-3f);  // 10 V for 1 ms
		outputs[ENV_OUTPUT].setVoltage(10.f * env);
		// Unpatched level input reads as 10 V, so the VCA is fully open by default.
		float level = clamp(inputs[LEVEL_INPUT].getNormalVoltage(10.f) / 10.f, 0.f, 1.f);
		outputs[VCA_OUTPUT].setVoltage(env * level * inputs[AUDIO_INPUT].getVoltageSum());
		outputs[EOC_OUTPUT].setVoltage(endPulse.process(args.sampleTime) ? 10.f : 0.f);
	}
	// doc:end envelope-process
};
