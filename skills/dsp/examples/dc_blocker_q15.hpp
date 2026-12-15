// A DC blocker in 16-bit fixed point (Q15), y[n] = x[n] - x[n-1] + p * y[n-1], that reaches exact silence.
// Written for this skill; no code taken from elsewhere. The reasons for each choice: ../references/fixed-point.md.
// Tested by tests.cpp.
//
// The three choices that matter, each of which a test fails without:
//   1. The accumulator keeps the 15 bits a shift would discard, so a constant input decays to exactly 0 instead
//      of stopping some steps short (a dead band).
//   2. The sum is formed in a register wider than the result and saturated once, at the output. The output of
//      this filter can reach twice full scale (a step from the bottom of the range to the top), so it needs 17
//      bits and its fraction 15 more: 32 bits hold it with nothing to spare, and only in this order of
//      operations. 64 are used; on a processor where that costs too much, halve the input instead.
//   3. Nothing here overflows a signed integer, which C++ leaves undefined.
//
// Contract
//   Prepare:   setCutoff once (the default is 20 Hz at 48 kHz). No allocation anywhere; every call is safe in audio.
//   Ranges:    the cutoff is held to 1 .. 8192 steps of sampleRate / (2 pi 32768): 0.23 Hz to 1.9 kHz at 48 kHz.
//              The cutoff is computed by the small-angle formula, good for cutoffs far below the sample rate
//              (tested: 20 Hz at 48 kHz is 3 dB down within 0.2 dB); near the top of the range the true cutoff
//              differs. A cutoff that is zero, negative or not a number gives the lowest step; so does a sample
//              rate that is zero, negative or not a number, and setCutoff then returns 0.
//              Input and output are any int16_t.
//   Rate:      any; tested at 48 kHz.
//   Compiler:  right shift of a negative integer must be arithmetic. C++20 defines it so; C++17 leaves it to the
//              implementation, and the assertion below refuses a compiler that does otherwise.
//   Threads:   one thread at a time.
//   Not here:  stereo, block processing, a cutoff change without a small step in the output.
#pragma once
#include <cstdint>

static_assert((-1 >> 1) == -1 && (int64_t(-3) >> 1) == -2, "this code needs an arithmetic right shift");

class DcBlockerQ15 {
    int64_t acc = 0;        // the output, times 2^15, with its fraction
    int32_t prevX = 0;      // the last input, times 2^15
    int32_t prevY = 0;      // the last output before saturation
    int32_t oneMinusPole = 86;

public:
    // The cutoff moves in steps of sampleRate / (2 pi 32768): 0.23 Hz at 48 kHz. Returns the cutoff actually set.
    double setCutoff(double hz, double sampleRate) {
        if (!(sampleRate > 0.0)) { oneMinusPole = 1; return 0.0; }       // no usable rate: the lowest step
        const double step = sampleRate / (6.283185307179586 * 32768.0);
        double k = hz / step + 0.5;
        oneMinusPole = !(k >= 1.0) ? 1 : k > 8192.0 ? 8192 : (int32_t)k;     // written so that not-a-number gives 1
        return oneMinusPole * step;
    }
    void clear() { acc = 0; prevX = prevY = 0; }

    int16_t process(int16_t x) {
        acc -= prevX;
        prevX = (int32_t)x * 32768;
        acc += prevX;
        acc -= (int64_t)oneMinusPole * prevY;
        // An arithmetic shift (asserted above). It rounds toward minus infinity; the fraction stays in acc, so
        // no value is stuck (see fixed-point.md).
        prevY = (int32_t)(acc >> 15);
        return (int16_t)(prevY > 32767 ? 32767 : prevY < -32768 ? -32768 : prevY);
    }
};
