#include "check.hpp"
#include "snippet.inc"
int main() {
    TaylorSineOsc o; o.setFrequency(440, 48000); std::vector<double> y;
    for (int i = 0; i < 96000; i++) y.push_back(o.process());
    emit("finite", all_finite(y)); emit("cents_error_at_440_hz", 1200 * std::log2(frequency_of(y, 48000) / 440));
    emit("fundamental_amplitude", amplitude_at(y, 440, 48000)); emit("third_harmonic_db", db(amplitude_at(y, 1320, 48000)));
}
