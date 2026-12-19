// Integer loops: each number the section states, on the block's own code. The limits in criteria.toml were written
// before this ran. One pass through the loop is one call: the block keeps the state of a comb of any length.
#include "check.hpp"
#include "snippet.inc"

int main() {
    // 1. Tails: one impulse, then nothing.
    int32_t s = 0, last = 0, count = 0;
    for (int k = 0; k < 200; k++) { int32_t y = combHalf(k == 0 ? 8192 : 0, s, false); if (y) { count++; last = y; } }
    emit("echoes_half", count); emit("last_echo_half", last);
    emit("tail_range_db", 20 * std::log10(8192.0 / std::fabs(last)));
    emit("tail_end_db", 20 * std::log10(std::fabs(last) / 32768.0));
    s = 0; count = 0; int32_t at24 = 0;
    for (int k = 0; k < 400; k++) { int32_t y = combThreeQuarters(k == 0 ? 8192 : 0, s); if (y) count++; if (k == 24) at24 = y; }
    emit("echoes_three_quarters", count); emit("echo_24_three_quarters", at24);
    emit("passes_to_60db_half", std::log2(1000.0));
    emit("passes_to_60db_three_quarters", std::log(1000.0) / std::log(4.0 / 3));
    s = 0; last = 0;
    for (int k = 0; k < 200; k++) { int32_t y = combHalf(k == 0 ? 512 : 0, s, false); if (y) last = y; }
    emit("lowest_reachable_db_from_512", 20 * std::log10(std::fabs(last) / 512.0));

    // 2. Overflow: a constant 30000 for 300 samples, then silence.
    s = 0; int32_t y = 0, before = 0;
    for (int n = 0; n < 300; n++) { before = y; y = combHalf(30000, s, false); }
    emit("wrap_cycle_max", std::max(y, before)); emit("wrap_cycle_min", std::min(y, before));
    emit("wrap_settles_at", 30000 / (1.0 - 0.5));
    int passes = 0;
    while (s != 0 && passes < 1000) { combHalf(0, s, false); passes++; }
    emit("wrap_passes_to_exact_zero", passes);
    for (int k = 0; k < 64; k++) combHalf(0, s, false);
    emit("wrap_state_64_passes_after_drive", s);
    s = 0;
    for (int n = 0; n < 300; n++) y = combHalf(30000, s, true);
    emit("limit_output", y);

    // 3. A limit before rounding, and after it. The accumulator in steps of one output step.
    emit("limited_then_rounded", limitedThenRounded((1LL << 31) - 1));
    emit("rounded_then_limited", roundedThenLimited((1LL << 31) - 1));
    int bad1 = 0, bad2 = 0;
    for (int64_t a = 0; a <= (1LL << 31); a += 1 << 16) { bad1 += limitedThenRounded(a) < 0; bad2 += roundedThenLimited(a) < 0; }
    emit("limited_then_rounded_positive_inputs_that_go_negative", bad1);
    emit("rounded_then_limited_positive_inputs_that_go_negative", bad2);
}
