// What the text now says: a moving delay shifts the pitch by its rate of change, and a step in the time is smoothed.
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
    emit("pitch_ratio_while_delay_shortens_10_percent_a_second", frequency_of(y, sr, 4800) / 1000.0);
    FeedbackDelay e(48000); e.feedback = 0; e.delayTime = 0.5f; double step = 0, prev = 0;        // a 50 Hz tone, then a jump of the time
    for (int i = 0; i < 96000; i++) {
        if (i == 60000) e.delayTime = 0.25f;
        double v = e.process((float)std::sin(2 * PI * 50 * i / sr));
        if (i > 48000) step = std::max(step, std::fabs(v - prev));
        prev = v;
    }
    emit("largest_step_after_a_jump_of_the_delay_time", step);
    FeedbackDelay f(48000); f.feedback = 0; f.delayTime = 0.25f; f.smoothed = 0.25f; double out = 0;   // steady: the delay is the one set
    for (int i = 0; i < 14000; i++) { double v = f.process(i == 0 ? 1.0f : 0.0f); if (std::fabs(v) > 0.5) out = i; }
    emit("delay_samples_at_a_quarter_of_48000", out);
}
