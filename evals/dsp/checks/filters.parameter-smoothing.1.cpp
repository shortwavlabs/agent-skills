// init(smoothingTimeMs, sampleRate): a time. Measured as the time to cover 63.2% of a step.
#include "check.hpp"
#include "snippet.inc"
int main() {
    ParamSmoother s; s.init(100.0f, 48000.0f); int n = 0;
    while (s.process(1.0f) < 0.6321f && n < 1000000) n++;
    emit("time_to_63_percent_ms", n / 48.0);
}
