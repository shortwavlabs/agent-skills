// Bounded for each vowel on a sawtooth at 44.1 kHz, the vowels differ, and A puts its strongest partial where a
// soprano's first two formants lie (about 800 and 1150 Hz).
#include "check.hpp"
#include "snippet.inc"
int main() {
    const double sr = 44100, f0 = 110; bool ok = true; double centroid[5]; double strongest_a = 0;
    for (int v = 0; v < 5; v++) {
        FormantFilter f; f.setVowel(v); std::vector<double> y;
        for (int i = 0; i < 88200; i++) { double ph = std::fmod(f0 * i / sr, 1.0); y.push_back(f.process((float)(0.2 * (2 * ph - 1)))); }
        ok = ok && all_finite(y) && peak(y) < 100;
        double num = 0, den = 0, best = 0;
        for (int h = 1; h <= 60; h++) { double a = amplitude_at(y, h * f0, sr, 44100); num += a * h * f0; den += a; if (a > best) { best = a; if (v == 0) strongest_a = h * f0; } }
        centroid[v] = num / den;
    }
    emit("bounded_for_every_vowel", ok);
    emit("strongest_partial_of_a_hz", strongest_a);
    double lo = 1e9, hi = 0; for (double c : centroid) { lo = std::min(lo, c); hi = std::max(hi, c); }
    emit("spread_of_spectral_centroids_hz", hi - lo);
}
