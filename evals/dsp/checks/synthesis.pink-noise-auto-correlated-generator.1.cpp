// Noise must not be a constant, and pink noise loses 3 dB of power density per octave: 15 dB over five octaves.
#include "check.hpp"
#include "snippet.inc"
int main() {
    PinkNoise p; std::vector<int> v; std::vector<double> x;
    for (int i = 0; i < 4096 * 400; i++) { int s = p.generate(); if (i < 100000) v.push_back(s); x.push_back(s / 32768.0); }
    std::sort(v.begin(), v.end());
    emit("distinct_output_values", (double)(std::unique(v.begin(), v.end()) - v.begin()));
    auto power = [&](double hz) { double s = 0; for (int k = 0; k < 400; k++) { std::vector<double> seg(x.begin() + k * 4096, x.begin() + (k + 1) * 4096); double a = amplitude_at(seg, hz, 48000); s += a * a; } return s; };
    emit("power_density_db_187_hz_over_6_khz", 10 * std::log10(power(187.5) / power(6000)));
    emit("power_density_db_187_hz_over_1500_hz", 10 * std::log10(power(187.5) / power(1500)));
    double m = 0; for (double q : x) m += q; emit("mean", m / x.size());
}
