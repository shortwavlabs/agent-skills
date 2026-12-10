# DSP patterns

Every code block here compiles against Rack SDK 2.6.6. The oscillator, filter, block adapter, envelope and SIMD
oscillator were built, and the behaviour stated for them was checked by tests linking `libRack` (see
[testing.md](testing.md)); the smoothing and helper snippets were only compiled. Module code assumes the
usual `#include "plugin.hpp"`, which includes `<rack.hpp>` and `using namespace rack;`.

## Levels and clipping are separate decisions

VCV's voltage standards: audio is about ±5 V (10 Vpp), CV is 0 to 10 V (unipolar) or ±5 V (bipolar), gates are
10 V, triggers are 10 V for 1 ms, and pitch is 1 V/oct. Read inputs with a Schmitt trigger (about 0.1 V low and
1 to 2 V high). Cables add one sample of delay, so ignore a clock for about 1 ms after a reset.

- **Nominal level** is a scaling choice: divide by 5 V to give a DSP core ±1, multiply by 5 V on the way out.
- **Clipping** is a sound. Rack has no ±5 V limit; do not clamp outputs there "for safety". If a gain stage can
  exceed the nominal range and the design calls for it, saturate deliberately (for example `std::tanh`) and say so.
  Hardware modules run from ±12 V rails, which limit their outputs to about ±11.7 V.
- Always replace NaN and infinity: `std::isfinite(out) ? out : 0.f`. A filter that can blow up should also reset.

## Pitch: 1 V/oct and semitone knobs

<!-- harness: src/Vco.hpp#pitch -->
```cpp
static float pitchToFreq(float semitones, float pitchCvVolts) {
	float pitchOctaves = semitones / 12.f + pitchCvVolts;
	return dsp::FREQ_C4 * std::exp2(pitchOctaves);
}
```

`dsp::FREQ_C4` is 261.6256 Hz, the pitch at 0 V and 0 semitones. +1 V and +12 semitones each double the
frequency; +9 semitones gives A4 = 440 Hz. For a knob stored in semitones and displayed in Hz, use display base
`std::exp2(1.f / 12.f)` and multiplier `dsp::FREQ_C4`: Rack displays `multiplier * base^value` when the base is
positive. `dsp::exp2_taylor5(x)` is a faster approximation that also works on `simd::float_4`.

## Oscillator with a MinBLEP saw, polyphonic

<!-- harness: src/Vco.hpp -->
```cpp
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

	static float pitchToFreq(float semitones, float pitchCvVolts) {
		float pitchOctaves = semitones / 12.f + pitchCvVolts;
		return dsp::FREQ_C4 * std::exp2(pitchOctaves);
	}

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
```

Why the MinBLEP arguments are what they are:

- `insertDiscontinuity(p, jump)` takes the position of the discontinuity relative to the current sample, in
  (-1, 0]; values outside are ignored. After `phase -= 1`, `phase` is how far past the wrap the oscillator is, and
  `phase / deltaPhase` is that distance in samples, so `p = -phase / deltaPhase`.
- `jump` is the value after the discontinuity minus the value before it. The naive saw `2 * phase - 1` goes from
  +1 to -1, so the jump is -2. A wrong sign doubles the step instead of cancelling it.
- `MinBlepGenerator<Z, O>` builds its table in the constructor, which allocates. Construct it with the module.
- Checked: the correction near each wrap is positive and at most about 2; output equals the naive saw more than
  32 samples after a wrap; energy outside the harmonics (1230 Hz saw at 48 kHz, Hann-windowed DFT) fell from
  -17.5 dB (naive) to -43.1 dB.

## Biquad filter: normalized cutoff and bounds

<!-- harness: src/Vcf.hpp -->
```cpp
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
```

`dsp::BiquadFilter::setParameters(type, f, Q, V)` takes `f` = cutoff / sample rate and requires `f < 0.5`; `V` is
the gain for shelving and peak types. Types: `LOWPASS_1POLE`, `HIGHPASS_1POLE`, `LOWPASS`, `HIGHPASS`, `LOWSHELF`,
`HIGHSHELF`, `BANDPASS`, `PEAK`, `NOTCH`. There is no `setSampleRate()`: recompute when the rate changes.

Measured with the SDK's float implementation (|H| at the cutoff of the `LOWPASS` type, which should equal Q):

| Normalized cutoff | Q 0.1 to 20 |
|---|---|
| 5e-4 to 0.49 | stable; worst error 0.027 dB |
| 2e-4, Q 20 | stable, but -3.6 dB off |
| 1e-5, Q 20 | unstable |

Below about 5e-4 (24 Hz at 48 kHz) use a different structure (for example a state-variable filter in double)
instead of pushing the biquad lower. A default-constructed `BiquadFilter` has non-finite coefficients until
`setParameters()` is called.

## Block processing and latency

FFT, convolution and neural models want blocks; Rack calls `process()` once per sample. Buffer, and report the
latency, because Rack does not compensate it.

<!-- harness: src/BlockAdapter.hpp -->
```cpp
#pragma once

// Runs a block process (FFT, convolution, neural network) inside Rack's per-sample process().
// Latency is exactly N samples: the output for input sample n leaves at sample n + N.
// The first N outputs are the zeros the output block starts with.
template <int N>
struct BlockAdapter {
	float in[N] = {};
	float out[N] = {};
	int pos = 0;

	template <typename ProcessBlock>
	float process(float x, ProcessBlock&& processBlock) {
		float y = out[pos];
		in[pos] = x;
		if (++pos == N) {
			// The whole block's work lands in this one call: size N for the worst call, not the average.
			processBlock(in, out, N);
			pos = 0;
		}
		return y;
	}

	void reset() {
		for (int i = 0; i < N; i++)
			in[i] = out[i] = 0.f;
		pos = 0;
	}

	static constexpr int latencySamples() {
		return N;
	}
};
```

<!-- harness: src/BlockFx.cpp#blockfx -->
```cpp
static const int BLOCK = 64;
BlockAdapter<BLOCK> block;

BlockFx() {
	config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
	configParam(DRIVE_PARAM, 0.f, 2.f, 1.f, "Drive");
	configInput(AUDIO_INPUT, "Audio");
	// Rack has no latency compensation: say it where the user sees it.
	configOutput(AUDIO_OUTPUT, "Audio")->description = "Delayed by 64 samples (block processing)";
}

void onReset(const ResetEvent& e) override {
	Module::onReset(e);
	block.reset();
}

void process(const ProcessArgs& args) override {
	float drive = params[DRIVE_PARAM].getValue();
	// Scale to the DSP core's nominal range: +/-5 V audio maps to +/-1.
	float x = inputs[AUDIO_INPUT].getVoltage() / 5.f;
	float y = block.process(x, [drive](const float* in, float* out, int n) {
		for (int i = 0; i < n; i++)
			out[i] = std::tanh(drive * in[i]);  // Saturation here is a design choice, not a safety clamp.
	});
	outputs[AUDIO_OUTPUT].setVoltage(5.f * y);
}
```

The adapter's latency is exactly N samples, and its first N outputs are zeros (checked with an identity block).
The block's whole cost lands in one call out of N, so size N against the worst call, not the average, and
benchmark it that way ([testing.md](testing.md#benchmarks)). For variable-rate cores see Rings and Sapphire in
[examples.md](examples.md).

## Envelope, gate and trigger handling

<!-- harness: src/Envelope.hpp#adsr -->
```cpp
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
```

<!-- harness: src/Envelope.hpp#envelope-process -->
```cpp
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
```

The end-of-release trigger comes from the release transition itself (`ended`), not from comparing stages before and
after the call: a gate shorter than the release can switch the stage from attack to release and finish the
release in the same call, so the stage is never seen as `RELEASE`.

Checked: with sustain 0 the release still ends; a retrigger during release rises from the current level; the
end-of-release trigger is high for exactly 48 samples at 48 kHz, also after a single high gate sample with a
10 ms attack and a 1 ms release (which the stage comparison missed); an unpatched level input reads as 10 V.

## Smoothing, slew and low-rate work

<!-- harness: tests/snippets.cpp#filters -->
```cpp
struct SmoothingExample {
	dsp::ExponentialFilter smoother;  // one-pole lag: process(deltaTime, target)
	dsp::SlewLimiter slew;            // rate limit in units per second
	dsp::RCFilter dcBlocker;          // one-pole RC pair; cutoff normalized to the sample rate
	dsp::ClockDivider lowRate;        // run expensive work every N samples

	SmoothingExample() {
		smoother.setTau(0.01f);          // 10 ms time constant (or setLambda(1 / tau))
		slew.setRiseFall(1000.f, 100.f); // rise 1000 V/s, fall 100 V/s
		lowRate.setDivision(32);
	}

	float process(float in, float target, float sampleTime) {
		float smoothed = smoother.process(sampleTime, target);
		float limited = slew.process(sampleTime, in);
		dcBlocker.setCutoffFreq(10.f * sampleTime);  // 10 Hz: cutoff Hz / sample rate
		dcBlocker.process(limited);                  // returns void: read lowpass() or highpass()
		if (lowRate.process()) {
			// update coefficients, meters, lights
		}
		return dcBlocker.highpass() * smoothed;
	}
};
```

`dsp::ClockDivider` reduces how often code runs; it is not a musical clock divider (count Schmitt-trigger edges
for that). Other helpers in `dsp`: `SchmittTrigger`, `BooleanTrigger`, `PulseGenerator`, `Timer`, `ClockDivider`,
`ExponentialFilter`, `PeakFilter`, `SlewLimiter`, `ExponentialSlewLimiter`, `RCFilter`, `BiquadFilter`,
`MinBlepGenerator`, `SampleRateConverter`, `RingBuffer`, `DoubleRingBuffer`, `RealFFT`, `ComplexFFT`, `Decimator`,
`Upsampler`, and the ODE steppers `stepEuler`, `stepRK2`, `stepRK4`. There is no `dsp::approxSin` or `dsp::approxCos`
(use `std::sin`, `simd::sin` or a table) and no `math::interpolateLog`.

## Small helpers

<!-- harness: tests/snippets.cpp#helpers -->
```cpp
void helpers(float x, float cv, float a, float b, float t) {
	float unit = math::rescale(cv, -5.f, 5.f, 0.f, 1.f);       // bipolar CV to 0..1 (not clamped)
	float bounded = math::clamp(x, -10.f, 10.f);
	float mix = math::crossfade(a, b, t);                       // a + (b - a) * t
	float fastHz = dsp::FREQ_C4 * dsp::exp2_taylor5(cv);       // fast 2^x approximation
	float curve = dsp::quadraticBipolar(x);                     // sign(x) * x^2, for attenuverter feel
	float safe = std::isfinite(x) ? x : 0.f;                    // never output NaN or infinity
	std::string label = string::f("%.2f V", x);                 // printf-style formatting
	(void) unit; (void) bounded; (void) mix; (void) fastHz; (void) curve; (void) safe; (void) label;
}
```

## Polyphony with SIMD

<!-- harness: src/SimdOsc.hpp#simd -->
```cpp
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
```

`getPolyVoltageSimd<float_4>(c)` broadcasts channel 0 to all four lanes when the cable is mono, and otherwise
reads channels `c` to `c + 3`, where channels past the cable's count read 0 V. Lanes past `channels` in the last
group are computed and written but lie outside the output's channel count; such a lane keeps running while
inactive, so `activeChannels` resets each voice's lane when it becomes active, as the polyphony rules require.

Checked: a mono cable gives all four lanes the same phase and the output one channel; five voices (a partial
second group) each follow their own pitch; after shrinking from six voices to three and growing back, voices 3
to 5 restart from phase 0 (without the reset, lane 3 had kept running and lanes 4 and 5 had kept old phases) while
voices 0 to 2 continue.

`simd` provides `float_4` arithmetic plus `pow`, `exp`, `log`, `sin`, `cos`, `tan`, `sqrt`, `floor`, `fmod`,
`clamp`, `ifelse`, `movemask` and comparisons; there is no `simd::exp2`. Voice-count rules are in
[realtime-patterns.md](realtime-patterns.md#polyphony).
