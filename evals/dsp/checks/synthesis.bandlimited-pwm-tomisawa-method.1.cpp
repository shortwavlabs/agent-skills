#include "check.hpp"
#include "snippet.inc"
int main() {
    BandlimitedPWM o; o.setFrequency(480, 48000); std::vector<double> y;
    for (int i = 0; i < 96000; i++) y.push_back(o.process(480, 48000));
    emit("finite", all_finite(y)); emit("peak", peak(y)); emit("fundamental_amplitude", amplitude_at(y, 480, 48000, 48000));
}
