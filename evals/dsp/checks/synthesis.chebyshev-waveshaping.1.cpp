#include "check.hpp"
#include "snippet.inc"
int main() {
    const float g[4] = {0, 0, 0, 1}; std::vector<double> y;
    for (int i = 0; i < 48000; i++) y.push_back(chebyshevWaveshaper((float)std::cos(2 * PI * 1000 * i / 48000.0), g, 3));
    emit("third_harmonic_amplitude", amplitude_at(y, 3000, 48000)); emit("fundamental_db", db(amplitude_at(y, 1000, 48000)));
}
