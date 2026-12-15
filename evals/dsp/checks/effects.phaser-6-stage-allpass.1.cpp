#include "check.hpp"
#include "snippet.inc"
int main() {
    Phaser p; p.init(48000); std::vector<double> y; unsigned r = 1;
    for (int i = 0; i < 480000; i++) { r = r * 1664525u + 1013904223u; y.push_back(p.process((float)(r >> 8) / 8388608.0f - 1.0f)); }
    emit("finite", all_finite(y)); emit("peak_output_for_noise_within_1", peak(y));
}
