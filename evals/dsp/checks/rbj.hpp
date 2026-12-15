// For the coefficient fragments of filters.md: they assign b0..a2 from fc, sampleRate, Q, dBgain, S, w0 and alpha.
#include "check.hpp"
#include <complex>
static float fc = 1000, sampleRate = 48000, Q = 0.70710678f, dBgain = 6, S = 1, b0, b1, b2, a0, a1, a2;
inline double response_db(double hz) {
    std::complex<double> z = std::polar(1.0, -2 * PI * hz / sampleRate);
    return db(std::abs(((double)b0 + (double)b1 * z + (double)b2 * z * z) / ((double)a0 + (double)a1 * z + (double)a2 * z * z)));
}
#define FRAGMENT() { float w0 = 2.0f * (float)PI * fc / sampleRate; float alpha = sinf(w0) / (2.0f * Q); (void)alpha; {
#define END_FRAGMENT() } }
