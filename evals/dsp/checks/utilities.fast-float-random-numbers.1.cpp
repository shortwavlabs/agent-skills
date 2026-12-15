#include "check.hpp"
#include "snippet.inc"
int main() {
    FastRandom r, q; double lo = 1e9, hi = -1e9, s = 0, lo1 = 1e9, hi1 = -1e9, c = 0, prev = 0; const int N = 200000;
    for (int i = 0; i < N; i++) { double v = r.bipolar(), u = q.unipolar(); lo = std::min(lo, v); hi = std::max(hi, v); s += v; lo1 = std::min(lo1, u); hi1 = std::max(hi1, u); c += v * prev; prev = v; }
    emit("fastRandomFloat_min", lo); emit("fastRandomFloat_max", hi); emit("fastRandomFloat_mean", s / N); emit("fastRandom01_min", lo1); emit("fastRandom01_max", hi1);
    emit("correlation_of_successive_values", c / N * 3);      // the variance of a uniform on -1..1 is a third
    FastRandom a, b; b.seed = 999; emit("two_generators_are_independent_objects", a.bipolar() != b.bipolar());
}
