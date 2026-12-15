// Equal hops give the input back away from the ends; a doubled synthesis hop doubles the length and halves the level.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const int N = 48000, hop = 256; std::vector<float> in(N), out(N + 2 * hop, 0.0f);
    for (int i = 0; i < N; i++) in[i] = (float)std::sin(2 * PI * 440 * i / 48000.0);
    timeStretch(in.data(), out.data(), N, hop, hop);
    double worst = 0; for (int i = 2 * hop; i < N - 4 * hop; i++) worst = std::max(worst, (double)std::fabs(out[i] - in[i]));
    emit("largest_difference_at_equal_hops", worst);
    std::vector<float> two(2 * N + 2 * hop, 0.0f); std::vector<float> dc(N, 1.0f);
    timeStretch(dc.data(), two.data(), N, hop, 2 * hop);
    double sum = 0; for (int i = 4 * hop; i < 2 * N - 8 * hop; i++) sum += two[i];
    emit("mean_level_of_a_constant_at_double_hop", sum / (2 * N - 12 * hop));
    int last = 0; for (int i = 0; i < 2 * N + 2 * hop; i++) if (two[i] != 0.0f) last = i;
    emit("output_length_over_input_length", (double)last / N);
}
