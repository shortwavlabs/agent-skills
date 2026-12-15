#include "check.hpp"
#include "snippet.inc"
int main() {
    for (double hz : {440.0, 8000.0}) {
        SVFOscillator o; o.setFrequency((float)hz, 48000); std::vector<double> y;
        for (int i = 0; i < 480000; i++) { o.process(); y.push_back(o.sine()); }
        emit(hz < 1000 ? "cents_error_at_440_hz" : "cents_error_at_8_khz", 1200 * std::log2(frequency_of(y, 48000) / hz));
        emit(hz < 1000 ? "sine_peak_at_440_hz" : "sine_peak_at_8_khz", peak(y, 432000));
    }
}
