// A delay line with three ways of reading between samples, and a first-order all-pass for a fixed fraction.
// Written for this skill; no code taken from elsewhere. Which read to use, and what each costs:
// ../references/fractional-delay.md. Tested by tests.cpp.
//
// Sources for the methods (not for the code): J. Dattorro, "Effect Design, Part 2: Delay-Line Modulation and Chorus",
// J. Audio Eng. Soc. 45(10), 1997, sections 4.2 to 4.6 (linear and all-pass interpolation). The four-point read is
// the cubic through four samples that matches the central differences at the two middle ones (Catmull-Rom).
#pragma once
#include <cmath>
#include <cstddef>
#include <vector>

class FractionalDelay {
    std::vector<float> buf;
    size_t mask = 0, w = 0;
    float at(size_t k) const { return buf[(w - 1 - k) & mask]; }     // k = 0: the sample written last
    float limit(float d, float lo) const {                           // also turns NaN into lo
        if (!(d >= lo)) return lo;
        float hi = maxDelay();
        return d > hi ? hi : d;
    }

public:
    // Allocates: call it before audio starts, never from the audio callback.
    void prepare(size_t maxDelaySamples) {
        size_t n = 8;
        while (n < maxDelaySamples + 4) n <<= 1;     // a power of two, so the wrap is a mask
        buf.assign(n, 0.0f);
        mask = n - 1;
        w = 0;
    }
    void clear() { buf.assign(buf.size(), 0.0f); }
    float maxDelay() const { return (float)(buf.size() - 4); }

    void write(float x) {
        buf[w] = x;
        w = (w + 1) & mask;
    }

    // After write(x[n]), each read returns x[n - d]. A delay outside the range is held at its end.
    float readNearest(float d) const { return at((size_t)(limit(d, 0.0f) + 0.5f)); }

    float readLinear(float d) const {                // 0 <= d <= maxDelay()
        d = limit(d, 0.0f);
        size_t i = (size_t)d;
        float f = d - (float)i, a = at(i);
        return a + f * (at(i + 1) - a);
    }

    float readCubic(float d) const {                 // 1 <= d <= maxDelay(): it needs one sample newer than the read
        d = limit(d, 1.0f);
        size_t i = (size_t)d;
        float f = d - (float)i;
        float xm1 = at(i - 1), x0 = at(i), x1 = at(i + 1), x2 = at(i + 2);
        float c1 = 0.5f * (x1 - xm1);
        float c2 = xm1 - 2.5f * x0 + 2.0f * x1 - 0.5f * x2;
        float c3 = 0.5f * (x2 - xm1) + 1.5f * (x0 - x1);
        return ((c3 * f + c2) * f + c1) * f + x0;
    }
};

// A first-order all-pass that delays low frequencies by `d` samples and leaves every level alone. For a delay that
// stays put or moves slowly (a tuned loop): it carries state, so a jump of `d` is a transient. Use it for the
// fraction and a plain delay for the whole samples, keeping d between about 0.1 and 1.1: near 0 the pole
// approaches the unit circle.
struct AllpassFraction {
    float a = 0.0f, x1 = 0.0f, y1 = 0.0f;
    void setDelay(float d) { a = (1.0f - d) / (1.0f + d); }
    void clear() { x1 = y1 = 0.0f; }
    float process(float x) {
        float y = a * (x - y1) + x1;
        x1 = x;
        y1 = y;
        return y;
    }
};
