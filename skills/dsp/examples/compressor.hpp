// A feed-forward compressor: a peak or a mean-square (RMS) detector, the level in decibels, a static curve with a
// soft knee, then attack and release applied to the gain reduction. Written for this skill from the usual textbook structure; no code taken from elsewhere.
// Tested by tests.cpp. What a compressor must get right, and the alternatives: ../references/effects.md.
#pragma once
#include <cmath>

class Compressor {
    float thresholdDb = -20.0f, ratio = 4.0f, kneeDb = 6.0f, makeupDb = 0.0f;
    float attackCoef = 0.0f, releaseCoef = 0.0f;
    float reductionDb = 0.0f;       // smoothed, 0 or more
    float rmsCoef = 0.0f, meanSquare = 0.0f;

public:
    void setCurve(float thresholdDecibels, float ratioToOne, float kneeWidthDecibels, float makeupDecibels = 0.0f) {
        thresholdDb = thresholdDecibels;
        ratio = ratioToOne < 1.0f ? 1.0f : ratioToOne;
        kneeDb = kneeWidthDecibels < 0.0f ? 0.0f : kneeWidthDecibels;
        makeupDb = makeupDecibels;
    }
    // Each time is the time to cover 63% of a change of gain reduction, in decibels.
    void setTimes(float attackMs, float releaseMs, float sampleRate) {
        attackCoef = attackMs > 0.0f ? std::exp(-1.0f / (attackMs * 0.001f * sampleRate)) : 0.0f;
        releaseCoef = releaseMs > 0.0f ? std::exp(-1.0f / (releaseMs * 0.001f * sampleRate)) : 0.0f;
    }
    // 0 (the default): the detector is the magnitude of each sample. Otherwise the root of the mean square over
    // about this time, which reads a sine 3 dB below its peak and takes that time to notice anything.
    void setRmsTime(float ms, float sampleRate) {
        rmsCoef = ms > 0.0f ? std::exp(-1.0f / (ms * 0.001f * sampleRate)) : 0.0f;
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
        float inDb = 20.0f * std::log10(level > 1e-6f ? level : 1e-6f);     // silence must not reach log(0)
        float target = inDb - curve(inDb);
        float c = target > reductionDb ? attackCoef : releaseCoef;
        reductionDb = target + c * (reductionDb - target);
        if (reductionDb < 1e-6f) reductionDb = 0.0f;                         // ends the release: no subnormal tail
        return std::pow(10.0f, (makeupDb - reductionDb) * 0.05f);
    }
    float level(float x) {
        if (rmsCoef == 0.0f) return std::fabs(x);
        meanSquare = x * x + rmsCoef * (meanSquare - x * x);
        if (meanSquare < 1e-20f) meanSquare = 0.0f;                          // as for the release
        return std::sqrt(meanSquare);
    }
    float process(float x) { return x * gainFor(level(x)); }
    float gainReductionDb() const { return reductionDb; }
};
