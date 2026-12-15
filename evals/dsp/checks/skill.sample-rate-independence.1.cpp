// The same cutoff in hertz gives the same angle per second at any rate: a quarter of the rate is a quarter turn.
#include "check.hpp"
static double at(float sampleRate, float cutoffHz) {
#include "snippet.inc"
    return w0;
}
int main() { emit("quarter_of_44100", at(44100, 11025) / (PI / 2)); emit("quarter_of_96000", at(96000, 24000) / (PI / 2)); emit("1_khz_at_96000_over_1_khz_at_48000", at(96000, 1000) / at(48000, 1000)); }
