// A constant quarter of full scale at 16 bits: the mean of the quantized output is a quarter of 32768, whatever the dither.
#include "check.hpp"
#include "snippet.inc"
// The error of the output (output minus input, in LSB) is shaped: 1 - 1/z + 0.5/z^2 passes 0.5 at DC and 2.5 at Nyquist, 14 dB apart.
static double band(const std::vector<double>& e, double hz) { double p = 0; for (int k = 0; k < 40; k++) { std::vector<double> seg(e.begin() + k * 4096, e.begin() + (k + 1) * 4096); double a = amplitude_at(seg, hz, 48000); p += a * a; } return p; }
int main() {
    TriangularDither d; d.init(16); double s = 0; const int N = 200000; std::vector<int> seen;
    for (int i = 0; i < N; i++) { int v = d.process(0.25f); s += v; seen.push_back(v); }
    std::sort(seen.begin(), seen.end());
    emit("mean_output_over_8192", s / N / 8192.0); emit("distinct_output_values", (double)(std::unique(seen.begin(), seen.end()) - seen.begin()));
    { TriangularDither t; t.init(16); std::vector<double> e; for (int i = 0; i < 4096 * 40; i++) { float in = 0.25f + 0.1f * (float)std::sin(0.01 * i); e.push_back(t.process(in) - 32768.0 * in); }
      emit("error_power_db_23_khz_over_500_hz", 10 * std::log10(band(e, 23000) / band(e, 500))); }
}
