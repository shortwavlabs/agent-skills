// "timeMs" from startLevel to endLevel: where is the level after that time?
#include "check.hpp"
#include "snippet.inc"
int main() {
    ExponentialEnvelope e; e.init(1.0f, 0.001f, 100.0f, 48000.0f); float v = 1;
    for (int i = 0; i < 4800; i++) v = e.process();
    emit("level_after_the_set_time_over_end_level", v / 0.001);
}
