// Case study 4: reading a delay line between its samples, at rest and while the delay moves. Interpolators from their
// published formulas, written here.
#include "check.hpp"
enum Kind { NEAREST, LINEAR, LAGRANGE, HERMITE, ALLPASS, ALLPASS_PLAIN, KINDS };
static const char* NAME[KINDS] = {"nearest", "linear", "lagrange_4_point", "hermite_4_point", "allpass_warped", "allpass_unwarped"};
struct Line {
    std::vector<double> b; int w = 0; double state = 0; Kind kind;
    explicit Line(Kind k) : b(4096, 0.0), kind(k) {}
    double at(int back) const { return b[(w - back + 4096 * 2) % 4096]; }     // back = 1 is the newest sample
    double run(double x, double delay) {                                       // delay in samples, at least 2
        b[w] = x; w = (w + 1) % 4096;
        int i = (int)std::floor(delay); double f = delay - i, y = 0;
        double m1 = at(i), x0 = at(i + 1), x1 = at(i + 2), x2 = at(i + 3);     // x0 is delayed by i, x1 by i + 1
        switch (kind) {
            case NEAREST: y = f < 0.5 ? x0 : x1; break;
            case LINEAR: y = x0 + f * (x1 - x0); break;
            case LAGRANGE: y = -f * (f - 1) * (f - 2) / 6 * m1 + (f + 1) * (f - 1) * (f - 2) / 2 * x0 - (f + 1) * f * (f - 2) / 2 * x1 + (f + 1) * f * (f - 1) / 6 * x2; break;
            case HERMITE: { double c1 = 0.5 * (x1 - m1), c2 = m1 - 2.5 * x0 + 2 * x1 - 0.5 * x2, c3 = 0.5 * (x2 - m1) + 1.5 * (x0 - x1); y = ((c3 * f + c2) * f + c1) * f + x0; break; }
            case ALLPASS: case ALLPASS_PLAIN: { double a = kind == ALLPASS ? (1 - f) / (1 + f) : 1 - f; y = a * x0 + x1 - a * state; state = y; break; }
            default: break;
        }
        return y;
    }
};
int main() {
    const double fs = 48000; char key[96];
    // 1. At rest, half-way between samples: gain at a quarter and at four tenths of the rate; delay at 100 Hz.
    for (int k = 0; k < KINDS; k++) {
        if (k == NEAREST) continue;
        for (double hz : {12000.0, 19200.0}) { Line l((Kind)k); std::snprintf(key, sizeof key, "%s_gain_db_at_%d_hz_half_sample", NAME[k], (int)hz); emit(key, db(gain_at(hz, fs, [&](float x) { return l.run(x, 10.5); }))); }
        Line l((Kind)k); std::vector<double> y; const int n = 96000;
        for (int i = 0; i < n; i++) y.push_back(l.run(std::sin(2 * PI * 100 * i / fs), 10.5));
        double c = 0, s = 0; for (int i = n / 2; i < n; i++) { c += y[i] * std::cos(2 * PI * 100 * i / fs); s += y[i] * std::sin(2 * PI * 100 * i / fs); }
        std::snprintf(key, sizeof key, "%s_delay_error_samples_at_100_hz", NAME[k]); emit(key, std::fabs(std::atan2(-c, s) / (2 * PI * 100 / fs) - 10.5));
    }
    // 2. The delay swings by 1 ms each way, five times a second, under a steady sine. Error against the sine the moving
    //    delay should give, as a signal-to-error ratio.
    double snr[KINDS][3]; const double tone[3] = {1000, 5000, 10000};
    for (int k = 0; k < KINDS; k++) for (int t = 0; t < 3; t++) {
        Line l((Kind)k); double sig = 0, err = 0;
        for (int i = 0; i < 96000; i++) {
            double d = 100 + 48 * std::sin(2 * PI * 5 * i / fs), y = l.run(std::sin(2 * PI * tone[t] * i / fs), d);
            double ideal = std::sin(2 * PI * tone[t] * (i - d) / fs);          // x0 above is delayed by i: at(1) is the sample just written
            if (i >= 48000) { sig += ideal * ideal; err += (y - ideal) * (y - ideal); }
        }
        snr[k][t] = 10 * std::log10(sig / err);
        std::snprintf(key, sizeof key, "%s_signal_to_error_db_%d_hz_moving", NAME[k], (int)tone[t]); emit(key, snr[k][t]);
    }
    emit("linear_minus_nearest_db_at_5_khz", snr[LINEAR][1] - snr[NEAREST][1]);
    emit("lagrange_minus_linear_db_at_5_khz", snr[LAGRANGE][1] - snr[LINEAR][1]);
    // 3. The pitch of the output while the delay moves: the largest upward deviation, as a ratio less one.
    Line l(LAGRANGE); std::vector<double> y;
    for (int i = 0; i < 96000; i++) y.push_back(l.run(std::sin(2 * PI * 1000 * i / fs), 100 + 48 * std::sin(2 * PI * 5 * i / fs)));
    double top = 0;
    for (size_t s = 48000; s + 480 <= y.size(); s += 120) top = std::max(top, frequency_of(std::vector<double>(y.begin() + s, y.begin() + s + 480), fs) / 1000 - 1);
    emit("largest_pitch_rise_while_moving", top);
    emit("slope_of_the_delay_at_its_steepest", 2 * PI * 5 * 48 / fs);
}
