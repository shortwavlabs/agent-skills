#include "check.hpp"
#include "snippet.inc"
int main() {
    double lo = 1e9, hi = -1e9, s = 0, lo1 = 1e9, hi1 = -1e9; const int N = 200000;
    for (int i = 0; i < N; i++) { double v = fastRandomFloat(), u = fastRandom01(); lo = std::min(lo, v); hi = std::max(hi, v); s += v; lo1 = std::min(lo1, u); hi1 = std::max(hi1, u); }
    emit("fastRandomFloat_min", lo); emit("fastRandomFloat_max", hi); emit("fastRandomFloat_mean", s / N); emit("fastRandom01_min", lo1); emit("fastRandom01_max", hi1);
}
