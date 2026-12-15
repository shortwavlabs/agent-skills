#include "check.hpp"
#include "snippet.inc"
int main() {
    PeakFollower p; p.init(48000, 0.1f); p.process(1.0f); float v = 0;
    for (int i = 0; i < 4800; i++) v = p.process(0.0f);
    emit("value_one_half_life_after_a_peak", v);
    emit("follows_a_negative_peak", p.process(-2.0f));
}
