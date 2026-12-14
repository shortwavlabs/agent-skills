#include "check.hpp"
#include "snippet.inc"
int main() {
    RMSEnvelope e; e.init(48000, 50, 50); double sum = 0;
    for (int i = 0; i < 96000; i++) { double v = e.process((float)std::sin(2 * PI * 1000 * i / 48000.0)); if (i >= 48000) sum += v; }
    emit("reading_for_unit_sine", sum / 48000);
}
