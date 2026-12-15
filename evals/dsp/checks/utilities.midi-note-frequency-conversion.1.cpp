#include "check.hpp"
#include "snippet.inc"
int main() {
    emit("midiToFreq_69", midiToFreq(69)); emit("freqToMidi_440", freqToMidi(440.0)); emit("freqToMidi_430", freqToMidi(430.0));
    emit("midiToFreq_60", midiToFreq(60));
    emit("C4", noteNameToMidi("C4")); emit("A4", noteNameToMidi("A4")); emit("A_sharp_3", noteNameToMidi("A#3")); emit("B_flat_2", noteNameToMidi("Bb2"));
    emit("C_minus_1", noteNameToMidi("C-1")); emit("lower_case_g9", noteNameToMidi("g9")); emit("not_a_note", noteNameToMidi("H2")); emit("empty", noteNameToMidi(""));
}
