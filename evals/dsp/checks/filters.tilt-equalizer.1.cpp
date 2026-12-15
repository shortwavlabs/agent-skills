// gain 0 changes nothing; elsewhere the measured gain is that of the entry's equations, worked out here in double:
// H(z) = 1 + hgain + (lgain - hgain) * a0 / (1 - b1 / z). Pivot 1 kHz. The far ends tend to +6 and -30 dB.
#include "check.hpp"
#include <complex>
#include "snippet.inc"
double want(double gain, double hz) {
    const double sr = 48000, amp = 6 / std::log(2.0), g1 = gain > 0 ? -5 * gain : -gain, g2 = gain > 0 ? gain : 5 * gain;
    const double lg = std::exp(g1 / amp) - 1, hg = std::exp(g2 / amp) - 1, om = 2 * PI * 1000, n = 1 / (3 * sr + om);
    std::complex<double> z = std::polar(1.0, 2 * PI * hz / sr);
    return db(std::abs(1.0 + hg + (lg - hg) * (2 * om * n) / (1.0 - (3 * sr - om) * n / z)));
}
int main() {
    auto g = [](float gain, double hz) { TiltEQ t; t.init(1000, gain, 48000); return db(gain_at(hz, 48000, [&](float in) { return t.process(in); })); };
    emit("gain_db_at_1_khz_with_gain_0", g(0, 1000));
    double worst = 0;
    for (double gain : {6.0, -6.0, 3.0}) for (double hz : {20.0, 200.0, 1000.0, 5000.0, 20000.0}) worst = std::max(worst, std::fabs(g((float)gain, hz) - want(gain, hz)));
    emit("worst_difference_from_the_entrys_equations_db", worst);
    emit("gain_db_at_20_khz_with_gain_6", g(6, 20000)); emit("gain_db_at_20_hz_with_gain_minus_6", g(-6, 20));
}
