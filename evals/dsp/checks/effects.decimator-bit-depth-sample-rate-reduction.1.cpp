#include "check.hpp"
#include "snippet.inc"
int main() {
    Decimator d(16, 1.0f); double worst = 0;                               // 16 bits, full rate: nearly transparent
    for (int i = 0; i < 4800; i++) { float x = (float)std::sin(2 * PI * 100 * i / 48000.0); worst = std::max(worst, (double)std::fabs(d.process(x) - x)); }
    emit("largest_error_at_16_bits_full_rate", worst);
    Decimator h(16, 0.5f); int changes = 0; float prev = 0;
    for (int i = 0; i < 4800; i++) { float v = h.process((float)std::sin(2 * PI * 100 * i / 48000.0)); if (v != prev) changes++; prev = v; }
    emit("output_changes_per_input_sample_at_half_rate", changes / 4800.0);
}
