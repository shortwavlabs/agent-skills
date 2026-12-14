#include "check.hpp"
#include "snippet.inc"
int main() {
    WavetableOsc o; o.setFrequency(480, 48000); std::vector<double> y, z;
    for (int i = 0; i < 48000; i++) y.push_back(o.process());
    emit("finite", all_finite(y)); emit("cents_error_at_480_hz", 1200 * std::log2(frequency_of(y, 48000, 100) / 480)); emit("peak", peak(y));
    WavetableOsc c; c.setFrequency(480, 48000);
    for (int i = 0; i < 48000; i++) z.push_back(c.processCubic());
    emit("cubic_finite", all_finite(z)); emit("cubic_fundamental_amplitude", amplitude_at(z, 480, 48000));
}
