# Testing Rack plugins

Four levels, cheapest first. Each catches different mistakes; none replaces the others.

| Level | Needs | Catches |
|---|---|---|
| Host-free DSP tests | a C++ compiler and the SDK headers | wrong maths, instability, bad state handling |
| Module tests against `libRack` | the SDK | wrong use of ports, params, events, JSON and expanders |
| Rack lifecycle tests | a test framework that builds a Rack context | widget and event behaviour through Rack's own code |
| Smoke test in Rack | Rack installed | packaging, loading, construction in the real host ([build-and-install.md](build-and-install.md#smoke-test-in-a-disposable-profile)) |

## Host-free DSP tests

Keep DSP in headers or sources that do not include `<rack.hpp>`, and test them with ordinary executables. If a
DSP header needs a Rack helper, include only that SDK header (for example `dsp/common.hpp`), or copy the one-line
formula. Defining `RACK_HPP_INCLUDED` does not keep `rack.hpp` out: it uses `#pragma once`, not an include guard.

A runner that builds and runs each `tests/test_*.cpp` and fails if any test does:

```bash
#!/bin/bash
# Build and run each tests/test_*.cpp as its own executable. Exits nonzero if any test fails to build or run.
set -uo pipefail
: "${RACK_DIR:?set RACK_DIR to the Rack SDK}"
CXX=${CXX:-c++}
mkdir -p build/tests
status=0
for src in tests/test_*.cpp; do
	exe="build/tests/$(basename "$src" .cpp)"
	if ! "$CXX" -std=c++11 -O2 -Wall -Wextra -Isrc -I"$RACK_DIR/include" -I"$RACK_DIR/dep/include" -o "$exe" "$src"; then
		echo "BUILD FAILED: $src"
		status=1
		continue
	fi
	if "$exe"; then
		echo "PASS: $src"
	else
		echo "FAIL (exit $?): $src"
		status=1
	fi
done
exit $status
```

Checked with fixtures: a test executable returning 7 makes the runner print `FAIL (exit 7)` and exit 1; with all
tests passing it exits 0, and it ignored a libRack module test kept in `tests/module/`. Whatever runner a project
uses, check this once with a deliberately failing test. It builds only `tests/test_*.cpp` and does not link
`libRack`: keep module tests (next section) in `tests/module/`. The CI example runs it as
`RACK_DIR=../Rack-SDK ./tests/run.sh` ([ci-cd.md](ci-cd.md)).

What to test in DSP code: identity or known-answer cases; stability over long runs and at extreme parameters
(output stays finite); behaviour at 44.1, 48 and 96 kHz and after a sample-rate change; reset returning to the
initial state; and, for anything ported or optimized, comparison against a reference.

## Golden vectors

When the behaviour comes from a reference (an original implementation, a double-precision model, a circuit
simulation), generate its output once, store it with the generator script and the reference's version, and compare
with a stated tolerance. Robot Boy keeps `tests/shapes/reference.hpp` with the `make_reference.js` that produced it
([examples.md](examples.md)). Regenerate only deliberately, and review the diff.

## Module tests against libRack

A `Module` can be constructed and driven without a window or engine by linking the SDK's `libRack`. Simulate a
cable by setting `port.channels`, as the engine does; call `process()` with hand-made `ProcessArgs`; simulate an
expander flip the way the engine does after each frame. `ParamQuantity::getValue()`/`setValue()` and anything
using `APP` need a running Rack: test `params[id]` directly instead.

```cpp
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
```

```cpp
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
```

```cpp
static void testState() {
	Sampler s;
	s.mode = Sampler::MODE_LOOP;
	s.setSample("loop.wav");
	json_t* saved = s.dataToJson();

	Sampler restored;
	restored.dataFromJson(saved);
	CHECK(restored.mode == Sampler::MODE_LOOP);
	CHECK(restored.samplePath == "loop.wav");
	json_decref(saved);

	// Missing, mistyped and out-of-range fields keep the defaults; nothing crashes.
	const char* bad[] = {"{}", "{\"mode\": \"loop\", \"samplePath\": 3}", "{\"mode\": 7}", "{\"mode\": -1}", "{\"mode\": 1.5}", "[]"};
	for (const char* text : bad) {
		json_error_t err;
		json_t* j = json_loads(text, 0, &err);
		Sampler fresh;
		fresh.dataFromJson(j);
		CHECK(fresh.mode == Sampler::MODE_ONE_SHOT);
		CHECK(fresh.samplePath.empty());
		json_decref(j);
	}

	// The requested sample reaches the engine side through the loader.
	const SampleData* data = nullptr;
	for (int i = 0; i < 200 && !(data && !data->frames.empty()); i++) {
		data = restored.loader.adopt();
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	CHECK(data && data->frames.size() == 4800);

	restored.resetState();
	CHECK(restored.mode == Sampler::MODE_ONE_SHOT && restored.samplePath.empty());
}
```

```cpp
static void testExpander() {
	Host host;
	HostExpander exp;
	host.model = modelHost;
	exp.model = modelHostExpander;
	host.rightExpander.module = &exp;
	exp.leftExpander.module = &host;

	// One engine frame as Engine::stepBlock does it: every module, then cables, then the flips.
	auto frame = [&](int64_t f) {
		exp.process(argsAt(48000.f, f));
		host.process(argsAt(48000.f, f));
		for (Module* m : {(Module*) &host, (Module*) &exp}) {
			for (Module::Expander* x : {&m->leftExpander, &m->rightExpander}) {
				if (x->messageFlipRequested) {
					std::swap(x->producerMessage, x->consumerMessage);
					x->messageFlipRequested = false;
				}
			}
		}
	};

	exp.params[HostExpander::LEVEL_PARAM].setValue(0.25f);
	frame(0);
	CHECK(host.lastLevel == 1.f);  // frame 0 reads the initial consumer buffer
	exp.params[HostExpander::LEVEL_PARAM].setValue(0.5f);
	frame(1);
	CHECK(host.lastLevel == 0.25f);  // frame 0's value, one sample late
	CHECK(static_cast<HostMessage*>(host.rightExpander.consumerMessage)->frame == 1);  // flipped after frame 1
	frame(2);
	CHECK(host.lastLevel == 0.5f);

	// A neighbour of another model is ignored, whatever its buffer holds.
	host.rightExpander.module = &host;
	frame(3);
	CHECK(host.lastLevel == 1.f);
}
```

```cpp
int main() {
	testPitch();
	testMinBlep();
	testBiquad();
	testPolyphony();
	testState();
	testBlockLatency();
	testExpander();
	testLoaderOwnership();
	testEnvelope();
	std::printf("%d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
```

Keep these in `tests/module/` and build them against the plugin's object files (from `make`) and the SDK (macOS
shown; on Linux use `LD_LIBRARY_PATH`):

```bash
c++ -std=c++11 -stdlib=libc++ -O2 -Wall -Wextra -Wno-unused-parameter -Isrc -I$RACK_DIR/include -I$RACK_DIR/dep/include \
  -o build/module_tests tests/module/module_tests.cpp build/src/*.cpp.o -L$RACK_DIR -lRack
DYLD_LIBRARY_PATH=$RACK_DIR ./build/module_tests
```

This is how the skill's own examples were checked: 74 checks over pitch, MinBLEP, biquad bounds, polyphony, JSON
state, block latency, expander timing, loader ownership and the envelope.

## Rack lifecycle tests

To test widgets, menus and events through Rack's own code, a test binary must create a Rack context. Stoermelder
PackOne's framework (`src/test/FRAMEWORK.md`, see [examples.md](examples.md)) links the plugin library into Catch2
binaries with a `TestContext` and `createModule`/`createWidget` helpers. Adopt that only when module tests against
`libRack` cannot reach the behaviour.

## Benchmarks

```cpp
// Times Module::process() call by call. Every call must finish in time, so look past the mean: a block effect
// does a whole block's work in one call out of N, which shows up in the high percentiles. The maximum also
// includes the OS preempting the benchmark, so repeat runs before trusting it.
#include "plugin.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>

template <typename M>
static void bench(const char* name, int audioInput, int calls) {
	M module;
	Module::ProcessArgs args;
	args.sampleRate = 48000.f;
	args.sampleTime = 1.f / args.sampleRate;
	module.inputs[audioInput].channels = 1;  // as if a cable were connected
	module.outputs[0].channels = 1;
	std::vector<double> ns(calls);
	for (int i = 0; i < calls; i++) {
		module.inputs[audioInput].setVoltage(5.f * std::sin(0.01f * i));
		args.frame = i;
		auto t0 = std::chrono::steady_clock::now();
		module.process(args);
		auto t1 = std::chrono::steady_clock::now();
		ns[i] = std::chrono::duration<double, std::nano>(t1 - t0).count();
	}
	double mean = 0.0;
	for (double t : ns)
		mean += t / calls;
	std::sort(ns.begin(), ns.end());
	// One sample lasts 20833 ns at 48 kHz, shared by every module in the patch.
	std::printf("%-8s mean %6.1f ns  p99 %7.1f ns  p99.9 %7.1f ns  max %8.1f ns\n", name, mean,
		ns[calls * 99 / 100], ns[calls * 999 / 1000], ns.back());
}
```

Example output on an Apple Silicon Mac, built with `-O3`, 480000 calls each:

```text
BlockFx  mean   15.2 ns  p99    83.0 ns  p99.9   125.0 ns  max  15750.0 ns
Vcf      mean   14.0 ns  p99    42.0 ns  p99.9    42.0 ns  max  14667.0 ns
```

The block effect's p99 and p99.9 are its block calls (one in 64); the maximum is the OS, not the code (a second run
gave 11458 ns and 14750 ns). The clock's resolution here is about 42 ns, so time small modules in batches. For DSP
classes outside Rack, Google Benchmark works well (see Bogaudio in [examples.md](examples.md)).

## In CI

The CI example in [ci-cd.md](ci-cd.md) runs `tests/run.sh` before building packages. If the project has module
tests, add their build and run to that job (on Linux, after `make`, with `LD_LIBRARY_PATH=$RACK_DIR`), and check
that the step fails when a test fails.
