// A limiter with a ceiling of 0 dB must not put out more than 1.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const double sr = 48000; LookaheadLimiter l; l.init((float)sr, 5, 50, 0);
    std::vector<double> y;
    for (int i = 0; i < 48000; i++) {
        double a = (i > 12000 && i < 24000) ? 4.0 : 0.25;                 // a 24 dB burst
        y.push_back(l.process((float)(a * std::sin(2 * PI * 1000 * i / sr))));
    }
    emit("finite", all_finite(y));
    emit("peak_output_over_ceiling_db", db(peak(y)));
    emit("gain_of_quiet_signal_db", db(peak(std::vector<double>(y.begin() + 2400, y.begin() + 9600)) / 0.25));
}
