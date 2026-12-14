// The comment in the block says it "produces 2nd harmonic from sinusoid input"; the heading says 3rd.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const double sr = 48000; std::vector<double> y;
    for (int i = 0; i < 48000; i++) y.push_back(polynomialDistort((float)std::sin(2 * PI * 1000 * i / sr)));
    emit("second_harmonic_db", db(amplitude_at(y, 2000, sr)));
    emit("third_harmonic_db", db(amplitude_at(y, 3000, sr)));
}
