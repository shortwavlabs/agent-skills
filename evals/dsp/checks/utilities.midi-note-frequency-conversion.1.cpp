// The block's third function calls a function of another block; the check gives it the exact one.
#include "check.hpp"
inline float fastPower(float f, int n) { return std::pow(f, (float)n); }
#include "snippet.inc"
int main() {
    emit("midiToFreq_69", midiToFreq(69)); emit("freqToMidi_440", freqToMidi(440.0)); emit("freqToMidi_430", freqToMidi(430.0));
    emit("fastMidiToFreq_69", fastMidiToFreq(69)); emit("fastMidiToFreq_60", fastMidiToFreq(60));
}
