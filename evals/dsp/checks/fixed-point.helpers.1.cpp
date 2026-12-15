// Each helper against the rule of fixed-point.md it stands for.
#include "check.hpp"
#include "snippet.inc"
int main() {
    emit("minus_one_squared_saturates", mulQ15(-32768, -32768)); emit("a_half_squared", mulQ15(16384, 16384));
    emit("a_product_of_exactly_half_a_step_rounds_up", mulQ15(1, 16384));
    // 32 products of 0.9 x 0.9, then 31 of -0.9 x 0.9: the partial sums reach 25.9 and the total is 0.81.
    int16_t a[64], b[64]; double exact = 0;
    for (int i = 0; i < 64; i++) { a[i] = (int16_t)(i < 32 ? 29491 : (i < 63 ? -29491 : 0)); b[i] = 29491; exact += (double)a[i] * b[i] / 32768.0; }
    emit("sum_whose_partial_sums_pass_full_scale_error_in_steps", std::fabs(dotQ15(a, b, 64) - exact));
    for (int i = 0; i < 64; i++) a[i] = 29491;
    emit("sum_that_does_not_fit_saturates", dotQ15(a, b, 64));
    int32_t v = -1000, w = -1000; for (int i = 0; i < 64; i++) { v = halveTowardZero(v); w = w >> 1; }
    emit("halved_toward_zero_64_times", v); emit("shifted_64_times_for_comparison", w);
    double worst = 0;
    for (int shift : {1, 8, 15}) for (int target : {32767, -32768, 1, -1, 0}) for (int start : {0, 32767, -32768}) {
        SmootherQ15 s; s.state = start * 65536; int y = 0;
        for (int i = 0; i < 2000000; i++) y = s.process((int16_t)target, shift);
        worst = std::max(worst, (double)std::abs(y - target));
    }
    emit("smoother_largest_distance_from_target_in_steps", worst);
}
