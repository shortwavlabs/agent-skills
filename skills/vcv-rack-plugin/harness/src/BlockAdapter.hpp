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
