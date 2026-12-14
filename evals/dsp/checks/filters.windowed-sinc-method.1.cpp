// cutoff as a fraction of the sample rate and type 0 = lowpass are what the block's comments say.
#include "check.hpp"
#include "snippet.inc"
int main() {
    const int N = 101; std::vector<float> c(N); generateSincFIR(c.data(), N, 0.1f, 0);
    auto g = [&](double f) { double re = 0, im = 0; for (int i = 0; i < N; i++) { re += c[i] * std::cos(2 * PI * f * i); im -= c[i] * std::sin(2 * PI * f * i); } return db(std::sqrt(re * re + im * im)); };
    emit("gain_db_at_dc", g(0)); emit("gain_db_at_cutoff", g(0.1)); emit("gain_db_at_twice_cutoff", g(0.2));
    double asym = 0; for (int i = 0; i < N; i++) asym = std::max(asym, (double)std::fabs(c[i] - c[N - 1 - i]));
    emit("asymmetry", asym);
}
