#pragma once
#include "plugin.hpp"

// doc:begin simd
struct SimdOsc : Module {
	enum InputId { PITCH_INPUT, INPUTS_LEN };
	enum OutputId { SINE_OUTPUT, OUTPUTS_LEN };
	simd::float_4 phase[4] = {};  // 16 voices in four groups of four lanes
	int activeChannels = 0;

	SimdOsc() {
		config(0, INPUTS_LEN, OUTPUTS_LEN, 0);
	}

	void process(const ProcessArgs& args) override {
		int channels = std::max(1, inputs[PITCH_INPUT].getChannels());
		// Voices that become active start from phase 0. A lane past `channels` in the last group keeps running
		// while inactive, and a voice that stopped holds its old phase: neither may carry over.
		for (int c = activeChannels; c < channels; c++)
			phase[c / 4].s[c % 4] = 0.f;
		activeChannels = channels;

		for (int c = 0; c < channels; c += 4) {
			// A mono cable gives all four lanes channel 0's voltage; a poly cable gives lanes past its count 0 V.
			simd::float_4 pitch = inputs[PITCH_INPUT].getPolyVoltageSimd<simd::float_4>(c);
			simd::float_4 freq = dsp::FREQ_C4 * dsp::exp2_taylor5(pitch);  // simd has no exp2(); this takes float_4
			phase[c / 4] += freq * args.sampleTime;
			phase[c / 4] -= simd::floor(phase[c / 4]);
			// Writes all four lanes; those past `channels` are outside the output's channel count.
			outputs[SINE_OUTPUT].setVoltageSimd(5.f * simd::sin(2.f * float(M_PI) * phase[c / 4]), c);
		}
		outputs[SINE_OUTPUT].setChannels(channels);
	}
};
// doc:end simd
