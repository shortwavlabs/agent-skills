// The two shared variables: at a quarter of the rate w0 is a quarter turn, and alpha is sin(w0) / (2 Q).
#include "check.hpp"
int main() {
    float fc = 12000, sampleRate = 48000, Q = 0.5f;
#include "snippet.inc"
    emit("w0_over_a_quarter_turn", w0 / (PI / 2)); emit("alpha_at_q_one_half", alpha);
    { float fc = 1000, sampleRate = 48000, Q = 2;
#include "snippet.inc"
      emit("alpha_at_1_khz_q_2", alpha / (std::sin(2 * PI * 1000 / 48000) / 4)); }
}
