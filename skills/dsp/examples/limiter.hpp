// A look-ahead peak limiter whose output never passes the ceiling, with no clipping of the waveform in the steady
// state. Written for this skill; no code taken from elsewhere. Tested by tests.cpp. Notes: ../references/effects.md.
//
// How: the gain each sample needs is min(1, ceiling / |x|). The smallest such gain over the next `lookahead`
// samples is held (a sliding minimum), given an exponential release, and averaged over the same length; the
// signal is delayed by `lookahead`. Every term of the average is at most the gain the delayed sample needs, so
// the product is at most the ceiling, and the average turns a step of gain into a ramp that ends when the peak
// arrives.
//
// What it is not: a true-peak limiter. It bounds the samples, not the waveform between them; a limiter for
// delivery measures an oversampled copy.
//
// Cost: the sliding minimum is a monotonic queue: about three comparisons a sample on average, and at most
// `lookahead` in one sample. Memory: four arrays of `lookahead`.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

class LookaheadLimiter {
    std::vector<float> delay, held, qValue;
    std::vector<uint64_t> qTime;
    size_t window = 1, pos = 0, qHead = 0, qCount = 0;
    uint64_t now = 0;
    double sum = 0.0;
    float ceiling = 1.0f, releaseCoef = 0.0f, released = 1.0f;

public:
    // Allocates: call it before audio starts. The latency is `lookaheadSamples`.
    void prepare(size_t lookaheadSamples, float releaseMs, float sampleRate) {
        window = lookaheadSamples ? lookaheadSamples : 1;
        delay.assign(window, 0.0f);
        held.assign(window, 1.0f);
        qValue.assign(window, 1.0f);
        qTime.assign(window, 0);
        releaseCoef = releaseMs > 0.0f ? std::exp(-1.0f / (releaseMs * 0.001f * sampleRate)) : 0.0f;
        clear();
    }
    void clear() {
        delay.assign(window, 0.0f);
        held.assign(window, 1.0f);
        pos = qHead = qCount = 0;
        now = 0;
        sum = (double)window;
        released = 1.0f;
    }
    void setCeiling(float linear) { ceiling = linear > 1e-6f ? linear : 1e-6f; }
    size_t latency() const { return window; }

    float process(float x) {
        if (!std::isfinite(x)) x = 0.0f;                      // NaN or infinity in must not poison the state
                                                              // (with -ffast-math a compiler may remove this test)
        float mag = std::fabs(x);
        float need = mag > ceiling ? ceiling / mag : 1.0f;

        // sliding minimum of `need` over the last `window` samples
        if (qCount && qTime[qHead] + window <= now) { qHead = (qHead + 1) % window; qCount--; }
        while (qCount && qValue[(qHead + qCount - 1) % window] >= need) qCount--;
        size_t tail = (qHead + qCount) % window;
        qValue[tail] = need;
        qTime[tail] = now++;
        qCount++;
        float lowest = qValue[qHead];

        // instant attack, exponential release: never above `lowest`
        released = lowest < released ? lowest : lowest + releaseCoef * (released - lowest);

        // The average of the `window` values before this one, as a running sum in double precision. Each of them
        // is a minimum over a stretch that contains the sample now leaving the delay.
        float gain = (float)(sum / (double)window);
        sum += (double)released - (double)held[pos];
        held[pos] = released;

        float delayed = delay[pos];                           // written `window` samples ago
        delay[pos] = x;
        pos = (pos + 1) % window;

        float y = delayed * gain;
        // The proof above is exact; a running sum and a product in floating point are not, by a few parts in 1e7.
        float lim = ceiling;
        return y > lim ? lim : y < -lim ? -lim : y;
    }
};
