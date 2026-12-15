#include "check.hpp"
#include "snippet.inc"
int main() {
    NonlinearMoog f;                                                       // a small signal, so the model is nearly linear
    auto g = [&](double hz) { NonlinearMoog m; return db(gain_at(hz, 48000, [&](float in) { return m.process(0.01f * in, 1000, 0.0f, 48000); }) / 0.01); };
    emit("gain_db_at_50_hz", g(50)); emit("gain_db_at_cutoff", g(1000)); emit("gain_db_at_8_khz", g(8000));
    std::vector<double> y; unsigned r = 1;
    for (int i = 0; i < 48000; i++) { r = r * 1664525u + 1013904223u; y.push_back(f.process((float)(r >> 8) / 8388608.0f - 1.0f, 18000, 1.0f, 48000)); }
    emit("bounded_at_full_resonance", all_finite(y) && peak(y) < 100);
}
