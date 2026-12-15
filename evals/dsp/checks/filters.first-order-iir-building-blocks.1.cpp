// Each primitive against what its comment says, with f from the formula of the next block at 1 kHz.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const float f = 1.0f - expf(-2.0f * (float)PI * 1000.0f / 48000.0f); float s = 0;
    for (int i = 0; i < 48000; i++) leakyIntegrator(1.0f, s, f);
    emit("leaky_integrator_dc_gain_times_f", s * f);
    s = 0; emit("lowpass_gain_db_at_20_hz", db(gain_at(20, 48000, [&](float in) { return onePoleLowpass(in, s, f); })));
    s = 0; emit("lowpass_gain_db_at_cutoff", db(gain_at(1000, 48000, [&](float in) { return onePoleLowpass(in, s, f); })));
    s = 0; float t = 0; double d = 0;
    for (int i = 0; i < 4800; i++) { float in = (float)std::sin(0.3 * i); d = std::max(d, (double)std::fabs(onePoleLowpass(in, s, f) - onePoleLowpassAlt(in, t, 1.0f - f))); }
    emit("largest_difference_of_the_two_lowpass_forms", d);
    s = 0; emit("highpass_gain_db_at_cutoff", db(gain_at(1000, 48000, [&](float in) { return onePoleHighpass(in, s, f); })));
    s = 0; emit("highpass_gain_db_at_20_khz", db(gain_at(20000, 48000, [&](float in) { return onePoleHighpass(in, s, f); })));
    double worst = 0;
    for (double hz : {50.0, 1000.0, 10000.0, 20000.0}) { s = 0; worst = std::max(worst, std::fabs(db(gain_at(hz, 48000, [&](float in) { return onePoleAllpass(in, s, 0.6f); })))); }
    emit("allpass_worst_gain_db", worst);
}
