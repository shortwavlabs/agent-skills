#pragma once
#include "plugin.hpp"

struct Vcf : Module {
	enum ParamId { CUTOFF_PARAM, Q_PARAM, PARAMS_LEN };
	enum InputId { CUTOFF_INPUT, AUDIO_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	dsp::BiquadFilter filter;
	dsp::ClockDivider coefficientDivider;
	float sampleRate = 48000.f;

	Vcf() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		// The value is in octaves around C4; the display is FREQ_C4 * 2^value Hz (32.7 Hz to 16.7 kHz).
		configParam(CUTOFF_PARAM, -3.f, 6.f, 2.f, "Cutoff", " Hz", 2.f, dsp::FREQ_C4);
		configParam(Q_PARAM, 0.5f, 10.f, M_SQRT1_2, "Q");
		configInput(CUTOFF_INPUT, "Cutoff (1 V/octave)");
		configInput(AUDIO_INPUT, "Audio");
		configOutput(AUDIO_OUTPUT, "Audio");
		configBypass(AUDIO_INPUT, AUDIO_OUTPUT);
		// Recomputing coefficients calls std::tan(): do it every 16 samples, not every sample.
		coefficientDivider.setDivision(16);
		// A default-constructed BiquadFilter has non-finite coefficients: set them before the first process().
		updateCoefficients();
	}

	static void setLowpass(dsp::BiquadFilter& f, float cutoffHz, float q, float sampleRate) {
		// setParameters() takes cutoff / sample rate, which must stay below 0.5 (Nyquist).
		// Below about 5e-4 (24 Hz at 48 kHz) the float coefficients lose accuracy at high Q,
		// and below about 3e-5 they can become unstable.
		float normalizedCutoff = clamp(cutoffHz / sampleRate, 5e-4f, 0.49f);
		// Q must be positive (setParameters() divides by it). The gain at the cutoff is Q, so bound it to the
		// resonance the design intends; 0.1..20 within the cutoff bounds above was checked stable and accurate.
		q = clamp(q, 0.1f, 20.f);
		f.setParameters(dsp::BiquadFilter::LOWPASS, normalizedCutoff, q, 1.f);
	}

	void updateCoefficients() {
		float octaves = params[CUTOFF_PARAM].getValue() + inputs[CUTOFF_INPUT].getVoltage();
		float cutoffHz = dsp::FREQ_C4 * std::exp2(octaves);
		setLowpass(filter, cutoffHz, params[Q_PARAM].getValue(), sampleRate);
	}

	void onSampleRateChange(const SampleRateChangeEvent& e) override {
		sampleRate = e.sampleRate;
		updateCoefficients();
	}

	void process(const ProcessArgs& args) override {
		if (coefficientDivider.process())
			updateCoefficients();
		// A monophonic filter sums a polyphonic audio input (VCV voltage standards).
		float in = inputs[AUDIO_INPUT].getVoltageSum();
		float out = filter.process(in);
		// A filter that can go unstable must not poison its state or its output.
		if (!std::isfinite(out)) {
			filter.reset();
			out = 0.f;
		}
		outputs[AUDIO_OUTPUT].setVoltage(out);
	}
};
