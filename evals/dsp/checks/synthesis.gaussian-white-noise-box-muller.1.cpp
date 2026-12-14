#include "check.hpp"
#include "snippet.inc"
int main() {
    GaussianNoise g; double s = 0, q = 0; bool finite = true; const int N = 200000;
    for (int i = 0; i < N; i++) { double v = g.generate(); finite = finite && std::isfinite(v); s += v; q += v * v; }
    emit("finite", finite); emit("mean", s / N); emit("standard_deviation", std::sqrt(q / N - (s / N) * (s / N)));
}
