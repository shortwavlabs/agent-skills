// The fragment uses b0..a2 normalized by a0 and four state variables: here they are members, because y1 at file scope
// collides with a function of <cmath>. Coefficients: a 1 kHz Butterworth lowpass at 48 kHz, computed here from the
// bilinear transform, not taken from the skill.
#include "check.hpp"
struct Biquad {
    float b0, b1, b2, a1, a2, x1 = 0, x2 = 0, y1 = 0, y2 = 0;
#include "snippet.inc"
};
int main() {
    double k = std::tan(PI * 1000 / 48000), q = std::sqrt(0.5), n = 1 / (1 + k / q + k * k);
    Biquad f, g; f.b0 = (float)(k * k * n); f.b1 = 2 * f.b0; f.b2 = f.b0; f.a1 = (float)(2 * (k * k - 1) * n); f.a2 = (float)((1 - k / q + k * k) * n); g = f;
    emit("gain_db_at_cutoff", db(gain_at(1000, 48000, [&](float in) { return f.processBiquad(in); })));
    emit("gain_db_at_100_hz", db(gain_at(100, 48000, [&](float in) { return g.processBiquad(in); })));
}
