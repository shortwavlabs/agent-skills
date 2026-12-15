// A small feedback delay network: four delay lines through an orthogonal (Householder) matrix, a gain per line
// set from the decay time, a one-pole lowpass per line for a darker tail, and four all-pass sections ahead of it
// for density. Written for this skill; no code taken from elsewhere. Tested by tests.cpp.
// When this structure fits, what it costs and what was measured: ../references/reverb-design.md.
//
// It is the smallest network that shows the method, not a finished reverberator: four lines are few.
//
// Contract
//   Prepare:   prepare(sampleRate) before use, outside the audio callback: it allocates about 0.18 s of samples.
//              It sets a decay of 1.5 s and no damping. Before prepare, process gives silence.
//   In audio:  process, setDecay, setDamping (each computes pow or exp: per block, not per sample).
//              clear() zeroes every line: its cost grows with the sample rate.
//   Ranges:    sample rate 8 kHz to 384 kHz (outside, or not a number: 48 kHz). Decay 0.05 s to 60 s (outside:
//              the nearer end; not a number: 0.05 s). Damping from 20 Hz up; at or above half the sample rate
//              there is none; below 20 Hz or not a number: 20 Hz.
//   Samples:   not checked. A non-finite input sample circulates until clear().
//   Rate:      tested at 44.1, 48 and 96 kHz.
//   Threads:   one thread at a time.
//   Not here:  parameter smoothing (a change of decay or damping is immediate), modulation, a dry path, more
//              lines. The level inside grows with the decay time: scale the input for long decays.
#pragma once
#include <cmath>
#include <cstddef>
#include <vector>

class FdnReverb {
    static constexpr int N = 4;
    std::vector<float> line[N], diff[N];
    size_t pos[N] = {}, dpos[N] = {};
    float gain[N] = {}, low[N] = {};
    float damp = 1.0f, sr = 48000.0f;

    static bool coprime(size_t a, size_t b) {
        while (b) { size_t t = a % b; a = b; b = t; }
        return a == 1;
    }
    static float quiet(float v) { return std::fabs(v) < 1e-15f ? 0.0f : v; }     // the tail ends at zero, not in subnormals

public:
    // Allocates: call it before audio starts. Memory: about 0.18 s of samples.
    void prepare(float sampleRate) {
        sr = sampleRate >= 8000.0f && sampleRate <= 384000.0f ? sampleRate : 48000.0f;
        const float seconds[N] = {0.0297f, 0.0371f, 0.0411f, 0.0437f};           // unequal, a few hundredths of a second
        const float diffuser[N] = {0.0047f, 0.0036f, 0.0127f, 0.0093f};
        for (int i = 0; i < N; i++) {
            size_t n = (size_t)(seconds[i] * sr);
            for (;; n++) {                                                       // no two lengths share a factor
                bool ok = true;
                for (int j = 0; j < i; j++) ok = ok && coprime(n, line[j].size());
                if (ok) break;
            }
            line[i].assign(n, 0.0f);
            diff[i].assign((size_t)(diffuser[i] * sr) | 1, 0.0f);
        }
        clear();
        setDecay(1.5f);
    }
    void clear() {
        for (int i = 0; i < N; i++) {
            line[i].assign(line[i].size(), 0.0f);
            diff[i].assign(diff[i].size(), 0.0f);
            pos[i] = dpos[i] = 0;
            low[i] = 0.0f;
        }
    }
    // Time for the tail to fall 60 dB, at low frequencies. Each line loses in one pass what the tail loses in
    // the time of that pass, so every mode decays at the same rate.
    void setDecay(float seconds) {
        seconds = !(seconds >= 0.05f) ? 0.05f : seconds > 60.0f ? 60.0f : seconds;
        for (int i = 0; i < N; i++) gain[i] = std::pow(10.0f, -3.0f * (float)line[i].size() / (seconds * sr));
    }
    // Above this frequency the tail decays faster. At or above half the sample rate: no damping.
    void setDamping(float hz) {
        if (!(hz >= 20.0f)) hz = 20.0f;
        damp = hz >= 0.5f * sr ? 1.0f : 1.0f - std::exp(-6.2831853f * hz / sr);
    }
    size_t lineLength(int i) const { return line[i].size(); }

    void process(float in, float& left, float& right) {
        if (line[0].empty()) { left = right = 0.0f; return; }  // not prepared
        for (int i = 0; i < N; i++) {                         // diffusion: all-pass sections, coefficient one half
            float d = diff[i][dpos[i]];
            float v = quiet(in - 0.5f * d);
            diff[i][dpos[i]] = v;
            dpos[i] = dpos[i] + 1 == diff[i].size() ? 0 : dpos[i] + 1;
            in = d + 0.5f * v;
        }
        float out[N], total = 0.0f;
        for (int i = 0; i < N; i++) {
            low[i] = quiet(low[i] + damp * (line[i][pos[i]] - low[i]));
            out[i] = low[i];
            total += out[i];
        }
        total *= 0.5f;                                        // Householder: I - (2 / N) * ones
        for (int i = 0; i < N; i++) {
            line[i][pos[i]] = quiet(in + gain[i] * (out[i] - total));
            pos[i] = pos[i] + 1 == line[i].size() ? 0 : pos[i] + 1;
        }
        left = out[0] - out[1] + out[2] - out[3];             // two orthogonal mixes of the lines, each summing to zero:
        right = out[0] + out[1] - out[2] - out[3];            // what the lines share cancels, and the outputs differ
    }
};
