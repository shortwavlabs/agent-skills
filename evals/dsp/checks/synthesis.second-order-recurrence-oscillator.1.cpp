#include "check.hpp"
#include "snippet.inc"
int main() {
    RecurrenceOscillator o; o.init(440, 48000); std::vector<double> y; float a, b, c;
    for (int i = 0; i < 160000; i++) { o.process3(a, b, c); y.push_back(a); y.push_back(b); y.push_back(c); }
    emit("cents_error_at_440_hz", 1200 * std::log2(frequency_of(y, 48000) / 440)); emit("peak_after_10_s", peak(y, 432000));
    double worst = 0; for (size_t i = 0; i < 300; i++) worst = std::max(worst, std::fabs(y[i] - std::sin(2 * PI * 440 * (double)i / 48000)));
    emit("largest_error_against_a_sine_in_300_samples", worst);
}
