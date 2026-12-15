// A table for a 1 kHz fundamental at 48 kHz may hold harmonics up to the 24th and nothing above.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const int N = 2048; std::vector<float> t(N); buildBandlimitedSaw(t.data(), N, 1000, 48000);
    auto h = [&](int k) { double c = 0, s = 0; for (int i = 0; i < N; i++) { c += t[i] * std::cos(2 * PI * k * i / N); s += t[i] * std::sin(2 * PI * k * i / N); } return 2 * std::sqrt(c * c + s * s) / N; };
    emit("harmonic_2_over_harmonic_1", h(2) / h(1)); emit("harmonic_30_db_below_harmonic_1", db(h(30) / h(1)));
    double pk = 0; for (float v : t) pk = std::max(pk, (double)std::fabs(v)); emit("peak", pk);
}
