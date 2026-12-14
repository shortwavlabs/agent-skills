#include "check.hpp"
#include "snippet.inc"
int main() {
    DoubleSampledSVF f; f.setCoefficients(1000, 0.0f, 48000);
    emit("low_gain_db_at_100_hz", db(gain_at(100, 48000, [&](float in) { return f.process(in); })));
    emit("low_gain_db_at_10_khz", db(gain_at(10000, 48000, [&](float in) { return f.process(in); })));
    DoubleSampledSVF g; g.setCoefficients(20000, 0.9f, 48000); std::vector<double> y; unsigned r = 1;
    for (int i = 0; i < 48000; i++) { r = r * 1664525u + 1013904223u; y.push_back(g.process((float)(r >> 8) / 8388608.0f - 1.0f)); }
    emit("bounded_at_20_khz", all_finite(y) && peak(y) < 100);
}
