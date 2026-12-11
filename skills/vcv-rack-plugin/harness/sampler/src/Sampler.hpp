#pragma once
#include "plugin.hpp"
#include "AsyncLoader.hpp"
#include <atomic>
#include <cstdio>
#include <vector>

// doc:begin sampledata
/** Immutable once published: the engine only reads it. */
struct SampleData {
	uint32_t generation = 0;
	float sampleRate = 48000.f;
	std::vector<float> frames;

	/** Runs on the loader's worker thread; nullptr when the file cannot be read. An empty path gives an empty
	sample (a clear). To need no decoder, this example reads raw 32-bit float mono files at 48 kHz; a real loader
	decodes WAV or FLAC here and takes the file's own sample rate. */
	static SampleData* load(const std::string& path) {
		SampleData* s = new SampleData;
		if (path.empty())
			return s;
		if (FILE* f = std::fopen(path.c_str(), "rb")) {
			float buffer[1024];
			size_t n;
			while ((n = std::fread(buffer, sizeof(float), 1024, f)) > 0)
				s->frames.insert(s->frames.end(), buffer, buffer + n);
			std::fclose(f);
		}
		if (s->frames.empty()) {
			delete s;
			return nullptr;
		}
		return s;
	}
};
// doc:end sampledata

/** Playback starts only on a trigger (a rising edge at TRIGGER or a press of PLAY) once the sample asked for last
is loaded. A trigger before then is ignored, and a gate held high through a load does not start it afterwards.
One-shot plays to the end and stops; loop repeats until the next trigger restarts it.
- A new sample, a clear or a reset silences the old sample at once; the new one waits for a trigger.
- Clear (and reset) forgets the path: nothing to play and nothing saved.
- A failed load keeps the path, so the patch still names the file, stays silent and reports the failure. */
struct Sampler : Module {
	// Released IDs are append-only: never reorder, remove or reuse them.
	enum ParamId { PLAY_PARAM, PARAMS_LEN };
	enum InputId { TRIGGER_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };
	// Values saved in patches: append new modes, never renumber.
	enum Mode { MODE_ONE_SHOT, MODE_LOOP, MODES_LEN };

	// Written by the UI (menu, reset, patch load) while the engine reads it: atomic.
	std::atomic<int> mode{MODE_ONE_SHOT};
	// UI thread only: menu actions, dataToJson(), dataFromJson(), onReset().
	std::string samplePath;
	// Engine thread only: process() is the one writer.
	uint32_t playingGeneration = 0;
	bool playing = false;
	double playhead = 0.0;
	dsp::SchmittTrigger trigger;

	AsyncLoader<SampleData> loader;

	Sampler() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configButton(PLAY_PARAM, "Play");
		configInput(TRIGGER_INPUT, "Trigger");
		configOutput(AUDIO_OUTPUT, "Audio");
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);  // keeps the default behaviour: params return to their defaults
		resetState();
	}

	/** Custom state only; params are reset by Module::onReset(). */
	void resetState() {
		mode.store(MODE_ONE_SHOT);
		clearSample();
	}

	void setSample(const std::string& path) {
		samplePath = path;
		loader.request(path);
	}

	void clearSample() {
		setSample("");
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "mode", json_integer(mode.load()));
		json_object_set_new(rootJ, "samplePath", json_string(samplePath.c_str()));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		// A missing, mistyped or out-of-range field keeps the current (default) value.
		json_t* modeJ = json_object_get(rootJ, "mode");
		if (json_is_integer(modeJ)) {
			json_int_t m = json_integer_value(modeJ);
			if (m >= 0 && m < MODES_LEN)
				mode.store((int) m);
		}
		json_t* pathJ = json_object_get(rootJ, "samplePath");
		if (json_is_string(pathJ))
			setSample(json_string_value(pathJ));
	}

	void process(const ProcessArgs& args) override {
		const SampleData* sample = loader.adopt();
		// Only the sample asked for last plays: nothing while a newer one loads, after a failure or after a clear.
		if (sample && sample->generation != loader.wantedGeneration())
			sample = nullptr;
		uint32_t generation = sample ? sample->generation : 0;
		if (generation != playingGeneration) {
			// Playback never carries over to another sample.
			playingGeneration = generation;
			playing = false;
			playhead = 0.0;
		}

		// Track edges even when nothing can play, so that a gate held high through a load is not a trigger later.
		bool triggered = trigger.process(inputs[TRIGGER_INPUT].getVoltage() + 10.f * params[PLAY_PARAM].getValue(), 0.1f, 1.f);
		if (triggered && sample && !sample->frames.empty()) {
			playing = true;
			playhead = 0.0;
		}

		float out = 0.f;
		if (playing) {
			size_t n = sample->frames.size();
			if (playhead >= n) {
				if (mode.load(std::memory_order_relaxed) == MODE_LOOP)
					playhead -= n * std::floor(playhead / n);
				else
					playing = false;
			}
			if (playing) {
				out = sample->frames[(size_t) playhead];
				// Play at the file's own rate whatever the engine's rate is.
				playhead += sample->sampleRate * args.sampleTime;
			}
		}
		outputs[AUDIO_OUTPUT].setVoltage(5.f * out);
	}
};
