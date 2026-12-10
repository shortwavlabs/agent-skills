#pragma once
#include "plugin.hpp"

struct Vco : Module {
	// Released IDs are append-only: never reorder, remove or reuse them.
	enum ParamId { PITCH_PARAM, PARAMS_LEN };
	enum InputId { PITCH_INPUT, FM_INPUT, INPUTS_LEN };
	enum OutputId { SAW_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	struct Voice {
		float phase = 0.f;
		// The constructor computes the MinBLEP table and allocates: build voices with the module, never in process().
		dsp::MinBlepGenerator<16, 16, float> sawMinBlep;

		// Clears state without reallocating, so it is safe in process().
		void reset() {
			phase = 0.f;
			for (float& v : sawMinBlep.buf)
				v = 0.f;
			sawMinBlep.pos = 0;
		}

		// Returns a bandlimited saw in [-1, 1] (plus MinBLEP overshoot).
		float process(float deltaPhase) {
			// The wrap must fall inside one sample: keep deltaPhase below 0.5 (Nyquist).
			deltaPhase = clamp(deltaPhase, 0.f, 0.49f);
			phase += deltaPhase;
			if (phase >= 1.f) {
				phase -= 1.f;
				// The wrap happened phase / deltaPhase samples before this one: p is in (-1, 0].
				float p = -phase / deltaPhase;
				// The naive saw 2 * phase - 1 jumps from +1 to -1 here: a jump of -2.
				sawMinBlep.insertDiscontinuity(p, -2.f);
			}
			return 2.f * phase - 1.f + sawMinBlep.process();
		}
	};

	Voice voices[PORT_MAX_CHANNELS];
	int activeChannels = 0;

	Vco() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		// The value is in semitones; the display is FREQ_C4 * (2^(1/12))^semitones Hz.
		configParam(PITCH_PARAM, -54.f, 54.f, 0.f, "Pitch", " Hz", std::exp2(1.f / 12.f), dsp::FREQ_C4);
		configInput(PITCH_INPUT, "1 V/octave pitch");
		configInput(FM_INPUT, "Exponential FM (1 V/octave)");
		configOutput(SAW_OUTPUT, "Saw");
	}

	// doc:begin pitch
	static float pitchToFreq(float semitones, float pitchCvVolts) {
		float pitchOctaves = semitones / 12.f + pitchCvVolts;
		return dsp::FREQ_C4 * std::exp2(pitchOctaves);
	}
	// doc:end pitch

	void process(const ProcessArgs& args) override {
		// The pitch input is the primary input: its channel count is the voice count.
		int channels = std::max(1, inputs[PITCH_INPUT].getChannels());
		// Voices that become active start clean instead of resuming stale state.
		for (int c = activeChannels; c < channels; c++)
			voices[c].reset();
		activeChannels = channels;

		float semitones = params[PITCH_PARAM].getValue();
		for (int c = 0; c < channels; c++) {
			// Secondary input: a mono cable reaches every voice, missing poly channels read 0 V.
			float pitchCvVolts = inputs[PITCH_INPUT].getVoltage(c) + inputs[FM_INPUT].getPolyVoltage(c);
			float freqHz = pitchToFreq(semitones, pitchCvVolts);
			outputs[SAW_OUTPUT].setVoltage(5.f * voices[c].process(freqHz * args.sampleTime), c);
		}
		outputs[SAW_OUTPUT].setChannels(channels);
	}
};
