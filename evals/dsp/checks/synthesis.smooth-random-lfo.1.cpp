// An LFO constructed for 2 Hz must move.
#include "check.hpp"
#include "snippet.inc"
int main() {
    SmoothRandomLFO l(2.0f); std::vector<double> y;
    for (int i = 0; i < 480000; i++) y.push_back(l.process(48000.0f));
    emit("finite", all_finite(y));
    emit("peak_output_in_10_s", peak(y));
}
