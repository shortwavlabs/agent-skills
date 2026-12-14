// Case study 1: fractional fixed-point arithmetic. Written for this study from the arithmetic the processor documentation
// describes (24-bit fractions, 48-bit products, accumulators with 8 more bits, a choice of rounding); no vendor code.
#include "check.hpp"
#include <cstdint>
typedef int64_t i64;
static i64 wrap(i64 v, int bits) { i64 m = (i64)1 << bits; v &= m - 1; return v >= m / 2 ? v - m : v; }
static i64 sat(i64 v, int bits) { i64 hi = ((i64)1 << (bits - 1)) - 1; return v > hi ? hi : v < -hi - 1 ? -hi - 1 : v; }

// 1. A sum of 64 products whose partial sums pass full scale. Products of two Q1.23 numbers are Q2.46: 48 bits.
static void accumulator() {
    const double ONE = (double)((i64)1 << 46);
    for (int fits = 1; fits >= 0; fits--) {
        i64 x = (1 << 23) - 1, exact = 0, guard = 0, wrapped = 0, clipped = 0;
        for (int i = 0; i < 64; i++) {
            double c = i < 32 ? 0.06 : (fits ? -0.058125 : -0.0225);          // the true sum: 0.06, or 1.2
            i64 p = x * (i64)std::llround(c * (1 << 23));
            exact += p;
            guard = wrap(guard + p, 55);                                       // 8 bits above the register
            wrapped = wrap(wrapped + p, 47);                                   // Q2.46 holds -2..2; a Q1.46 register wraps at 1
            clipped = sat(clipped + p, 47);                                    // ... or saturates there at every step
        }
        if (fits) {
            emit("guard_bits_error", std::fabs((double)(sat(guard, 47) - exact)) / ONE);
            emit("wraparound_error", std::fabs((double)(wrapped - exact)) / ONE);
            emit("saturate_every_step_error", std::fabs((double)(clipped - exact)) / ONE);
        } else {
            emit("overflowing_sum_guard_then_saturate_error", std::fabs((double)(sat(guard, 47) - exact)) / ONE);
            emit("overflowing_sum_wraparound_error", std::fabs((double)(wrapped - exact)) / ONE);
        }
    }
}

// 2. A one-pole smoother y += (x - y) / 256 in 16 bits: where it stops, in steps of the 16-bit word.
static void smoother() {
    auto run = [](int start, int target, int mode) {
        int32_t y = mode == 2 ? start * 256 : start;
        for (int n = 0; n < 200000; n++) {
            if (mode == 0) y += (target - y) >> 8;                             // the shift rounds down
            if (mode == 1) y += (target - y + 128) >> 8;                       // to nearest
            if (mode == 2) y += (target * 256 - y) >> 8;                       // 8 more bits of state
        }
        return target - (mode == 2 ? y >> 8 : y);
    };
    emit("smoother_shift_from_below_stops_short_by", run(0, 16384, 0));
    emit("smoother_shift_from_above_stops_short_by", run(32767, 16384, 0));
    emit("smoother_rounded_from_below_stops_short_by", run(0, 16384, 1));
    emit("smoother_wider_state_from_below_stops_short_by", run(0, 16384, 2));
}

// 3. A recirculating all-pass (two multipliers, delay of 113) whose stored values are 16-bit. What stays after the input
//    stops, and what each way of quantizing costs while a sine plays.
static int32_t quantize(double v, int mode) {
    if (mode == 0) return (int32_t)std::floor(v + 0.5);                        // to nearest
    if (mode == 1) return (int32_t)(v < 0 ? std::ceil(v) : std::floor(v));     // toward zero: magnitude truncation
    return (int32_t)std::floor(v);                                             // down: plain two's-complement truncation
}
static void recirculating() {
    const int M = 113; const double g = 0.7;
    const char* name[3] = {"rounding", "magnitude_truncation", "truncation_downward"};
    double noise[3], stored[3];
    for (int mode = 0; mode < 3; mode++) {
        std::vector<int32_t> d(M, 0); std::vector<double> e(M, 0.0); int p = 0; double worst = 0, err = 0;
        for (int n = 0; n < 480000 + 48000; n++) {
            double x = n < 48000 ? 3276.7 * std::sin(2 * PI * 1000 * n / 48000.0) : 0.0;   // -20 dB of 16 bits, then silence
            int32_t v = quantize(x - g * d[p], mode); double y = d[p] + g * v;
            double ve = x - g * e[p], ye = e[p] + g * ve;                      // the same structure, not quantized
            d[p] = v; e[p] = ve; p = (p + 1) % M;
            if (n >= 24000 && n < 48000) err += (y - ye) * (y - ye);
            if (n >= 480000) worst = std::max(worst, std::fabs(y));
        }
        stored[mode] = 0; for (int32_t v : d) stored[mode] = std::max(stored[mode], (double)std::abs(v));
        noise[mode] = err;
        char key[80]; std::snprintf(key, sizeof key, "%s_residue_10_s_after_input_stops", name[mode]); emit(key, worst);
    }
    emit("rounding_stored_values_10_s_after_input_stops", stored[0]);        // added after the first run: where the cycle lives
    emit("magnitude_truncation_noise_over_rounding_db", 10 * std::log10(noise[1] / noise[0]));
}

// 4. A second-order lowpass in direct form: where its poles land when the coefficients are rounded to a word.
static void coefficients() {
    for (double fc : {20.0, 1000.0}) for (int frac : {14, 30}) {
        double k = std::tan(PI * fc / 48000), q = std::sqrt(0.5), n = 1 / (1 + k / q + k * k);
        double a1 = 2 * (k * k - 1) * n, a2 = (1 - k / q + k * k) * n, s = std::ldexp(1.0, frac);
        double exact = std::acos(-a1 / (2 * std::sqrt(a2)));
        a1 = std::round(a1 * s) / s; a2 = std::round(a2 * s) / s;
        double c = -a1 / (2 * std::sqrt(a2)), error = std::fabs(c) < 1 ? 100 * std::fabs(std::acos(c) / exact - 1) : 100;
        char key[80]; std::snprintf(key, sizeof key, "pole_frequency_error_percent_%d_hz_%d_fraction_bits", (int)fc, frac); emit(key, error);
    }
}
int main() { accumulator(); smoother(); recirculating(); coefficients(); }
