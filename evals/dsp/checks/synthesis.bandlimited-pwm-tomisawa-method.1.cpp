#include "check.hpp"
#include "snippet.inc"
int main() {
    BandlimitedPWM o; o.setFrequency(480, 48000); std::vector<double> y;
    for (int i = 0; i < 96000; i++) y.push_back(o.process(480, 48000));
    emit("finite", all_finite(y)); emit("peak", peak(y)); emit("fundamental_amplitude", amplitude_at(y, 480, 48000, 48000));
    // a square at the default width: odd harmonics only, and the level steady after an hour's worth of phase
    emit("second_harmonic_over_fundamental_db", db(amplitude_at(y, 960, 48000, 48000) / amplitude_at(y, 480, 48000, 48000)));
    emit("third_harmonic_over_fundamental_db", db(amplitude_at(y, 1440, 48000, 48000) / amplitude_at(y, 480, 48000, 48000)));
}
