// Shared by the checks of the dsp skill's code blocks. A check includes this, then "snippet.inc": the block itself,
// which snippets.py copies out of the skill into a temporary folder for the run. No block is stored here.
#pragma once
#include <algorithm>
#include <atomic>
#include <cfloat>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static const double PI = 3.14159265358979323846;
inline void emit(const char* key, double value) { std::printf("%s %.9g\n", key, value); }

// Amplitude of the component at `hz` in x[from..), by correlation over a whole number of cycles.
inline double amplitude_at(const std::vector<double>& x, double hz, double sr, size_t from = 0) {
    double cycles = std::floor((x.size() - from) * hz / sr);
    size_t n = (size_t)std::llround(cycles * sr / hz);
    double c = 0, s = 0;
    for (size_t i = 0; i < n; i++) {
        double w = 2 * PI * hz * (double)i / sr;
        c += x[from + i] * std::cos(w);
        s += x[from + i] * std::sin(w);
    }
    return 2 * std::sqrt(c * c + s * s) / (double)n;
}

// Gain of a per-sample processor for a unit sine at `hz`, measured after it has settled.
template <class F> double gain_at(double hz, double sr, F&& process, size_t n = 96000) {
    std::vector<double> y(n);
    for (size_t i = 0; i < n; i++) y[i] = process((float)std::sin(2 * PI * hz * (double)i / sr));
    return amplitude_at(y, hz, sr, n / 2);
}
inline double db(double g) { return 20 * std::log10(std::max(g, 1e-300)); }

// Mean frequency of x[from..) from rising zero crossings, interpolated.
inline double frequency_of(const std::vector<double>& x, double sr, size_t from = 0) {
    double first = -1, last = -1;
    int count = 0;
    for (size_t i = from + 1; i < x.size(); i++)
        if (x[i - 1] < 0 && x[i] >= 0) {
            double t = (double)(i - 1) + x[i - 1] / (x[i - 1] - x[i]);
            if (first < 0) first = t; else count++;
            last = t;
        }
    return count ? count * sr / (last - first) : 0;
}
inline double peak(const std::vector<double>& x, size_t from = 0) {
    double m = 0;
    for (size_t i = from; i < x.size(); i++) m = std::max(m, std::fabs(x[i]));
    return m;
}
inline bool all_finite(const std::vector<double>& x) {
    for (double v : x) if (!std::isfinite(v)) return false;
    return true;
}
