// "Partial analysis": the first partial of a 100 Hz tone of amplitude 1, and the third of a tone with a third partial of 0.25.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const int N = 48000; std::vector<float> x(N); float amp[4] = {};
    for (int i = 0; i < N; i++) x[i] = (float)(std::sin(2 * PI * 100 * i / 48000.0) + 0.25 * std::sin(2 * PI * 300 * i / 48000.0));
    partialAnalysis(x.data(), N, 100.0f, 3, amp, 48000.0f);
    emit("first_partial_of_100_hz_tone", amp[1]);
    emit("third_partial_of_100_hz_tone", amp[3]);
    emit("second_partial_of_100_hz_tone", amp[2]);
}
