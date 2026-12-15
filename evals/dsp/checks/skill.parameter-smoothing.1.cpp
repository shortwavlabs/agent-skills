// "Time-based smoothing coefficient", in SKILL.md. The fragment is a function body.
#include "check.hpp"
int main() {
    float smoothTimeMs = 100.0f, sampleRate = 48000.0f, smoothedValue = 0.0f, targetValue = 1.0f; int n = 0;
    while (n < 1000000) {
#include "snippet.inc"
        if (smoothedValue >= 0.6321f) break;
        n++;
    }
    emit("time_to_63_percent_ms", n / 48.0);
}
