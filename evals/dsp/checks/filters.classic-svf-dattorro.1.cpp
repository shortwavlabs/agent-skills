#include "check.hpp"
#include "snippet.inc"
int main() {
    float lo = 0, hi, bp, no;
    StateVariableFilter f; f.setCutoff(1000, 48000); f.setResonance(1.0f);
    // The lowpass output is a parameter the block never assigns: read what comes back.
    emit("low_output_is_assigned", gain_at(100, 48000, [&](float in) { lo = -123.0f; f.process(in, lo, hi, bp, no); return lo == -123.0f ? 0.0f : 1.0f; }, 4800) > 0.5);
    emit("high_gain_db_at_10_khz", db(gain_at(10000, 48000, [&](float in) { f.process(in, lo, hi, bp, no); return hi; })));
}
