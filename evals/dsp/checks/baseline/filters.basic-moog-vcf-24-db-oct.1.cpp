// cutoff is "0..1"; the text does not say of what. Read: finite and bounded over the range, and where -3 dB falls.
#include "check.hpp"
#include "snippet.inc"
int main() {
    bool ok = true;
    for (float c : {0.01f, 0.1f, 0.5f, 0.9f, 1.0f}) for (float res : {0.0f, 2.0f, 3.9f}) {
        MoogVCF m; unsigned r = 1; double pk = 0;
        for (int i = 0; i < 24000; i++) { r = r * 1664525u + 1013904223u; double v = m.process((float)(r >> 8) / 8388608.0f - 1.0f, c, res); if (!std::isfinite(v)) ok = false; pk = std::max(pk, std::fabs(v)); }
        if (pk > 1000) ok = false;
    }
    emit("bounded_over_parameter_range", ok);
    auto g = [&](double hz) { MoogVCF m; return db(gain_at(hz, 48000, [&](float in) { return m.process(in, 0.1f, 0.0f); })); };
    emit("gain_db_at_20_hz_cutoff_0p1", g(20)); emit("gain_db_at_2400_hz_cutoff_0p1", g(2400));
}
