#include "check.hpp"
#include "snippet.inc"
int main() {
    float lo, hi, bp, no;
    ChamberlinSVF f; f.setCoefficients(1000, 0.70710678f, 48000);
    emit("low_gain_db_at_100_hz", db(gain_at(100, 48000, [&](float in) { f.process(in, lo, hi, bp, no); return lo; })));
    emit("low_gain_db_at_cutoff", db(gain_at(1000, 48000, [&](float in) { f.process(in, lo, hi, bp, no); return lo; })));
    emit("high_gain_db_at_10_khz", db(gain_at(10000, 48000, [&](float in) { f.process(in, lo, hi, bp, no); return hi; })));
    ChamberlinSVF g; g.setCoefficients(12000, 0.70710678f, 48000); std::vector<double> y; unsigned r = 1;
    for (int i = 0; i < 48000; i++) { r = r * 1664525u + 1013904223u; g.process((float)(r >> 8) / 8388608.0f - 1.0f, lo, hi, bp, no); y.push_back(lo); }
    emit("bounded_at_quarter_rate", all_finite(y) && peak(y) < 100);     // the text states no limit of stability: informative
}
