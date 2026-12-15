#include "check.hpp"
#include "snippet.inc"
int main() {
    float lo = 0, hi, bp, no;
    StateVariableFilter f; f.setCutoff(1000, 48000); f.setResonance(1.0f);
    // The lowpass output is a parameter the block never assigned: set it, process, and see whether it changed.
    // (This check first passed its 0-or-1 answer through a gain measurement at 100 Hz, which reads a constant as 0
    // whatever the block does; corrected when the block was, and the uncorrected block still reads 0 here.)
    lo = -123.0f; f.process(0.5f, lo, hi, bp, no);
    emit("low_output_is_assigned", lo != -123.0f);
    emit("high_gain_db_at_10_khz", db(gain_at(10000, 48000, [&](float in) { f.process(in, lo, hi, bp, no); return hi; })));
}
