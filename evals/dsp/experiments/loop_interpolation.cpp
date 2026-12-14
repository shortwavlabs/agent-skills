// Follow-up to case study 4, asked for by the owner: the same interpolators inside a feedback loop,
// y[n] = x[n] + g * (y read D samples back), which is a comb filter and the core of a plucked string. One impulse in,
// then what each partial does: its pitch, how fast it dies, and whether the partials stay harmonic. Two loop lengths:
// 36.5 samples, where a read falls half-way between samples, and 36.1. Float arithmetic throughout (double).
#include "check.hpp"
enum Kind { NEAREST, LINEAR, LAGRANGE, HERMITE, ALLPASS, KINDS };
static const char* NAME[KINDS] = {"nearest", "linear", "lagrange_4_point", "hermite_4_point", "allpass"};
static const double FS = 48000, G = 0.999;

static std::vector<double> ring(Kind kind, double D, size_t n) {
    std::vector<double> y(n, 0.0); double state = 0;
    auto at = [&](long i, long back) { return i - back >= 0 ? y[(size_t)(i - back)] : 0.0; };
    for (long i = 0; i < (long)n; i++) {
        double r;
        if (kind == ALLPASS) {                                   // an integer delay, then a first-order all-pass of delay d
            long N = (long)std::floor(D - 0.1); double d = D - N, a = (1 - d) / (1 + d);
            r = a * at(i, N) + at(i, N + 1) - a * state; state = r;
        } else {
            long N = (long)std::floor(D); double f = D - N, m1 = at(i, N - 1), x0 = at(i, N), x1 = at(i, N + 1), x2 = at(i, N + 2);
            if (kind == NEAREST) r = f < 0.5 ? x0 : x1;
            else if (kind == LINEAR) r = x0 + f * (x1 - x0);
            else if (kind == LAGRANGE) r = -f * (f - 1) * (f - 2) / 6 * m1 + (f + 1) * (f - 1) * (f - 2) / 2 * x0 - (f + 1) * f * (f - 2) / 2 * x1 + (f + 1) * f * (f - 1) / 6 * x2;
            else { double c1 = 0.5 * (x1 - m1), c2 = m1 - 2.5 * x0 + 2 * x1 - 0.5 * x2, c3 = 0.5 * (x2 - m1) + 1.5 * (x0 - x1); r = ((c3 * f + c2) * f + c1) * f + x0; }
        }
        y[(size_t)i] = (i == 0 ? 1.0 : 0.0) + G * r;
    }
    return y;
}
// Size of the component at hz in a Hann window of len samples from start.
static double size_at(const std::vector<double>& y, double hz, size_t start, size_t len) {
    double c = 0, s = 0;
    for (size_t i = 0; i < len; i++) { double w = 0.5 - 0.5 * std::cos(2 * PI * (double)i / (double)len), p = 2 * PI * hz * (double)i / FS; c += w * y[start + i] * std::cos(p); s += w * y[start + i] * std::sin(p); }
    return std::sqrt(c * c + s * s);
}
// The frequency of the largest component within 40 cents of guess: a scan, then a search between its neighbours.
static double peak_near(const std::vector<double>& y, double guess, size_t start, size_t len) {
    double best = guess, top = -1, step = std::pow(2.0, 0.1 / 1200);
    for (int k = -400; k <= 400; k++) { double f = guess * std::pow(step, k), a = size_at(y, f, start, len); if (a > top) { top = a; best = f; } }
    double lo = best / step, hi = best * step;
    for (int i = 0; i < 50; i++) { double a = lo + (hi - lo) * 0.382, b = lo + (hi - lo) * 0.618; (size_at(y, a, start, len) < size_at(y, b, start, len) ? lo : hi) = size_at(y, a, start, len) < size_at(y, b, start, len) ? a : b; }
    return 0.5 * (lo + hi);
}
// Decay in dB a second: 20 ms windows from 10 ms on, from the first to the last one still within 60 dB of the first, up to 1 s.
static double decay(const std::vector<double>& y, double hz) {
    const size_t len = 960; double first = size_at(y, hz, 480, len), last = first; int steps = 0;
    for (int j = 1; j < 49; j++) { double a = size_at(y, hz, 480 + (size_t)j * len, len); if (a < first * 1e-3) break; last = a; steps = j; }
    return steps ? (db(first) - db(last)) / (steps * 0.02) : -1;
}
int main() {
    char key[96];
    for (double D : {36.5, 36.1}) {
        const char* tag = D == 36.5 ? "36_5" : "36_1"; double f0 = FS / D, lin = 0;
        std::snprintf(key, sizeof key, "designed_decay_db_per_s_at_%s", tag); emit(key, -db(G) * FS / D);
        for (int k = 0; k < KINDS; k++) {
            auto y = ring((Kind)k, D, 60000);
            double f1 = peak_near(y, f0, 480, 9600), f5 = peak_near(y, 5 * f1, 96, 2400);
            std::snprintf(key, sizeof key, "%s_pitch_error_cents_at_%s", NAME[k], tag); emit(key, 1200 * std::log2(f1 / f0));
            std::snprintf(key, sizeof key, "%s_fundamental_decay_db_per_s_at_%s", NAME[k], tag); emit(key, decay(y, f1));
            std::snprintf(key, sizeof key, "%s_partial_5_decay_db_per_s_at_%s", NAME[k], tag); emit(key, decay(y, f5));
            std::snprintf(key, sizeof key, "%s_partial_5_cents_from_harmonic_at_%s", NAME[k], tag); emit(key, 1200 * std::log2(f5 / (5 * f1)));
            if (k == LINEAR) lin = decay(y, f1);
        }
        std::snprintf(key, sizeof key, "linear_fundamental_decay_over_designed_at_%s", tag); emit(key, lin / (-db(G) * FS / D));
    }
}
