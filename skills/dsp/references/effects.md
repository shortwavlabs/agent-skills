# Effects

Audio effect algorithms in C/C++. Covers delay, reverb, dynamics processing, modulation, distortion, lo-fi, stereo processing, and convolution.

## Table of Contents

1. [Delay Lines](#delay-lines)
2. [Reverb](#reverb)
3. [Dynamics (Compressor/Limiter)](#dynamics-compressorlimiter)
4. [Modulation (Phaser/Wah/Vibe)](#modulation-phaserwahvibe)
5. [Waveshaping / Distortion](#waveshaping--distortion)
6. [Lo-Fi / Bit Crushing](#lo-fi--bit-crushing)
7. [Stereo Processing](#stereo-processing)
8. [Dynamic Convolution](#dynamic-convolution)
9. [Fold-Back Distortion](#fold-back-distortion)

---

## Delay Lines

### Simple Static Delay

Circular buffer with write-then-read indexing.

```cpp
class SimpleDelay {
    std::vector<float> buffer;
    int index = 0;
public:
    SimpleDelay(int delaySamples) : buffer(delaySamples, 0.0f) {}
    float process(float input) {
        float output = buffer[index];
        buffer[index] = input;
        index = (index + 1) % (int)buffer.size();
        return output;
    }
};
```

### Feedback Delay with Interpolation

A delay whose time can be set between samples, read with cubic Hermite interpolation. Two things the interpolation
does not do:

- **Changing the delay time shifts the pitch** of what is read, by the rate of change: a delay shortening by 10% of a
  second each second plays back 10% sharp (the Doppler effect; this is how vibrato and chorus work). To change the
  time without a pitch sweep, crossfade between two read positions instead of moving one.
- **A step in the delay time is a click.** The class below smooths the time it is given; set `smoothing` for how fast.

Inside a feedback loop the choice of interpolator also sets how fast high partials decay:
see [fractional-delay.md](fractional-delay.md).

```cpp
class FeedbackDelay {
    std::vector<float> buffer;
    int writeIndex = 0;
    float delayTime = 0.5f;    // 0..1 normalized: the target
    float feedback = 0.5f;     // 0..1
    float smoothed = 0.5f;     // the delay time in use, following delayTime
    float smoothing = 0.0005f; // per-sample step toward the target; 0.0005 is about 40 ms at 48 kHz
public:
    FeedbackDelay(int maxDelaySamples) : buffer(maxDelaySamples, 0.0f) {}

    float process(float input) {
        int bufSize = (int)buffer.size();
        // Fractional read position, from the smoothed time
        smoothed += smoothing * (delayTime - smoothed);
        float readPos = writeIndex - smoothed * bufSize;
        if (readPos < 0) readPos += bufSize;

        int i0 = (int)readPos;
        int im1 = (i0 - 1 + bufSize) % bufSize;
        int i1 = (i0 + 1) % bufSize;
        int i2 = (i0 + 2) % bufSize;
        float frac = readPos - i0;

        // Cubic Hermite interpolation
        float y0 = buffer[i0];
        float y_1 = buffer[im1], y1 = buffer[i1], y2 = buffer[i2];
        float c0 = y0;
        float c1 = 0.5f * (y1 - y_1);
        float c2 = y_1 - 2.5f * y0 + 2.0f * y1 - 0.5f * y2;
        float c3 = 0.5f * (y2 - y_1) + 1.5f * (y0 - y1);
        float output = ((c3 * frac + c2) * frac + c1) * frac + c0;

        // Write with feedback
        buffer[writeIndex] = input + output * feedback;
        writeIndex = (writeIndex + 1) % bufSize;

        return output;
    }
};
```

---

## Reverb

### Reverberation Techniques Overview

| Approach | Quality | CPU | Notes |
|----------|---------|-----|-------|
| Schroeder (parallel combs + series allpass) | Low | Low | Metallic on transients |
| Nested allpass (Gardner) | Medium | Low-Med | Allpass within allpass delay line |
| Dattorro "figure-8" feedback | High | Medium | 4 allpass reverbs, modulated delays, based on Lexicon |
| Feedback Delay Networks (FDN) | High | Medium | Modulating delay lines + feedback matrices |
| Waveguide (Julius Smith) | High | Medium | Equivalent to FDN, nice sound |
| Convolution | Best | High | Inflexible, computationally expensive |

FDN and waveguide approaches are the best algorithmic options.

### Delay Time Calculation for Reverb Diffusion

Calculates delay times and feedback gains for parallel diffuse delays from a base time and RT60.

```cpp
struct DiffusionLine {
    float delayMs;
    float gain;
};

std::vector<DiffusionLine> calculateDiffusionLines(
    int numLines, float baseTimeMs, float baseGain) {
    std::vector<DiffusionLine> lines(numLines);
    float revTime = -3.0f * baseTimeMs / log10f(baseGain);

    for (int n = 0; n < numLines; n++) {
        lines[n].delayMs = baseTimeMs / powf(2.0f, (float)n / numLines);
        lines[n].gain = powf(10.0f, -(3.0f * lines[n].delayMs) / revTime);
    }
    return lines;
}
```

---

## Dynamics (Compressor/Limiter)

### RMS Compressor with Attack/Release

A complete, tested compressor is in [`../examples/compressor.hpp`](../examples/compressor.hpp): a peak detector or a
mean-square one (so a unit sine reads 0.707), the gain computed in decibels (so the static curve is the ratio line at
any level, and the gain can never turn negative), separate attack and release on the gain reduction, and an optional
soft knee. It is written for this skill from the usual feed-forward structure, not adapted from the archive.

Choices, and what each trades:

| Choice | Take it when | Price |
|---|---|---|
| Peak detector | Peaks must be caught: protection, limiting, fast material | Reads 3 dB above RMS on a sine, more on transients; low notes modulate the gain within a cycle unless the release is slow |
| Mean-square (RMS) detector | Level should follow loudness: buses, programme material | Its averaging time is a delay before anything happens; a window shorter than the lowest period ripples |
| Smoothing the reduction in decibels (as here) | Attack and release should take the same time whatever the depth | A `log10` and a `pow` per sample, or per block with interpolation of the gain |
| Smoothing the linear gain | The cheapest path matters most | Times vary with depth of reduction |
| Soft knee | The onset of compression should not be audible as a corner | A wider stretch of levels is touched |
| Feedback topology (detector after the gain) | Emulating older hardware | The ratio is limited and the times depend on the ratio; not in the example |

The table is design reasoning of the usual kind, not a set of measurements made for this skill.

To check one: hold a steady level and read the reduction against `(1 - 1/ratio) * (level - threshold)`; step the
level and time the reduction to 63%; run silence for a long time and confirm the state ends at zero and the output is
finite; feed levels below the threshold and confirm the gain is exactly one. The example's tests do each.

The paper usually cited for this structure is Giannoulis, Massberg and Reiss, "Digital Dynamic Range Compressor
Design", J. Audio Eng. Soc., 2012. It is named for further reading; it was not read for this skill.

The block this section used to carry, after the MusicDSP entry "Simple Compressor class (C++)", had two defects worth
recognising in other code: its detector was a rectified average under the name RMS, and its gain was a straight line
in linear amplitude (`1 - slope * (env - threshold)`), which is not a ratio and goes negative far enough above the
threshold.

### Lookahead Limiter

A complete, tested limiter is in [`../examples/limiter.hpp`](../examples/limiter.hpp). What it has to get right:

- **The gain must be down before the peak arrives.** Delay the audio by the look-ahead; compute the gain each sample
  needs; hold the *lowest* needed gain over the look-ahead window (a sliding minimum); then smooth that held gain with
  a filter no longer than the window. A smoothing filter that is still falling when the peak arrives lets it through.
- **A sliding minimum must not scan the window for every sample.** A monotonic queue costs a constant amount per
  sample on average and a bounded amount at worst.
- **Sample peaks are not true peaks.** Limiting samples to the ceiling leaves the reconstructed waveform free to
  exceed it between samples (by 3 dB for a sine at a quarter of the sample rate with the worst phase). A true-peak
  limiter measures on an oversampled copy (the usual reference for the measure is ITU-R BS.1770, named here and not
  read for this skill). State which one a limiter is.
- **The look-ahead is latency.** It is reported to the host, and it is the reason a limiter does not belong in a
  monitoring path that must feel immediate. Without look-ahead the choice is between overshoot and distortion: an
  instant gain change is a clipper by another name.
- **Release time needs a definition.** "Time constant of a one-pole" and "time to recover to within 1 dB" differ by a
  factor that depends on the depth of reduction; say which is meant and measure it.

The block this section used to carry scanned the whole window per sample and let a 24 dB burst through 12 dB over the
ceiling; it was replaced, not repaired.

---

## Modulation (Phaser/Wah/Vibe)

### Phaser (6-Stage Allpass)

```cpp
class Phaser {
    static constexpr int kStages = 6;
    float allpassState[kStages] = {};
    float lfoPhase = 0;
    float depth = 0.5f, feedback = 0.7f;
    float lfoFreq = 0.5f;    // Hz
    float minFreq = 200.0f;   // Hz
    float maxFreq = 800.0f;   // Hz
    float sampleRate;
    float previousOutput = 0;
    static constexpr float kDenorm = 1e-25f;
public:
    void init(float sr) { sampleRate = sr; }

    float process(float input) {
        // LFO
        lfoPhase += lfoFreq / sampleRate;
        if (lfoPhase >= 1.0f) lfoPhase -= 1.0f;
        float lfoValue = 0.5f * (sinf(2.0f * M_PI * lfoPhase) + 1.0f);
        float freq = minFreq + (maxFreq - minFreq) * lfoValue;

        // Allpass coefficient from frequency
        float v = freq / sampleRate;
        float a1 = (1.0f - v) / (1.0f + v);

        // Process through 6 allpass stages
        float output = input + feedback * previousOutput;
        for (int i = 0; i < kStages; i++) {
            float tmp = output;
            output = -a1 * output + allpassState[i] + kDenorm;
            allpassState[i] = a1 * output + tmp;
        }
        previousOutput = output;

        // Mix dry/wet
        return input + depth * (output - input);
    }
};
```

---

## Waveshaping / Distortion

### Bram de Jong Waveshaper

Musical distortion with controllable hardness. `a` ranges from 1 (soft) to infinity (hard).

```cpp
float waveshaper(float x, float a) {
    // x in [-1..1], a = distortion (1..inf)
    return x * (fabsf(x) + a) / (x * x + (a - 1.0f) * fabsf(x) + 1.0f);
}
```

### Soft Saturation (Piecewise)

```cpp
float softSaturation(float in, float a) {
    // a in [0..1) controls knee point; odd-symmetric: negative inputs mirror positive ones
    float x = fabsf(in), y;
    if (x < a) y = x;
    else if (x > 1.0f) y = (a + 1.0f) / 2.0f;
    else y = a + (x - a) / (1.0f + powf((x - a) / (1.0f - a), 2.0f));
    return copysignf(y, in);
}
// Normalize: output *= 2.0f / (a + 1.0f);
```

### Variable-Hardness Clipping

```cpp
float variableClip(float x, float k) {
    // k >= 1: k=1 is soft, k=infinity is hard clipping.
    // Normalised to reach 1 at an input of 1, so the input is clamped: beyond 1 the bare curve exceeds 1.
    x = std::clamp(x, -1.0f, 1.0f);
    return tanhf(x * k) / tanhf(k);
}
// Fast approximation (atan shape), with the same clamp:
float fastVariableClip(float x, float shape) {
    x = std::clamp(x, -1.0f, 1.0f);
    float inv_shape = 1.0f / atanf(shape);
    return inv_shape * atanf(x * shape);
}
```

### Polynomial Waveshaper (3rd harmonic)

```cpp
float polynomialDistort(float in) {
    // Adds a 3rd harmonic to a sinusoid input (an odd curve makes no 2nd)
    // Requires 3x oversampling for alias-free operation
    return 1.5f * in - 0.5f * in * in * in;
}
```

### Gloubi-Boulga Waveshaper

Complex waveshaper with rich harmonic content.

```cpp
float gloubiBoulga(float input) {
    double x = input * 0.686306;
    double a = 1.0 + exp(sqrt(fabs(x)) * -0.75);
    return (float)((exp(x) - exp(-x * a)) / (exp(x) + exp(-x)));
}
// Fast approximation: x - 0.15*x^2 - 0.15*x^3
```

---

## Lo-Fi / Bit Crushing

### Decimator (Bit Depth + Sample Rate Reduction)

```cpp
class Decimator {
    float y = 0, cnt = 0;
    float rate;     // 0..1, 1 = original sample rate
    int bits;       // 1..32
public:
    Decimator(int bits = 8, float rate = 0.5f) : bits(bits), rate(rate) {}
    float process(float input) {
        long m = 1L << (bits - 1);
        cnt += rate;
        if (cnt >= 1.0f) {
            cnt -= 1.0f;
            y = (float)(long)(input * m) / (float)m;
        }
        return y;
    }
};
```

### Fractional Bit Depth Reduction

```cpp
float bitcrush(float x, float bits) {
    float quantum = powf(2.0f, -bits);
    return floorf(x / quantum + 0.5f) * quantum;
}
```

---

## Stereo Processing

### M/S Width Control

```cpp
void stereoWidth(float& left, float& right, float width) {
    // width: < 1 = narrow, 1 = no change, > 1 = wide, 0 = mono
    float tmp = 1.0f / std::max(1.0f + width, 2.0f);  // volume compensation
    float coefM = 1.0f * tmp;
    float coefS = width * tmp;

    float m = (left + right) * coefM;
    float s = (right - left) * coefS;
    left = m - s;
    right = m + s;
}
```

### Stereo Field Rotation

```cpp
void stereoRotate(float& left, float& right, float angle) {
    float c = cosf(angle);
    float s = sinf(angle);
    float l = left * c - right * s;
    float r = left * s + right * c;
    left = l;
    right = r;
}
```

### Stereo Enhancer (Side Boost)

```cpp
void stereoEnhance(float& left, float& right, float width) {
    float mono = (left + right) * 0.5f;
    float delta = (left - mono) * width;  // width: 0.0 to 1.5
    left += delta;
    right -= delta;
}
```

---

## Dynamic Convolution

Naive amplitude-dependent impulse response selection: each past input sample is convolved with the impulse response
chosen by *its own* level. Expensive (O(L) per sample) but models nonlinear systems. With a single region it is an
ordinary convolution.

```cpp
class DynamicConvolution {
    std::vector<std::vector<float>> impulseResponses;  // [amplitudeRegion][sample]
    std::vector<float> history;                        // past inputs, newest first
    std::vector<int> amplitudeRegion;                  // the region each past input fell in
    int irLength;
    float dv;  // amplitude quantization step
public:
    void init(int numRegions, int irLen, float maxAmplitude) {
        irLength = irLen;
        dv = maxAmplitude / numRegions;
        impulseResponses.resize(numRegions, std::vector<float>(irLen, 0.0f));
        history.assign(irLen, 0.0f);
        amplitudeRegion.assign(irLen, 0);
        // Pre-fill IRs with your measured/-designed responses
    }
    std::vector<float>& response(int region) { return impulseResponses[region]; }

    float process(float input) {
        // Shift the history (a ring buffer avoids this copy; kept plain here)
        for (int i = irLength - 1; i > 0; i--) {
            history[i] = history[i - 1];
            amplitudeRegion[i] = amplitudeRegion[i - 1];
        }
        history[0] = input;
        amplitudeRegion[0] = std::min((int)(fabsf(input) / dv),
                                      (int)impulseResponses.size() - 1);

        float output = 0.0f;
        for (int i = 0; i < irLength; i++)
            output += history[i] * impulseResponses[amplitudeRegion[i]][i];
        return output;
    }
};
```

---

## Fold-Back Distortion

Signal exceeding the threshold is mirrored (folded) back instead of clipped.

```cpp
float foldBack(float input, float threshold) {
    if (input > threshold || input < -threshold) {
        input = fabsf(fabsf(fmodf(input + threshold, threshold * 4.0f))
                      - threshold * 2.0f) - threshold;
    }
    return input;
}
```
