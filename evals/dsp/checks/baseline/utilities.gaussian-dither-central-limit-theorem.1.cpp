// The block before it was given its own generator: same statistics, from rand().
#include "check.hpp"
#include "snippet.inc"
int main() {
    const int n = 400000; double s = 0, q = 0, k = 0, lo = 1, hi = -1; std::vector<double> v(n);
    for (int i = 0; i < n; i++) { v[i] = gaussianDither(); s += v[i]; lo = std::min(lo, v[i]); hi = std::max(hi, v[i]); }
    double m = s / n; for (double x : v) { q += (x - m) * (x - m); k += (x - m) * (x - m) * (x - m) * (x - m); }
    double var = q / n;
    emit("mean", m); emit("standard_deviation_times_sqrt_4", std::sqrt(var) * 2); emit("excess_kurtosis", k / n / (var * var) - 3); emit("largest_magnitude", std::max(-lo, hi));
}
