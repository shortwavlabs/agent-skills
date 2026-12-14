#include "check.hpp"
#include "snippet.inc"
int main() {
    EnvelopeDetector e; e.init(48000, 10, 100); int n = 0;
    while (e.process(1.0f) < 0.6321f && n < 1000000) n++;
    emit("attack_time_to_63_percent_ms", n / 48.0);
    for (int i = 0; i < 48000; i++) e.process(1.0f);
    n = 0; while (e.process(0.0f) > 0.3679f && n < 1000000) n++;
    emit("release_time_to_37_percent_ms", n / 48.0);
}
