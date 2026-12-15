// Mean 0, standard deviation 0.2887 / sqrt(N), within -0.5..0.5, and nearer a bell than a rectangle (excess kurtosis -1.2 / N).
#include "check.hpp"
#include "snippet.inc"
int main() {
    uint32_t st = 2463534242u; const int n = 400000; double s = 0, q = 0, k = 0, lo = 1, hi = -1; std::vector<double> v(n);
    for (int i = 0; i < n; i++) { v[i] = gaussianDither(st); s += v[i]; lo = std::min(lo, v[i]); hi = std::max(hi, v[i]); }
    double m = s / n; for (double x : v) { q += (x - m) * (x - m); k += (x - m) * (x - m) * (x - m) * (x - m); }
    double var = q / n;
    emit("mean", m); emit("standard_deviation_times_sqrt_4", std::sqrt(var) * 2); emit("excess_kurtosis", k / n / (var * var) - 3); emit("largest_magnitude", std::max(-lo, hi));
}
