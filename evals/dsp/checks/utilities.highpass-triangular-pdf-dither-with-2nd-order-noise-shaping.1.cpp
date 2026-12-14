// A constant quarter of full scale at 16 bits: the mean of the quantized output is a quarter of 32768, whatever the dither.
#include "check.hpp"
#include "snippet.inc"
int main() {
    TriangularDither d; d.init(16); double s = 0; const int N = 200000; std::vector<int> seen;
    for (int i = 0; i < N; i++) { int v = d.process(0.25f); s += v; seen.push_back(v); }
    std::sort(seen.begin(), seen.end());
    emit("mean_output_over_8192", s / N / 8192.0); emit("distinct_output_values", (double)(std::unique(seen.begin(), seen.end()) - seen.begin()));
}
