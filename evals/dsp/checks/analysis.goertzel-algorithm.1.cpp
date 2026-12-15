// Both forms, for a unit sine exactly on the target: the size of the bin is N/2.
#include "check.hpp"
#include <complex>
#include "snippet.inc"
int main() {
    const int N = 4800; std::vector<float> x(N);
    for (int i = 0; i < N; i++) x[i] = (float)std::sin(2 * PI * 1000 * i / 48000.0 + 0.7);
    emit("magnitude_form_over_half_n", goertzelMagnitude(x.data(), N, 1000, 48000) / (N / 2.0));
    emit("first_form_over_half_n", std::abs(goertzel(x.data(), N, 1000, 48000)) / (N / 2.0));
}
