// A feed-forward compressor: a peak or a mean-square (RMS) detector, the level in decibels, a static curve with a
// soft knee, then attack and release applied to the gain reduction. Written for this skill from the usual textbook structure; no code taken from elsewhere.
// Tested by tests.cpp. What a compressor must get right, and the alternatives: ../references/effects.md.
//
// Contract
//   Prepare:   setTimes (and setRmsTime, if wanted) with the sample rate before use; without them attack and
//              release are instant. No allocation anywhere.
//   In audio:  every call is safe. The setters compute exp(): keep them out of the per-sample path.
//   Ranges:    ratio below 1 or not a number is 1 (no compression); knee below 0 or not a number is 0; a time or
//              sample rate that is zero, negative or not a number makes that time instant. Threshold and makeup
//              must be finite: they are not checked.
//   Samples:   a non-finite input sample gives a non-finite output for that sample; the state is not poisoned.
//   Rate:      any positive rate; tested at 48 kHz.
//   Threads:   one thread at a time. A setter called from another thread is a data race.
//   Not here:  parameter smoothing, look-ahead, a side-chain filter, more than one channel (use gainFor).
//              A reference for the structure, not a finished dynamics processor.
#pragma once
#include <cmath>

class Compressor {
    float thresholdDb = -20.0f, ratio = 4.0f, kneeDb = 6.0f, makeupDb = 0.0f;
    float attackCoef = 0.0f, releaseCoef = 0.0f;
    float reductionDb = 0.0f;       // smoothed, 0 or more
    float rmsCoef = 0.0f, meanSquare = 0.0f;
    static float coef(float ms, float sampleRate) {                  // 0 for anything that is not a positive time
        float n = ms * 0.001f * sampleRate;
        return n > 0.0f ? std::exp(-1.0f / n) : 0.0f;
    }

public:
    void setCurve(float thresholdDecibels, float ratioToOne, float kneeWidthDecibels, float makeupDecibels = 0.0f) {
        thresholdDb = thresholdDecibels;
        ratio = !(ratioToOne >= 1.0f) ? 1.0f : ratioToOne;
        kneeDb = !(kneeWidthDecibels >= 0.0f) ? 0.0f : kneeWidthDecibels;
        makeupDb = makeupDecibels;
    }
    // Each time is the time to cover 63% of a change of gain reduction, in decibels.
    void setTimes(float attackMs, float releaseMs, float sampleRate) {
        attackCoef = coef(attackMs, sampleRate);
        releaseCoef = coef(releaseMs, sampleRate);
    }
    // 0 (the default): the detector is the magnitude of each sample. Otherwise the root of the mean square over
    // about this time, which reads a sine 3 dB below its peak and takes that time to notice anything.
    void setRmsTime(float ms, float sampleRate) {
        rmsCoef = coef(ms, sampleRate);
    }
    void clear() { reductionDb = meanSquare = 0.0f; }

    // The static curve: output level for an input level, both in decibels.
    float curve(float inDb) const {
        float over = inDb - thresholdDb;
        if (2.0f * over <= -kneeDb) return inDb;
        if (2.0f * over >= kneeDb) return thresholdDb + over / ratio;
        float t = over + 0.5f * kneeDb;                               // inside the knee: a parabola joining the two lines
        return inDb + (1.0f / ratio - 1.0f) * t * t / (2.0f * kneeDb);
    }

    // The gain for one sample of side-chain level (a magnitude). For linked stereo, pass the larger of the two
    // channels and apply the gain to both.
    float gainFor(float level) {
        if (!(level > 1e-6f)) level = 1e-6f;                                // silence must not reach log(0); nor not-a-number
        if (level > 1e6f) level = 1e6f;                                     // nor infinity
        float inDb = 20.0f * std::log10(level);
        float target = inDb - curve(inDb);
        float c = target > reductionDb ? attackCoef : releaseCoef;
        reductionDb = target + c * (reductionDb - target);
        if (reductionDb < 1e-6f) reductionDb = 0.0f;                         // ends the release: no subnormal tail
        return std::pow(10.0f, (makeupDb - reductionDb) * 0.05f);
    }
    float level(float x) {
        if (rmsCoef == 0.0f) return std::fabs(x);
        meanSquare = x * x + rmsCoef * (meanSquare - x * x);
        if (!(meanSquare >= 1e-20f)) meanSquare = 0.0f;                      // as for the release; also clears not-a-number
        return std::sqrt(meanSquare);
    }
    float process(float x) { return x * gainFor(level(x)); }
    float gainReductionDb() const { return reductionDb; }
};
