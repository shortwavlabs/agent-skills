// A sawtooth set to 440 Hz must repeat every 48000/440 samples.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const double sr = 48000, f = 480;                                      // period exactly 100 samples
    BandlimitedSaw s; s.setFrequency((float)f, (float)sr); std::vector<double> y;
    for (int i = 0; i < 96000; i++) y.push_back(s.process((float)sr, (float)f));
    emit("finite", all_finite(y));
    double mean = 0; for (size_t i = 48000; i < y.size(); i++) mean += y[i]; mean /= 48000;
    double num = 0, den = 0;
    for (size_t i = 48000; i + 100 < y.size(); i++) { num += (y[i] - mean) * (y[i + 100] - mean); den += (y[i] - mean) * (y[i] - mean); }
    emit("autocorrelation_at_one_period", den > 0 ? num / den : 0);
    emit("fundamental_amplitude", amplitude_at(y, f, sr, 48000));         // an ideal sawtooth of +-1: 2/pi = 0.64
}
