// A small feedback delay network: four delay lines through an orthogonal (Householder) matrix, a gain per line
// set from the decay time, a one-pole lowpass per line for a darker tail, and four all-pass sections ahead of it
// for density. Written for this skill; no code taken from elsewhere. Tested by tests.cpp.
// When this structure fits, what it costs and what was measured: ../references/reverb-design.md.
//
// It is the smallest network that shows the method, not a finished reverberator: four lines are few.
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
    // Allocates: call it before audio starts. Memory: about 0.17 s of samples.
    void prepare(float sampleRate) {
        sr = sampleRate;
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
        seconds = seconds < 0.05f ? 0.05f : seconds > 60.0f ? 60.0f : seconds;
        for (int i = 0; i < N; i++) gain[i] = std::pow(10.0f, -3.0f * (float)line[i].size() / (seconds * sr));
    }
    // Above this frequency the tail decays faster. At or above half the sample rate: no damping.
    void setDamping(float hz) {
        damp = hz >= 0.5f * sr ? 1.0f : 1.0f - std::exp(-6.2831853f * hz / sr);
    }
    size_t lineLength(int i) const { return line[i].size(); }

    void process(float in, float& left, float& right) {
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
