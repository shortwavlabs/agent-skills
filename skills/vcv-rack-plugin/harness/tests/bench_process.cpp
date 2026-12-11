// doc:begin bench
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
// doc:end bench

#include "../src/BlockFx.cpp"
#include "Vcf.hpp"

int main() {
	bench<BlockFx>("BlockFx", BlockFx::AUDIO_INPUT, 480000);
	bench<Vcf>("Vcf", Vcf::AUDIO_INPUT, 480000);
	return 0;
}
