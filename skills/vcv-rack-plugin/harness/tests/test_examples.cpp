// Host-free checks of the skill's examples. Links the plugin's object files and the SDK's libRack;
// no Rack window, engine or APP context. Engine behaviour (cables, expander flips) is simulated as
// src/engine/Engine.cpp does it at Rack 061ccf63 (v2.6.6).
#include "Vco.hpp"
#include "Vcf.hpp"
#include "Sampler.hpp"
#include "Expander.hpp"
#include "BlockAdapter.hpp"
#include "Envelope.hpp"
#include "SimdOsc.hpp"
#include <cstdio>
#include <string>
#include <cstdlib>
#include <complex>
#include <vector>

// doc:begin harness
static int passed = 0, failed = 0;
#define CHECK(cond) do { if (cond) passed++; else { failed++; std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); } } while (0)
#define CHECK_NEAR(a, b, tol) do { double a_ = (a), b_ = (b); if (std::fabs(a_ - b_) <= (tol)) passed++; else { failed++; \
	std::printf("FAIL %s:%d: %s = %.9g, expected %.9g +/- %g\n", __FILE__, __LINE__, #a, a_, b_, (double)(tol)); } } while (0)

static Module::ProcessArgs argsAt(float sampleRate, int64_t frame = 0) {
	Module::ProcessArgs a;
	a.sampleRate = sampleRate;
	a.sampleTime = 1.f / sampleRate;
	a.frame = frame;
	return a;
}

// The engine marks a port connected by giving it channels (Engine::addCable); setChannels() alone cannot.
static void connect(Port& p, int channels) {
	p.channels = channels;
}
// doc:end harness

// doc:begin test-pitch
static void testPitch() {
	CHECK_NEAR(Vco::pitchToFreq(0.f, 0.f), dsp::FREQ_C4, 1e-3);
	CHECK_NEAR(Vco::pitchToFreq(0.f, 1.f) / Vco::pitchToFreq(0.f, 0.f), 2.0, 1e-6);   // +1 V doubles
	CHECK_NEAR(Vco::pitchToFreq(12.f, 0.f) / Vco::pitchToFreq(0.f, 0.f), 2.0, 1e-6);  // +12 semitones doubles
	CHECK_NEAR(Vco::pitchToFreq(-12.f, 1.f), dsp::FREQ_C4, 1e-3);                     // they cancel
	CHECK_NEAR(Vco::pitchToFreq(9.f, 0.f), 440.0, 0.01);                              // A4

	// The display formula of ParamQuantity::getDisplayValue() (src/engine/ParamQuantity.cpp at the pin).
	Vco vco;
	ParamQuantity* pq = vco.getParamQuantity(Vco::PITCH_PARAM);
	CHECK(pq->displayBase > 0.f);
	CHECK_NEAR(std::pow(pq->displayBase, 12.f) * pq->displayMultiplier, 2 * dsp::FREQ_C4, 0.01);
	CHECK_NEAR(std::pow(pq->displayBase, 0.f) * pq->displayMultiplier, dsp::FREQ_C4, 1e-3);
	CHECK_NEAR(std::pow(pq->displayBase, 9.f) * pq->displayMultiplier, 440.0, 0.01);
}
// doc:end test-pitch

// Energy outside the harmonics of f0, relative to the total, from a Hann-windowed DFT.
static double aliasRatio(const std::vector<float>& x, double binsPerHarmonic) {
	size_t n = x.size();
	std::vector<double> w(n);
	for (size_t i = 0; i < n; i++)
		w[i] = x[i] * (0.5 - 0.5 * std::cos(2 * M_PI * i / n));
	double total = 0, alias = 0;
	for (size_t k = 1; k < n / 2; k++) {
		std::complex<double> s = 0;
		for (size_t i = 0; i < n; i++)
			s += w[i] * std::polar(1.0, -2 * M_PI * double((k * i) % n) / n);
		double e = std::norm(s);
		total += e;
		double h = k / binsPerHarmonic;
		if (std::fabs(h - std::round(h)) * binsPerHarmonic > 3)
			alias += e;
	}
	return alias / total;
}

static void testMinBlep() {
	const float sr = 48000.f, f0 = 1230.f;
	const float delta = f0 / sr;

	// Sign and size: at the wrap the correction must oppose the -2 jump.
	{
		Vco::Voice v;
		float prev = 0.f;
		bool checked = false;
		for (int i = 0; i < 200 && !checked; i++) {
			float before = v.phase;
			float out = v.process(delta);
			if (v.phase < before) {
				float naive = 2.f * v.phase - 1.f;
				float correction = out - naive;
				CHECK(correction > 0.5f);        // non-zero and opposing the downward jump
				CHECK(correction <= 2.05f);      // no more than the jump (plus Gibbs overshoot)
				CHECK(out > prev - 2.f);         // smaller drop than the naive saw's
				checked = true;
			}
			prev = out;
		}
		CHECK(checked);
	}

	// The correction is over 2 * Z = 32 samples after a wrap: the output then equals the naive saw.
	{
		Vco::Voice v;
		float d = 1.f / 400.f;  // one wrap every 400 samples
		int sinceWrap = -1;
		double maxDiff = 0;
		for (int i = 0; i < 2000; i++) {
			float before = v.phase;
			float out = v.process(d);
			if (v.phase < before)
				sinceWrap = 0;
			else if (sinceWrap >= 0)
				sinceWrap++;
			if (sinceWrap > 32)
				maxDiff = std::fmax(maxDiff, std::fabs(out - (2.f * v.phase - 1.f)));
		}
		CHECK(maxDiff < 1e-6);
	}

	// Aliasing: MinBLEP must remove most of the naive saw's inharmonic energy.
	{
		const size_t n = 4800;  // 10 Hz bins: harmonics of 1230 Hz fall every 123 bins
		Vco::Voice v;
		std::vector<float> blep(n), naive(n);
		for (int i = 0; i < 1000; i++)
			v.process(delta);
		for (size_t i = 0; i < n; i++) {
			blep[i] = v.process(delta);
			naive[i] = 2.f * v.phase - 1.f;
		}
		double rb = aliasRatio(blep, 123.0), rn = aliasRatio(naive, 123.0);
		std::printf("alias energy: naive %.1f dB, MinBLEP %.1f dB\n", 10 * std::log10(rn), 10 * std::log10(rb));
		CHECK(10 * std::log10(rn / rb) > 20.0);
	}
}

static void testBiquad() {
	// The constructor calls setParameters(LOWPASS, 0, 0, 1): K / Q is 0 / 0.
	dsp::BiquadFilter fresh;
	bool finite = std::isfinite(fresh.b[0]) && std::isfinite(fresh.a[0]) && std::isfinite(fresh.a[1]);
	std::printf("default-constructed BiquadFilter coefficients finite: %s\n", finite ? "yes" : "no");
	CHECK(!finite);

	// -3 dB at the cutoff for Q = 1/sqrt(2), whatever the sample rate.
	for (float sr : {44100.f, 48000.f, 96000.f}) {
		dsp::BiquadFilter f;
		Vcf::setLowpass(f, 1000.f, M_SQRT1_2, sr);
		CHECK_NEAR(20 * std::log10(f.getFrequencyResponse(1000.f / sr)), -3.0103, 0.01);
		CHECK_NEAR(f.getFrequencyResponse(1e-6f), 1.0, 1e-3);
	}

	// Stable, and exact at the cutoff (|H| = Q), everywhere inside the bounds setLowpass() applies.
	bool stable = true;
	double worstDb = 0;
	for (float fc = 5e-4f; fc <= 0.49f; fc *= 1.1f) {
		for (float q : {0.1f, 0.5f, 0.70710678f, 2.f, 8.f, 20.f}) {
			dsp::BiquadFilter f;
			f.setParameters(dsp::BiquadFilter::LOWPASS, fc, q, 1.f);
			double a1 = f.a[0], a2 = f.a[1];
			stable = stable && std::isfinite(a1) && std::isfinite(a2) && std::fabs(a2) < 1 && std::fabs(a1) < 1 + a2;
			std::complex<double> z = std::polar(1.0, -2 * M_PI * fc), z2 = z * z;
			std::complex<double> h = (double(f.b[0]) + double(f.b[1]) * z + double(f.b[2]) * z2) / (1.0 + a1 * z + a2 * z2);
			worstDb = std::fmax(worstDb, std::fabs(20 * std::log10(std::abs(h) / q)));
		}
	}
	std::printf("biquad within bounds: worst |H(fc)| error %.3f dB\n", worstDb);
	CHECK(stable);
	CHECK(worstDb < 0.05);
	// Outside them, the float design breaks down: this is why the lower clamp exists.
	dsp::BiquadFilter tooLow;
	tooLow.setParameters(dsp::BiquadFilter::LOWPASS, 1e-5f, 20.f, 1.f);
	CHECK(!(std::fabs(tooLow.a[1]) < 1.f && std::fabs(tooLow.a[0]) < 1.f + tooLow.a[1]));

	// The module tracks the engine's sample rate through the event.
	Vcf vcf;
	for (float sr : {44100.f, 96000.f}) {
		Module::SampleRateChangeEvent e;
		e.sampleRate = sr;
		e.sampleTime = 1.f / sr;
		vcf.onSampleRateChange(e);
		float cutoffHz = dsp::FREQ_C4 * 4.f;  // default 2 octaves above C4
		CHECK_NEAR(20 * std::log10(vcf.filter.getFrequencyResponse(cutoffHz / sr)), -3.0103, 0.01);
	}
}

static void testPolyphony() {
	const float sr = 48000.f;
	Vco vco;
	connect(vco.outputs[Vco::SAW_OUTPUT], 1);  // a cable on the output

	// Unpatched pitch input: one voice.
	vco.process(argsAt(sr));
	CHECK(vco.outputs[Vco::SAW_OUTPUT].getChannels() == 1);

	// Four voices from the primary input; a mono FM cable reaches all of them.
	connect(vco.inputs[Vco::PITCH_INPUT], 4);
	const float pitch[4] = {0.f, 1.f, 2.f, -1.f};
	for (int c = 0; c < 4; c++)
		vco.inputs[Vco::PITCH_INPUT].setVoltage(pitch[c], c);
	connect(vco.inputs[Vco::FM_INPUT], 1);
	vco.inputs[Vco::FM_INPUT].setVoltage(1.f);
	for (auto& v : vco.voices)
		v.reset();
	vco.activeChannels = 0;
	vco.process(argsAt(sr));
	CHECK(vco.outputs[Vco::SAW_OUTPUT].getChannels() == 4);
	for (int c = 0; c < 4; c++)
		CHECK_NEAR(vco.voices[c].phase, Vco::pitchToFreq(0.f, pitch[c] + 1.f) / sr, 1e-6);

	// A poly FM cable with fewer channels gives 0 V to the missing voices.
	connect(vco.inputs[Vco::FM_INPUT], 2);
	vco.inputs[Vco::FM_INPUT].setVoltage(1.f, 0);
	vco.inputs[Vco::FM_INPUT].setVoltage(1.f, 1);
	vco.inputs[Vco::FM_INPUT].setVoltage(0.f, 2);  // the engine zeroes channels above the cable's count
	vco.inputs[Vco::FM_INPUT].setVoltage(0.f, 3);
	for (int c = 0; c < 4; c++)
		vco.voices[c].reset();
	vco.process(argsAt(sr));
	CHECK_NEAR(vco.voices[1].phase, Vco::pitchToFreq(0.f, pitch[1] + 1.f) / sr, 1e-6);
	CHECK_NEAR(vco.voices[3].phase, Vco::pitchToFreq(0.f, pitch[3]) / sr, 1e-6);

	// Fewer voices: the output shrinks and setChannels() zeroes the dropped channels.
	for (int i = 0; i < 100; i++)
		vco.process(argsAt(sr));
	connect(vco.inputs[Vco::PITCH_INPUT], 2);
	vco.process(argsAt(sr));
	CHECK(vco.outputs[Vco::SAW_OUTPUT].getChannels() == 2);
	CHECK(vco.outputs[Vco::SAW_OUTPUT].getVoltage(3) == 0.f);
	// More voices again: the returning voices start clean, one sample in.
	connect(vco.inputs[Vco::PITCH_INPUT], 4);
	vco.process(argsAt(sr));
	CHECK_NEAR(vco.voices[3].phase, Vco::pitchToFreq(0.f, pitch[3]) / sr, 1e-6);
}

// doc:begin test-state
static void writeRaw(const std::string& path, float value, int frames) {
	std::vector<float> data(frames, value);
	FILE* f = std::fopen(path.c_str(), "wb");
	std::fwrite(data.data(), sizeof(float), data.size(), f);
	std::fclose(f);
}

// Acts as the engine thread until the sample asked for last is loaded or has failed.
static bool settle(Sampler& s) {
	for (int i = 0; i < 400; i++) {
		const SampleData* d = s.loader.adopt();
		if ((d && d->generation == s.loader.wantedGeneration()) || s.loader.failed())
			return true;
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	return false;
}

static void testState() {
	writeRaw("build/loop.raw", 0.5f, 100);
	Sampler s;
	s.mode.store(Sampler::MODE_LOOP);
	s.setSample("build/loop.raw");
	json_t* saved = s.dataToJson();

	Sampler restored;
	restored.dataFromJson(saved);
	CHECK(restored.mode.load() == Sampler::MODE_LOOP);
	CHECK(restored.samplePath == "build/loop.raw");
	json_decref(saved);

	// Missing, mistyped and out-of-range fields keep the defaults; nothing crashes.
	const char* bad[] = {"{}", "{\"mode\": \"loop\", \"samplePath\": 3}", "{\"mode\": 7}", "{\"mode\": -1}", "{\"mode\": 1.5}", "[]"};
	for (const char* text : bad) {
		json_error_t err;
		json_t* j = json_loads(text, 0, &err);
		Sampler fresh;
		fresh.dataFromJson(j);
		CHECK(fresh.mode.load() == Sampler::MODE_ONE_SHOT);
		CHECK(fresh.samplePath.empty());
		json_decref(j);
	}

	// The requested sample reaches the engine side through the loader.
	CHECK(settle(restored));
	const SampleData* data = restored.loader.adopt();
	CHECK(data && data->frames.size() == 100 && data->frames[0] == 0.5f);

	// Reset restores the defaults and clears the sample. Module::onReset() itself needs a running engine
	// (ParamQuantity::reset() goes through APP->engine), so the test calls the custom part directly.
	restored.resetState();
	CHECK(restored.mode.load() == Sampler::MODE_ONE_SHOT && restored.samplePath.empty());
}
// doc:end test-state

enum Gate { GATE_LOW, GATE_TRIGGER, GATE_HIGH };
struct Heard {
	int expected = 0;  // frames at 5 V times the expected sample value
	int other = 0;     // any other nonzero frame
};

// Runs the sampler at 48 kHz. GATE_TRIGGER: 0 V, then one frame at 10 V, then 0 V (so the edge is on frame 1).
static Heard listen(Sampler& s, int frames, float value, Gate gate) {
	Heard h;
	for (int i = 0; i < frames; i++) {
		bool high = gate == GATE_HIGH || (gate == GATE_TRIGGER && i == 1);
		s.inputs[Sampler::TRIGGER_INPUT].setVoltage(high ? 10.f : 0.f);
		s.process(argsAt(48000.f, i));
		float v = s.outputs[Sampler::AUDIO_OUTPUT].getVoltage();
		if (v == 5.f * value)
			h.expected++;
		else if (v != 0.f)
			h.other++;
	}
	return h;
}

static void testSamplerPlayback() {
	// Each file holds one distinct value, so the output says which sample is playing.
	const std::string a = "build/a.raw", b = "build/b.raw", c = "build/c.raw", late = "build/late.raw";
	writeRaw(a, 0.1f, 480);
	writeRaw(b, 0.2f, 480);
	writeRaw(c, 0.3f, 960);
	std::remove(late.c_str());
	Sampler s;
	Heard h;

	// Loaded is not playing: nothing sounds before a trigger.
	s.setSample(a);
	CHECK(settle(s));
	h = listen(s, 1000, 0.1f, GATE_LOW);
	CHECK(h.expected == 0 && h.other == 0);
	// One-shot: one trigger plays every frame once, then stops.
	h = listen(s, 1000, 0.1f, GATE_TRIGGER);
	CHECK(h.expected == 480 && h.other == 0);

	// A replacement after a completed one-shot, of the same length or longer, waits for a trigger and plays whole.
	s.setSample(b);
	CHECK(settle(s));
	h = listen(s, 1000, 0.2f, GATE_LOW);
	CHECK(h.expected == 0 && h.other == 0);
	h = listen(s, 1000, 0.2f, GATE_TRIGGER);
	CHECK(h.expected == 480 && h.other == 0);
	s.setSample(c);
	CHECK(settle(s));
	h = listen(s, 2000, 0.3f, GATE_LOW);
	CHECK(h.expected == 0 && h.other == 0);
	h = listen(s, 2000, 0.3f, GATE_TRIGGER);
	CHECK(h.expected == 960 && h.other == 0);

	// Loop repeats until the next trigger.
	s.mode.store(Sampler::MODE_LOOP);
	h = listen(s, 3000, 0.3f, GATE_TRIGGER);
	CHECK(h.expected == 2999 && h.other == 0);

	// Superseded: of two requests in a row only the later one ever plays, and the looping sample stops at once.
	s.setSample(b);
	s.setSample(a);
	h = listen(s, 1, 0.3f, GATE_LOW);
	CHECK(h.expected == 0 && h.other == 0);
	CHECK(settle(s));
	h = listen(s, 1000, 0.1f, GATE_TRIGGER);
	CHECK(h.expected == 999 && h.other == 0);

	// A failed load silences the old sample at once, keeps the path and reports the failure.
	s.setSample(late);
	h = listen(s, 1, 0.1f, GATE_LOW);
	CHECK(h.expected == 0 && h.other == 0);
	CHECK(settle(s) && s.loader.failed());
	CHECK(s.samplePath == late);
	// A trigger before the sample is ready is ignored...
	h = listen(s, 500, 0.1f, GATE_TRIGGER);
	CHECK(h.expected == 0 && h.other == 0);
	// ...and a gate held high while it loads does not start it afterwards.
	h = listen(s, 10, 0.4f, GATE_HIGH);
	writeRaw(late, 0.4f, 480);
	s.setSample(late);
	CHECK(settle(s) && !s.loader.failed());
	h = listen(s, 500, 0.4f, GATE_HIGH);
	CHECK(h.expected == 0 && h.other == 0);
	h = listen(s, 500, 0.4f, GATE_TRIGGER);
	CHECK(h.expected == 499 && h.other == 0);

	// Clear silences at once, forgets the path and leaves nothing to trigger.
	s.clearSample();
	h = listen(s, 500, 0.4f, GATE_TRIGGER);
	CHECK(h.expected == 0 && h.other == 0);
	CHECK(settle(s) && !s.loader.failed() && s.samplePath.empty());
	h = listen(s, 500, 0.4f, GATE_TRIGGER);
	CHECK(h.expected == 0 && h.other == 0);

	// Reset silences the old sample while its unload is still pending, and a trigger cannot rewind it.
	s.setSample(a);
	CHECK(settle(s));
	h = listen(s, 500, 0.1f, GATE_TRIGGER);
	CHECK(h.expected == 499);
	s.resetState();
	h = listen(s, 500, 0.1f, GATE_TRIGGER);
	CHECK(h.expected == 0 && h.other == 0);
	CHECK(s.mode.load() == Sampler::MODE_ONE_SHOT && s.samplePath.empty());
}

static void testBlockLatency() {
	BlockAdapter<64> b;
	bool ok = true;
	for (int n = 0; n < 1000; n++) {
		float y = b.process(float(n + 1), [](const float* in, float* out, int len) {
			for (int i = 0; i < len; i++)
				out[i] = in[i];
		});
		float expected = n < 64 ? 0.f : float(n + 1 - 64);
		ok = ok && y == expected;
	}
	CHECK(ok);
	CHECK(BlockAdapter<64>::latencySamples() == 64);
}

// doc:begin test-expander
static void testExpander() {
	Host host;
	HostExpander a, b;
	host.model = modelHost;
	a.model = b.model = modelHostExpander;
	host.id = 1;
	a.id = 2;
	b.id = 3;  // Rack gives every module in a patch its own id
	// What Engine_updateExpander_NoLock (block start) and removeModule (UI thread) set, minus the event.
	auto link = [&](HostExpander* right) {
		if (host.rightExpander.module)
			host.rightExpander.module->leftExpander.module = nullptr;
		host.rightExpander.module = right;
		if (right)
			right->leftExpander.module = &host;
	};
	// One engine frame as Engine_stepFrame does it at Rack 061ccf63: every module's process() (a bypassed module
	// runs processBypass() instead, which here does nothing), then the requested flips, then the frame advances.
	int64_t f = 0;
	HostExpander* bypassed = nullptr;
	auto frame = [&]() {
		for (HostExpander* e : {&a, &b})
			if (e != bypassed)
				e->process(argsAt(48000.f, f));
		host.process(argsAt(48000.f, f));
		for (Module* m : {(Module*) &host, (Module*) &a, (Module*) &b}) {
			for (Module::Expander* x : {&m->leftExpander, &m->rightExpander}) {
				if (x->messageFlipRequested) {
					std::swap(x->producerMessage, x->consumerMessage);
					x->messageFlipRequested = false;
				}
			}
		}
		f++;
		return host.lastLevel;
	};

	// Delivery is one frame late: frame 0 has no message yet, frame 1 reads what was written in frame 0.
	link(&a);
	a.params[HostExpander::LEVEL_PARAM].setValue(0.25f);
	CHECK(frame() == 1.f);
	a.params[HostExpander::LEVEL_PARAM].setValue(0.5f);
	CHECK(frame() == 0.25f);
	CHECK(frame() == 0.5f);

	// Same-model replacement: b takes a's place between blocks. a's last message is still in the buffer, with the
	// right frame number, but b did not write it.
	b.params[HostExpander::LEVEL_PARAM].setValue(0.75f);
	link(&b);
	CHECK(frame() == 1.f);
	CHECK(frame() == 0.75f);

	// Disconnect and reconnect: the buffer holds b's message from before; b's new level arrives one frame later.
	link(nullptr);
	CHECK(frame() == 1.f);
	CHECK(frame() == 1.f);
	b.params[HostExpander::LEVEL_PARAM].setValue(0.4f);
	link(&b);
	CHECK(frame() == 1.f);
	CHECK(frame() == 0.4f);

	// Sender bypass: the message written in the frame before still arrives, then the level returns to neutral.
	bypassed = &b;
	CHECK(frame() == 0.4f);
	CHECK(frame() == 1.f);
	CHECK(frame() == 1.f);
	bypassed = nullptr;
	CHECK(frame() == 1.f);
	CHECK(frame() == 0.4f);

	// A neighbour of another model is ignored, whatever its buffer holds.
	host.rightExpander.module = &host;
	CHECK(frame() == 1.f);
}
// doc:end test-expander

// Ownership stress test of AsyncLoader: objects are destroyed off the engine thread, none leak,
// and the engine ends on the newest request.
struct Heavy {
	static std::atomic<int> alive, destroyedOnEngine;
	static std::atomic<std::thread::id> engineThread;
	uint32_t generation = 0;
	std::vector<float> data;
	Heavy() : data(1 << 14, 1.f) { alive++; }
	~Heavy() {
		alive--;
		if (std::this_thread::get_id() == engineThread.load())
			destroyedOnEngine++;
	}
	static Heavy* load(const std::string& path) {
		std::this_thread::sleep_for(std::chrono::microseconds(std::rand() % 1500));
		return path == "fail" ? nullptr : new Heavy;
	}
};
std::atomic<int> Heavy::alive{0}, Heavy::destroyedOnEngine{0};
std::atomic<std::thread::id> Heavy::engineThread{std::thread::id()};

static void testLoaderOwnership() {
	uint32_t lastGeneration = 0, adoptions = 0;
	bool monotonic = true;
	{
		AsyncLoader<Heavy> loader;
		std::atomic<bool> stop{false};
		std::thread engine([&] {
			Heavy::engineThread = std::this_thread::get_id();
			while (!stop) {
				const Heavy* h = loader.adopt();
				if (h && h->generation != lastGeneration) {
					monotonic = monotonic && h->generation > lastGeneration;
					lastGeneration = h->generation;
					adoptions++;
				}
			}
		});
		for (int i = 0; i < 400; i++) {
			loader.request(i % 50 == 49 ? "fail" : "sample.wav");
			std::this_thread::sleep_for(std::chrono::microseconds(std::rand() % 700));
		}
		loader.request("last.wav");  // request 401
		std::this_thread::sleep_for(std::chrono::milliseconds(200));
		stop = true;
		engine.join();
	}
	std::printf("loader: %u adoptions, final generation %u\n", adoptions, lastGeneration);
	CHECK(monotonic);
	CHECK(lastGeneration == 401);
	CHECK(Heavy::alive == 0);
	CHECK(Heavy::destroyedOnEngine == 0);
}

static void testEnvelope() {
	const float sr = 48000.f;
	Envelope env;
	connect(env.outputs[Envelope::EOC_OUTPUT], 1);
	env.params[Envelope::ATTACK_PARAM].setValue(0.01f);
	env.params[Envelope::DECAY_PARAM].setValue(0.01f);
	env.params[Envelope::SUSTAIN_PARAM].setValue(0.f);   // the old cookbook's release never ended here
	env.params[Envelope::RELEASE_PARAM].setValue(0.01f);
	connect(env.inputs[Envelope::GATE_INPUT], 1);
	connect(env.inputs[Envelope::AUDIO_INPUT], 1);
	env.inputs[Envelope::AUDIO_INPUT].setVoltage(5.f);

	env.inputs[Envelope::GATE_INPUT].setVoltage(10.f);
	for (int i = 0; i < 240; i++) env.process(argsAt(sr));          // 5 ms into a 10 ms attack
	CHECK_NEAR(env.adsr.level, 0.5f, 0.01f);
	// Unpatched level CV reads 10 V: the VCA passes env * audio.
	CHECK_NEAR(env.outputs[Envelope::VCA_OUTPUT].getVoltage(), env.adsr.level * 5.f, 1e-5);

	env.inputs[Envelope::GATE_INPUT].setVoltage(0.f);
	env.process(argsAt(sr));
	CHECK(env.adsr.stage == Adsr::RELEASE);
	float released = env.adsr.level;
	env.inputs[Envelope::GATE_INPUT].setVoltage(10.f);                // retrigger during release
	env.process(argsAt(sr));
	CHECK(env.adsr.stage == Adsr::ATTACK);
	CHECK(env.adsr.level > released && env.adsr.level < released + 0.01f);  // no jump to 0

	env.inputs[Envelope::GATE_INPUT].setVoltage(0.f);
	int idleAt = -1, pulseSamples = 0;
	for (int i = 0; i < 4800; i++) {
		env.process(argsAt(sr));
		if (idleAt < 0 && env.adsr.stage == Adsr::IDLE) idleAt = i;
		if (env.outputs[Envelope::EOC_OUTPUT].getVoltage() == 10.f) pulseSamples++;
	}
	CHECK(idleAt > 0 && idleAt < 600);                                  // release ends with sustain 0
	CHECK(env.adsr.level == 0.f);
	CHECK(pulseSamples == 48);                                          // 1 ms at 48 kHz

	// A gate shorter than the release: one high sample at 48 kHz, 10 ms attack, 1 ms release. The release starts and
	// finishes on the first low sample, and the end-of-release trigger still fires.
	{
		Envelope e;
		connect(e.outputs[Envelope::EOC_OUTPUT], 1);
		connect(e.inputs[Envelope::GATE_INPUT], 1);
		e.params[Envelope::ATTACK_PARAM].setValue(0.01f);
		e.params[Envelope::RELEASE_PARAM].setValue(0.001f);
		int pulse = 0;
		for (int i = 0; i < 200; i++) {
			e.inputs[Envelope::GATE_INPUT].setVoltage(i == 0 ? 10.f : 0.f);
			e.process(argsAt(sr));
			if (i == 1)
				CHECK(e.adsr.stage == Adsr::IDLE);
			if (e.outputs[Envelope::EOC_OUTPUT].getVoltage() == 10.f)
				pulse++;
		}
		CHECK(pulse == 48);
	}

	connect(env.inputs[Envelope::LEVEL_INPUT], 1);
	env.inputs[Envelope::LEVEL_INPUT].setVoltage(5.f);
	env.inputs[Envelope::GATE_INPUT].setVoltage(10.f);
	for (int i = 0; i < 2000; i++) env.process(argsAt(sr));           // through attack and decay to sustain 0
	env.params[Envelope::SUSTAIN_PARAM].setValue(1.f);
	env.process(argsAt(sr));
	CHECK_NEAR(env.outputs[Envelope::VCA_OUTPUT].getVoltage(), 0.5f * 5.f, 1e-5);  // 5 V level CV = half
}

// Expected phase of a voice after n samples from 0, computed as SimdOsc does in single precision.
static float simdPhase(float pitch, int n, float sr) {
	float freq = dsp::FREQ_C4 * dsp::exp2_taylor5(pitch);
	float p = 0.f;
	for (int i = 0; i < n; i++) {
		p += freq * (1.f / sr);
		p -= std::floor(p);
	}
	return p;
}

static void testSimdPolyphony() {
	const float sr = 48000.f;
	Input* in;
	{
		// A mono cable reaches every lane of the group, and the output still carries one channel.
		SimdOsc osc;
		connect(osc.outputs[SimdOsc::SINE_OUTPUT], 1);
		connect(osc.inputs[SimdOsc::PITCH_INPUT], 1);
		osc.inputs[SimdOsc::PITCH_INPUT].setVoltage(1.f);
		osc.process(argsAt(sr));
		for (int lane = 0; lane < 4; lane++)
			CHECK_NEAR(osc.phase[0].s[lane], simdPhase(1.f, 1, sr), 1e-7);
		CHECK(osc.outputs[SimdOsc::SINE_OUTPUT].getChannels() == 1);
	}

	SimdOsc osc;
	in = &osc.inputs[SimdOsc::PITCH_INPUT];
	connect(osc.outputs[SimdOsc::SINE_OUTPUT], 1);
	auto pitch = [](int c) { return 0.1f * (c + 1); };

	// A partial group: five voices fill lanes 0..3 and lane 0 of the second group.
	connect(*in, 5);
	for (int c = 0; c < 5; c++)
		in->setVoltage(pitch(c), c);
	for (int i = 0; i < 100; i++)
		osc.process(argsAt(sr));
	CHECK(osc.outputs[SimdOsc::SINE_OUTPUT].getChannels() == 5);
	for (int c = 0; c < 5; c++) {
		CHECK_NEAR(osc.phase[c / 4].s[c % 4], simdPhase(pitch(c), 100, sr), 1e-4);
		CHECK_NEAR(osc.outputs[SimdOsc::SINE_OUTPUT].getVoltage(c),
			5.f * std::sin(2.f * float(M_PI) * osc.phase[c / 4].s[c % 4]), 1e-3);
	}

	// Shrink from six voices to three across the group boundary, then back to six. Lane 3 kept running while
	// inactive and lanes 4 and 5 held their phase: all three must restart from 0, the others continue.
	in->setChannels(6);
	in->setVoltage(pitch(5), 5);
	for (int i = 0; i < 50; i++)
		osc.process(argsAt(sr));
	in->setChannels(3);  // as the engine does: channels 3..5 now read 0 V
	for (int i = 0; i < 50; i++)
		osc.process(argsAt(sr));
	CHECK(osc.outputs[SimdOsc::SINE_OUTPUT].getChannels() == 3);
	in->setChannels(6);
	for (int c = 3; c < 6; c++)
		in->setVoltage(pitch(c), c);
	osc.process(argsAt(sr));
	CHECK(osc.outputs[SimdOsc::SINE_OUTPUT].getChannels() == 6);
	for (int c = 0; c < 3; c++)
		CHECK_NEAR(osc.phase[c / 4].s[c % 4], simdPhase(pitch(c), 201, sr), 1e-4);
	for (int c = 3; c < 6; c++)
		CHECK_NEAR(osc.phase[c / 4].s[c % 4], simdPhase(pitch(c), 1, sr), 1e-7);
}

// doc:begin main
int main() {
	testPitch();
	testMinBlep();
	testBiquad();
	testPolyphony();
	testState();
	testSamplerPlayback();
	testBlockLatency();
	testExpander();
	testLoaderOwnership();
	testEnvelope();
	testSimdPolyphony();
	std::printf("%d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
// doc:end main
