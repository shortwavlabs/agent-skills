// Tests of every example in this folder. No framework: build and run.
//
//   c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all tests.cpp -o tests && ./tests
//
// Each limit below is derived in the comment beside it or in the reference it names; none was set from the result.
#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <vector>

#include "compressor.hpp"
#include "dc_blocker_q15.hpp"
#include "fdn_reverb.hpp"
#include "fractional_delay.hpp"
#include "limiter.hpp"

#if defined(__GNUC__) && !defined(__clang__)
#pragma GCC diagnostic ignored "-Wmismatched-new-delete"     // GCC does not see that both operators below are replaced
#endif
static long allocations = 0;        // the audio path must not allocate: counted around every process loop
void* operator new(size_t n) {
    allocations++;
    if (void* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }

static int failures = 0, checks = 0;
static void check(bool ok, const char* what, double got) {
    checks++;
    if (!ok) { failures++; std::printf("FAIL  %s (got %.9g)\n", what, got); }
}
static void within(double got, double lo, double hi, const char* what) { check(got >= lo && got <= hi, what, got); }

static const double PI = 3.141592653589793;
static double dB(double ratio) { return 20.0 * std::log10(ratio); }
static uint32_t rng = 12345;
static float noise() { rng = rng * 1664525u + 1013904223u; return (float)(rng >> 8) * (2.0f / 16777216.0f) - 1.0f; }

// Amplitude and phase of the component of y at `hz`, over a whole number of periods.
static void component(const std::vector<double>& y, double hz, double sr, double& amp, double& phase) {
    size_t n = (size_t)(std::floor(y.size() * hz / sr) * sr / hz + 0.5);
    double s = 0, c = 0;
    for (size_t i = 0; i < n; i++) { s += y[i] * std::sin(2 * PI * hz * i / sr); c += y[i] * std::cos(2 * PI * hz * i / sr); }
    amp = 2 * std::sqrt(s * s + c * c) / n;
    phase = std::atan2(c, s);
}
static double amplitude(const std::vector<double>& y, double hz, double sr) { double a, p; component(y, hz, sr, a, p); return a; }

// ---------------------------------------------------------------------------------------------------------------
static void fractionalDelay() {
    const double sr = 48000;
    FractionalDelay d;
    d.prepare(1000);
    std::vector<float> x;
    std::vector<double> yl, yc, ya, in, out;
    for (auto* v : {&yl, &yc, &ya, &in, &out}) v->reserve(48000);
    x.reserve(400);
    long before = allocations;

    // A whole number of samples is exact for every read.
    double worst = 0;
    for (int n = 0; n < 400; n++) {
        x.push_back(noise());
        d.write(x.back());
        if (n >= 10) {
            float want = x[n - 7];
            worst = std::max({worst, (double)std::fabs(d.readNearest(7) - want), (double)std::fabs(d.readLinear(7) - want), (double)std::fabs(d.readCubic(7) - want)});
        }
    }
    check(worst == 0, "delay: a whole delay is exact for every read", worst);

    // 1 kHz delayed by 10.37 samples, against the sine itself. With w = 2 pi 1000 / 48000 = 0.131 a sample:
    // the linear read is off by at most w^2 / 8 = 0.0021; the cubic by a term in w^3 = 0.0022 times a factor
    // below 0.1, and it must be at least ten times better than the linear one.
    d.clear();
    double lin = 0, cub = 0;
    for (int n = 0; n < 2000; n++) {
        d.write((float)std::sin(2 * PI * 1000 * n / sr));
        if (n < 100) continue;
        double want = std::sin(2 * PI * 1000 * (n - 10.37) / sr);
        lin = std::max(lin, std::fabs(d.readLinear(10.37f) - want));
        cub = std::max(cub, std::fabs(d.readCubic(10.37f) - want));
    }
    within(lin, 0.0005, 0.0022, "delay: error of the linear read at 1 kHz");
    within(cub, 0, 0.00022, "delay: error of the cubic read at 1 kHz");
    check(cub < lin / 10, "delay: the cubic read is ten times closer than the linear one at 1 kHz", cub / lin);

    // Level half-way between samples at a quarter of the sample rate. Linear: cos(pi / 4) = -3.01 dB.
    // Cubic: (9 cos(pi / 4) - cos(3 pi / 4)) / 8 = 0.884 = -1.07 dB. All-pass: 0 dB.
    d.clear();
    AllpassFraction ap;
    ap.setDelay(0.5f);
    for (int n = 0; n < 4800; n++) {
        float in = (float)std::sin(2 * PI * 12000 * n / sr + 0.3);
        d.write(in);
        float a = ap.process(in);
        if (n >= 800) { yl.push_back(d.readLinear(20.5f)); yc.push_back(d.readCubic(20.5f)); ya.push_back(a); }
    }
    within(dB(amplitude(yl, 12000, sr)), -3.06, -2.96, "delay: linear read, level at 12 kHz half-way between samples");
    within(dB(amplitude(yc, 12000, sr)), -1.12, -1.02, "delay: cubic read, level at 12 kHz half-way between samples");
    within(dB(amplitude(ya, 12000, sr)), -0.01, 0.01, "delay: all-pass, level at 12 kHz");

    // The all-pass delays a low frequency by what was asked.
    for (float want : {0.3f, 0.5f, 1.0f}) {
        AllpassFraction p;
        p.setDelay(want);
        in.clear();
        out.clear();
        for (int n = 0; n < 48000; n++) {
            float v = (float)std::sin(2 * PI * 100 * n / sr);
            float o = p.process(v);
            if (n >= 4800) { in.push_back(v); out.push_back(o); }
        }
        double a0, p0, a1, p1;
        component(in, 100, sr, a0, p0);
        component(out, 100, sr, a1, p1);
        within((p0 - p1) / (2 * PI * 100 / sr), want - 0.01, want + 0.01, "delay: all-pass delay at 100 Hz, in samples");
    }

    // A moving read is a pitch shifter: a delay growing by 0.01 samples a sample turns 1000 Hz into 990 Hz.
    d.clear();
    int crossings = 0;
    float last = 0, delay = 10;
    for (int n = 0; n < 48000; n++) {
        d.write((float)std::sin(2 * PI * 1000 * n / sr));
        delay += 0.01f;
        float y = d.readCubic(delay);
        if (n >= 4800 && last < 0 && y >= 0) crossings++;
        last = y;
    }
    within(crossings / 0.9, 989, 991, "delay: frequency read while the delay grows by 0.01 a sample");

    // A delay that is not a usable number is held at an end of the range, and the read stays inside the buffer
    // (the address sanitizer is the judge of that).
    double sum = 0;
    for (float bad : {-5.0f, 1e9f, INFINITY, -INFINITY, NAN, 0.0f, 0.999f, d.maxDelay(), d.maxDelay() + 1})
        sum += d.readNearest(bad) + d.readLinear(bad) + d.readCubic(bad);
    check(std::isfinite(sum), "delay: reads with delays outside the range are finite", sum);
    check(allocations == before, "delay: no allocation while processing", (double)(allocations - before));

    // The contract's edges. Before prepare: a short line that is safe to use.
    FractionalDelay fresh;
    fresh.write(1.0f);
    check(std::isfinite(fresh.readNearest(100) + fresh.readLinear(100) + fresh.readCubic(100)) && fresh.maxDelay() == 4, "delay: usable before prepare", fresh.maxDelay());
    // An all-pass delay that would be unstable, divide by zero, or is not a number is held to 0.05 .. 2 samples.
    // For |input| <= 1 the output of (a + z^-1) / (1 + a z^-1) is at most 1 + 2|a|: 2.81 at the lowest delay.
    for (float bad : {-1.0f, -5.0f, 0.0f, 100.0f, INFINITY, -INFINITY, NAN}) {
        AllpassFraction p;
        p.setDelay(bad);
        double peak = 0;
        for (int n = 0; n < 20000; n++) peak = std::max(peak, (double)std::fabs(p.process(noise())));
        within(peak, 0, 2.81, "delay: all-pass stays bounded for a delay outside its range");
    }
    check(d.maxDelay() >= 1000, "delay: the delay asked for fits", d.maxDelay());
}

// ---------------------------------------------------------------------------------------------------------------
static void dcBlocker() {
    DcBlockerQ15 b;
    double set = b.setCutoff(20, 48000);
    within(set, 20 - 0.12, 20 + 0.12, "dc blocker: cutoff set, within half a step of 0.233 Hz");

    // A constant goes to exactly zero and stays there, from either side.
    for (int level : {12345, -12345, 1, -1, 32767, -32768}) {
        b.clear();
        int late = 0;
        for (int n = 0; n < 96000 + 1000; n++) {
            int y = b.process((int16_t)level);
            if (n >= 96000) late |= y;
        }
        check(late == 0, "dc blocker: a constant input ends at exactly zero", late);
    }

    // The level at the cutoff is 3 dB down, and 1 kHz passes.
    for (double hz : {set, 1000.0}) {
        b.clear();
        std::vector<double> y;
        for (int n = 0; n < 96000; n++) {
            int16_t v = b.process((int16_t)std::lround(16000 * std::sin(2 * PI * hz * n / 48000)));
            if (n >= 48000) y.push_back(v / 16000.0);
        }
        if (hz == 1000.0) within(dB(amplitude(y, hz, 48000)), -0.01, 0.01, "dc blocker: level at 1 kHz");
        else within(dB(amplitude(y, hz, 48000)), -3.2, -2.8, "dc blocker: level at the cutoff");
    }

    // A step from the bottom of the range to the top, once the bottom has settled to zero, is twice full scale
    // inside. The output holds at the top while the true value is above it, 65535 * pole^n > 32767: 264 samples
    // at this cutoff. It does not wrap to the bottom.
    b.clear();
    for (int n = 0; n < 96000; n++) b.process(-32768);
    int lowest = 32767;
    for (int n = 0; n < 200; n++) lowest = std::min(lowest, (int)b.process(32767));
    check(lowest == 32767, "dc blocker: a full-scale step holds at the top and does not wrap", lowest);

    // The contract's edges: a cutoff or sample rate that is not usable gives the lowest or the highest step,
    // and the filter still runs. The highest is 8192 steps of 48000 / (2 pi 32768) = 1909.9 Hz.
    within(b.setCutoff(1e9, 48000), 1909, 1911, "dc blocker: a cutoff above the range is held at the top");
    within(b.setCutoff(-5, 48000), 0.2, 0.25, "dc blocker: a cutoff below the range is held at the bottom");
    within(b.setCutoff(NAN, 48000), 0.2, 0.25, "dc blocker: a cutoff that is not a number is held at the bottom");
    long allocBefore = allocations;
    for (double hz : {(double)NAN, 20.0, 1e300}) for (double rate : {0.0, (double)NAN, -1.0, (double)-INFINITY}) {
        // No usable rate: the lowest step, reported as 0 Hz. The lowest step is a pole at 1 - 1/32768, so a
        // step of 20000 has barely decayed after 100 samples: 20000 (1 - 1/32768)^100 = 19939.
        b.clear();
        double got = b.setCutoff(hz, rate);
        int16_t y = 0;
        for (int n = 0; n < 100; n++) y = b.process(20000);
        check(got == 0.0 && y > 19900 && y < 19980, "dc blocker: an unusable sample rate gives the lowest step", y);
    }
    check(allocations == allocBefore, "dc blocker: no allocation while processing", (double)(allocations - allocBefore));
    b.setCutoff(set, 48000);

    // Against the same filter in double precision. The fraction discarded at each step is under one step of the
    // accumulator and passes through a gain of 32768 / oneMinusPole, which makes under 1 output step; taking the
    // output by a shift adds under 1 more. So: under 2.
    b.clear();
    double worst = 0, px = 0, py = 0, pole = 1.0 - set * 2 * PI / 48000;
    for (int n = 0; n < 200000; n++) {
        int16_t x = (int16_t)(16000 * noise());
        py = x - px + pole * py;
        px = x;
        worst = std::max(worst, std::fabs(b.process(x) - py));
    }
    within(worst, 0, 2, "dc blocker: largest difference from double precision, in steps");
}

// ---------------------------------------------------------------------------------------------------------------
static void compressor() {
    const float sr = 48000;
    Compressor c;
    c.setCurve(-20, 4, 0);
    c.setTimes(10, 100, sr);

    // Steady level of 0.5 (-6.02 dB), threshold -20, ratio 4: reduction (1 - 1/4) * 13.98 = 10.48 dB.
    float g = 1;
    for (int n = 0; n < 48000; n++) g = c.gainFor(0.5f);
    within(-dB(g), 10.47, 10.50, "compressor: gain reduction at a steady level");

    // Attack: 63.2% of the way after the attack time. From silence to 1.0 the target is 15 dB.
    c.clear();
    for (int n = 0; n < 480; n++) c.gainFor(1.0f);
    within(c.gainReductionDb() / 15.0, 0.622, 0.642, "compressor: share of the reduction reached after the attack time");
    // Release: 36.8% left after the release time.
    for (int n = 0; n < 48000; n++) c.gainFor(1.0f);
    for (int n = 0; n < 4800; n++) c.gainFor(0.0f);
    within(c.gainReductionDb() / 15.0, 0.358, 0.378, "compressor: share of the reduction left after the release time");

    // Silence: the reduction ends at exactly zero, the gain at exactly one, and nothing is not a number.
    bool finite = true;
    for (int n = 0; n < 480000; n++) finite = finite && std::isfinite(c.process(0.0f));
    check(finite, "compressor: finite in silence", 0);
    check(c.gainReductionDb() == 0.0f, "compressor: the release ends at exactly zero", c.gainReductionDb());
    check(c.gainFor(0.05f) == 1.0f, "compressor: unity gain below the threshold", 0);

    // The contract's edges: parameters that are not usable fall back as the file says, and a sample that is not
    // a number does not poison the state.
    c.setCurve(-20, NAN, NAN);
    c.setTimes(NAN, -3, 0);
    c.clear();
    check(c.gainFor(1.0f) == 1.0f, "compressor: a ratio that is not a number is no compression", c.gainFor(1.0f));
    c.setCurve(-20, 4, 0);
    c.setRmsTime(5, sr);
    c.clear();
    long allocBefore = allocations;
    c.process(NAN);
    c.process(INFINITY);
    Compressor untouched = c;
    untouched.clear();
    bool recovered = true;
    float mine = 0, theirs = 0;
    for (int n = 0; n < 48000; n++) { mine = c.process(0.5f); theirs = untouched.process(0.5f); recovered = recovered && std::isfinite(mine); }
    check(recovered, "compressor: finite again after samples that are not finite", 0);
    within(mine / theirs, 0.999, 1.001, "compressor: the same output as one that never saw them, a second later");
    check(allocations == allocBefore, "compressor: no allocation while processing", (double)(allocations - allocBefore));
    c.setRmsTime(0, sr);
    c.setTimes(10, 100, sr);
    c.clear();

    // The mean-square detector reads a full-scale sine at -3.01 dB: reduction (1 - 1/4) * 16.99 = 12.74 dB. The
    // detector's ripple over 100 ms at 1 kHz is under 0.01 dB; the slow release holds the reduction steady.
    c.setCurve(-20, 4, 0);
    c.setRmsTime(100, sr);
    c.setTimes(10, 1000, sr);
    c.clear();
    double red = 0;
    for (int n = 0; n < 96000; n++) { c.process((float)std::sin(2 * PI * 1000 * n / sr)); if (n >= 90000) red += c.gainReductionDb() / 6000; }
    within(red, 12.69, 12.79, "compressor: reduction of a full-scale sine with the mean-square detector");
    for (int n = 0; n < 480000 * 3; n++) c.process(0.0f);
    check(c.gainReductionDb() == 0.0f && c.level(0.0f) == 0.0f, "compressor: the mean-square detector ends at exactly zero", c.level(0.0f));
    c.setRmsTime(0, sr);

    // The curve with a knee: it meets both lines at the ends of the knee, never falls, and never rises faster
    // than the input.
    c.setCurve(-20, 4, 12);
    within(c.curve(-26) - -26, -1e-5, 1e-5, "compressor: the knee meets the straight line below");
    within(c.curve(-14) - (-20 + 6.0 / 4), -1e-5, 1e-5, "compressor: the knee meets the compressed line above");
    double least = 1, most = 0;
    for (float in = -60; in < 0; in += 0.01f) {
        double step = (c.curve(in + 0.01f) - c.curve(in)) / 0.01;
        least = std::min(least, step);
        most = std::max(most, step);
    }
    within(least, 0.24, 1.0, "compressor: smallest slope of the curve (1 / ratio)");
    within(most, 0.99, 1.01, "compressor: largest slope of the curve");
}

// ---------------------------------------------------------------------------------------------------------------
static void limiter() {
    const float sr = 48000;
    LookaheadLimiter l;
    l.prepare(64, 50, sr);
    l.setCeiling(0.5f);
    long before = allocations;

    // Never above the ceiling: noise four times over, single samples, steps, and a sine 18 dB over.
    double peak = 0;
    for (int n = 0; n < 200000; n++) {
        float x = n < 50000 ? 2.0f * noise()
                : n < 100000 ? (n % 997 == 0 ? 8.0f : 0.01f)
                : n < 150000 ? ((n / 3000) % 2 ? 3.0f : -3.0f)
                : 4.0f * (float)std::sin(2 * PI * 1000 * n / sr);
        peak = std::max(peak, (double)std::fabs(l.process(x)));
    }
    check(allocations == before, "limiter: no allocation while processing", (double)(allocations - before));
    check(peak <= 0.5, "limiter: largest output against a ceiling of 0.5", peak);
    check(peak > 0.49, "limiter: the output does reach the ceiling", peak);

    // A steady sine 18 dB over the ceiling comes out as a sine at the ceiling, not as a clipped one: the gain
    // is constant once the window (64 samples) is longer than half a period (24). Third harmonic below -80 dB.
    std::vector<double> y;
    for (int n = 200000; n < 248000; n++) y.push_back(l.process(4.0f * (float)std::sin(2 * PI * 1000 * n / sr)));
    within(amplitude(y, 1000, sr), 0.499, 0.5, "limiter: level of a steady sine driven 18 dB over");
    within(dB(amplitude(y, 3000, sr) / amplitude(y, 1000, sr)), -400, -80, "limiter: third harmonic of that sine, dB");

    // Recovery: a second after the loud part, a quiet signal passes at full level.
    for (int n = 0; n < 48000; n++) l.process(0.0f);
    double g = 0;
    for (int n = 0; n < 1000; n++) g = l.process(0.25f) / 0.25;
    within(g, 0.999, 1.0, "limiter: gain one second after the loud part");

    // Below the ceiling the output is the input, delayed by latency(), bit for bit.
    l.clear();
    std::vector<float> x;
    double worst = 0;
    for (int n = 0; n < 20000; n++) {
        x.push_back(0.45f * noise());
        float out = l.process(x.back());
        if (n >= (int)l.latency()) worst = std::max(worst, (double)std::fabs(out - x[n - l.latency()]));
    }
    check(worst == 0, "limiter: a signal under the ceiling is delayed and not changed", worst);
    check(l.latency() == 64, "limiter: latency", (double)l.latency());

    // The contract's edges: usable before prepare, and after a prepare with nothing usable in it.
    for (int prepared = 0; prepared < 2; prepared++) {
        LookaheadLimiter e;
        if (prepared) e.prepare(0, NAN, -1);
        e.setCeiling(NAN);
        double top = 0;
        for (int n = 0; n < 5000; n++) top = std::max(top, (double)std::fabs(e.process(4.0f * noise())));
        within(top, 0, 1e-6, "limiter: holds its ceiling unprepared or with unusable parameters");
    }

    // Not-a-number and infinity in: the output and everything after it stay finite.
    bool finite = true;
    for (float bad : {NAN, INFINITY, -INFINITY}) finite = finite && std::isfinite(l.process(bad));
    for (int n = 0; n < 1000; n++) finite = finite && std::isfinite(l.process(0.3f));
    check(finite, "limiter: finite after a bad input", 0);
}

// ---------------------------------------------------------------------------------------------------------------
// Decay time from an impulse response by backward integration, on the stretch from -5 to -35 dB.
static double decayTime(const std::vector<double>& h, double sr) {
    std::vector<double> e(h.size() + 1, 0.0);
    for (size_t i = h.size(); i-- > 0;) e[i] = e[i + 1] + h[i] * h[i];
    double t5 = -1, t35 = -1;
    for (size_t i = 0; i < h.size(); i++) {
        double level = 10 * std::log10(e[i] / e[0] + 1e-300);
        if (t5 < 0 && level <= -5) t5 = i / sr;
        if (t35 < 0 && level <= -35) { t35 = i / sr; break; }
    }
    return 2 * (t35 - t5);
}

static void reverb() {
    // The decay asked for is the decay measured, at three sample rates. Every mode of the network decays at the
    // same rate by construction; 5% is for the measure (a fit over a stretch of a response with few modes).
    for (float sr : {44100.0f, 48000.0f, 96000.0f}) {
        FdnReverb r;
        r.prepare(sr);
        r.setDecay(1.5f);
        r.setDamping(sr);
        std::vector<double> h;
        float a, b;
        for (int n = 0; n < (int)(3 * sr); n++) { r.process(n == 0 ? 1.0f : 0.0f, a, b); h.push_back(a + b); }
        within(decayTime(h, sr) / 1.5, 0.95, 1.05, "reverb: decay measured over decay asked");
        bool apart = true;
        for (int i = 0; i < 4; i++) for (int j = 0; j < i; j++) {
            size_t x = r.lineLength(i), y = r.lineLength(j);
            while (y) { size_t t = x % y; x = y; y = t; }
            apart = apart && x == 1;
        }
        check(apart, "reverb: no two delay lengths share a factor", sr);
    }

    FdnReverb r;
    float a = 1, b = 1;
    r.process(1.0f, a, b);
    check(a == 0 && b == 0, "reverb: silence before prepare", a);
    // The contract's edges: every parameter given something unusable, then driven. Each falls back to a value
    // inside its range, so the network is the stable one tested above: finite, and bounded.
    for (float rate : {NAN, -1.0f, 0.0f, 1e9f}) {
        r.prepare(rate);
        r.setDecay(NAN);
        r.setDamping(NAN);
        r.setDamping(-100);
        double top = 0;
        for (int n = 0; n < 48000; n++) { r.process(noise(), a, b); top = std::max({top, (double)std::fabs(a), (double)std::fabs(b)}); }
        check(std::isfinite(top) && top < 100, "reverb: finite and bounded with unusable parameters", top);
    }
    r.prepare(48000);

    // Damping: with a 2 kHz lowpass in each line, the top of the spectrum is gone from the late tail. The
    // measure is the energy of the difference of successive samples, half a second to one second in.
    double late[2];
    for (int damped = 0; damped < 2; damped++) {
        r.clear();
        r.setDecay(1.5f);
        r.setDamping(damped ? 2000.0f : 48000.0f);
        double e = 0, last = 0;
        for (int n = 0; n < 48000; n++) {
            r.process(n == 0 ? 1.0f : 0.0f, a, b);
            if (n >= 24000) e += (a - last) * (a - last);
            last = a;
        }
        late[damped] = e;
    }
    within(dB(late[1] / late[0]) / 2, -400, -20, "reverb: late high-frequency energy with damping, dB");

    // The tail ends: exactly zero, and never a subnormal value on the way.
    r.clear();
    r.setDecay(0.3f);
    r.setDamping(4000);
    bool subnormal = false;
    double tail = 0;
    for (int n = 0; n < 48000 * 6; n++) {
        r.process(n < 100 ? noise() : 0.0f, a, b);
        subnormal = subnormal || (a != 0 && std::fabs(a) < FLT_MIN) || (b != 0 && std::fabs(b) < FLT_MIN);
        if (n >= 48000 * 5) tail += std::fabs(a) + std::fabs(b);
    }
    check(!subnormal, "reverb: no subnormal output while the tail dies", 0);
    check(tail == 0, "reverb: the tail ends at exactly zero", tail);

    // The longest decay that can be set, driven hard: finite, and it falls once the input stops.
    r.clear();
    r.setDecay(1e9f);
    r.setDamping(1e9f);
    bool finite = true;
    double e1 = 0, e2 = 0, lr = 0, ll = 0, rr = 0;
    long before = allocations;
    for (int n = 0; n < 48000 * 14; n++) {
        r.process(n < 48000 * 4 ? noise() : 0.0f, a, b);
        finite = finite && std::isfinite(a) && std::isfinite(b);
        if (n >= 48000 * 4 && n < 48000 * 9) e1 += a * a;
        if (n >= 48000 * 9) e2 += a * a;
        if (n < 48000 * 4) { lr += a * b; ll += a * a; rr += b * b; }
    }
    check(finite, "reverb: finite at the longest decay", 0);
    // 60 s for 60 dB is 5 dB in 5 s: the second stretch holds 10^-0.5 = 0.316 of the first.
    within(e2 / e1, 0.28, 0.35, "reverb: energy of a 5 s stretch over the one before, at the 60 s limit");
    // The two outputs weight the lines by (+, -, +, -) and (+, +, -, -): orthogonal, and each summing to zero, so
    // what the four lines have in common cancels in both. Expected near zero.
    within(lr / std::sqrt(ll * rr), -0.5, 0.5, "reverb: correlation of the two outputs");
    check(allocations == before, "reverb: no allocation while processing", (double)(allocations - before));
}

int main() {
    fractionalDelay();
    dcBlocker();
    compressor();
    limiter();
    reverb();
    std::printf("%d checks, %d failed\n", checks, failures);
    return failures ? 1 : 0;
}
