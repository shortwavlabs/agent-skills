// The block states its own definition of a time: from 100% to 1%. The first version of this check measured the time
// to 63%, which is another definition, and failed the block for it. Corrected after the first run.
#include "check.hpp"
#include "snippet.inc"
int main() {
    EnvelopeDetector e; e.init(48000, 10, 100); int n = 0;
    while (e.process(1.0f) < 0.99f && n < 1000000) n++;
    emit("attack_time_to_99_percent_ms", n / 48.0);
    for (int i = 0; i < 48000; i++) e.process(1.0f);
    n = 0; while (e.process(0.0f) > 0.01f && n < 1000000) n++;
    emit("release_time_to_1_percent_ms", n / 48.0);
}
