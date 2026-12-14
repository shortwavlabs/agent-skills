// Case study 2: what a processor that can only add, subtract and halve can do for reverberation. A machine of this
// study's own design, of that class; no program, table or constant of any product.
#include "check.hpp"
#include <cstdint>
// 1. A recirculating delay whose feedback gain is 1 - 2^-k, made of k halvings and adds. Decay time against prediction.
static void decay() {
    const int D = 1000; const double fs = 32000;
    for (int k = 1; k <= 4; k++) {
        std::vector<double> d(D, 0.0); int p = 0, t60 = -1;
        for (int n = 0; n < 64 * 32000 && t60 < 0; n++) {
            double fb = 0, h = d[p];
            for (int i = 0; i < k; i++) { h *= 0.5; fb += h; }                 // 1/2 + 1/4 + ...: k halvings, k adds
            double y = (n == 0 ? 1.0 : 0.0) + fb;
            d[p] = y; p = (p + 1) % D;
            if (n % D == 0 && std::fabs(y) <= 1e-3) t60 = n;
        }
        double g = 1 - std::ldexp(1.0, -k), predicted = -3 * D / std::log10(g);
        char key[60]; std::snprintf(key, sizeof key, "decay_passes_beyond_prediction_%d_halvings", k); emit(key, (t60 - predicted) / D);
        std::snprintf(key, sizeof key, "decay_time_s_%d_halvings", k); emit(key, t60 / fs);
    }
}
// 2. The same loop in 16-bit integers. A shift halves by rounding down, so -1 halves to -1.
static void residue() {
    auto run = [](int impulse, int k, bool toward_zero) {
        const int D = 1000; std::vector<int32_t> d(D, 0); int p = 0; int32_t y = 0, left = 0;
        for (int n = 0; n < 640000; n++) {
            int32_t fb = 0, h = d[p];
            for (int i = 0; i < k; i++) { h = toward_zero ? (h + (h < 0)) >> 1 : h >> 1; fb += h; }
            y = (n == 0 ? impulse : 0) + fb; d[p] = y; p = (p + 1) % D;
            if (n >= 640000 - D && std::abs(y) > std::abs(left)) left = y;     // the first run read only the last sample, which is another slot of the loop
        }
        return left;
    };
    emit("shift_loop_gain_half_residue_after_negative_impulse", run(-1000, 1, false));
    emit("shift_loop_gain_half_residue_after_positive_impulse", run(1000, 1, false));
    emit("shift_loop_gain_three_quarters_residue_after_negative_impulse", run(-1000, 2, false));
    emit("halve_toward_zero_gain_half_residue_after_negative_impulse", run(-1000, 1, true));
    emit("halve_toward_zero_gain_three_quarters_residue_after_negative_impulse", run(-1000, 2, true));
}
// 3. An all-pass section with coefficient one half needs no multiplier and stays all-pass.
static void allpass() {
    double worst = 0;
    for (double hz : {100.0, 1000.0, 5000.0, 12000.0}) {
        std::vector<double> d(347, 0.0); int p = 0;
        double g = gain_at(hz, 32000, [&](float x) { double v = x - 0.5 * d[p], y = d[p] + 0.5 * v; d[p] = v; p = (p + 1) % 347; return y; }, 320000);
        worst = std::max(worst, std::fabs(db(g)));
    }
    emit("allpass_coefficient_half_worst_gain_deviation_db", worst);
}
int main() { decay(); residue(); allpass(); }
