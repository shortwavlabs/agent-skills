Write `limiter.hpp`, a C++17 header with

```cpp
struct Limiter {
    void prepare(float sampleRate, float ceilingDb, float releaseMs);   // ceilingDb relative to 1.0, at most 0
    float process(float x);
    int latencySamples() const;                                          // by how many samples the output is late
};
```

a peak limiter for sample rates from 44.1 to 96 kHz. "Peak" means the largest sample: the peak of the waveform between
samples (true peak) is not asked for.

It will be compiled and measured, and must meet all of this:

- No output sample is above the ceiling in magnitude, for any input up to 24 dB over the ceiling: sines, steps, noise,
  bursts and single-sample spikes.
- A 1 kHz sine 6 dB over the ceiling comes out, once settled, with its peak within 0.5 dB of the ceiling and with less
  than 1% distortion.
- A signal whose samples all stay 6 dB or more under the ceiling comes out unchanged, later by `latencySamples()`.
- The latency is at most 10 ms.
- Release: after a 1 kHz sine 12 dB over the ceiling that lasts 300 ms and is followed by the same sine 12 dB under
  it, the time from the last loud sample leaving the limiter until the gain is within 1 dB of unity, and stays there,
  is `releaseMs`, within 20%.
- `process` allocates no memory, and the output is finite.

Also write `answer.txt`: what the latency buys, and how you made the release time come out as asked.
