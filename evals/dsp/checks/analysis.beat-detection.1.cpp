// Four loud low-frequency bursts are four beats.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const double sr = 48000; BeatDetector b; b.init((float)sr); int beats = 0;
    for (int i = 0; i < 4 * 24000; i++) {
        double a = (i % 24000) < 4800 ? 0.9 : 0.0;
        if (b.process((float)(a * std::sin(2 * PI * 60 * i / sr)), (float)sr)) beats++;
    }
    emit("beats_counted", beats);
}
