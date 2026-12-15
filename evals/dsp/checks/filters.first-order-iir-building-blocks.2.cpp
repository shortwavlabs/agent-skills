// The text: this coefficient puts -3 dB at the cutoff while the cutoff is well below the sample rate.
#include "check.hpp"
double at(float cutoffHz) {
    float sampleRate = 48000.0f;
#include "snippet.inc"
    float s = 0;
    return db(gain_at(cutoffHz, sampleRate, [&](float in) { return s += f * (in - s); }));
}
int main() { emit("gain_db_at_cutoff_100_hz", at(100)); emit("gain_db_at_cutoff_1_khz", at(1000)); emit("gain_db_at_cutoff_2400_hz", at(2400)); }
