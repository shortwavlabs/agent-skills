#include "check.hpp"
#include "snippet.inc"
int main() {
    DCBlocker d; d.init(48000, 20); float y = 0;
    for (int i = 0; i < 96000; i++) y = d.process(1.0f);
    emit("dc_gain_db_after_2_s", db(std::fabs(y)));
    DCBlocker e; e.init(48000, 20); emit("gain_db_at_1_khz", db(gain_at(1000, 48000, [&](float in) { return e.process(in); })));
    DCBlocker g; g.init(48000, 20); emit("gain_db_at_cutoff", db(gain_at(20, 48000, [&](float in) { return g.process(in); }, 480000)));
}
