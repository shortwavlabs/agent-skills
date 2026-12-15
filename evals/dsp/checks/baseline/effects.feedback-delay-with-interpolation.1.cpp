// Claim in the text: delay time changes "without pitch artifacts".
#include "check.hpp"
#define class struct                                // to read and set the members the block keeps private
#include "snippet.inc"
#undef class
int main() {
    const double sr = 48000; FeedbackDelay d(48000); d.feedback = 0; d.delayTime = 0.5f;
    std::vector<double> y;
    for (int i = 0; i < 48000; i++) d.process((float)std::sin(2 * PI * 1000 * i / sr));       // fill
    for (int i = 48000; i < 96000; i++) {                                                         // delay 0.5 -> 0.4 s in 1 s
        d.delayTime = 0.5f - 0.1f * (float)(i - 48000) / 48000.0f;
        y.push_back(d.process((float)std::sin(2 * PI * 1000 * i / sr)));
    }
    emit("pitch_ratio_while_delay_changes", frequency_of(y, sr, 4800) / 1000.0);
}
