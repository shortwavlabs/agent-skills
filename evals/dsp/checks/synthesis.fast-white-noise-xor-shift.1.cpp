#include "check.hpp"
#include "snippet.inc"
int main() {
    FastWhiteNoise g; double s = 0, q = 0, pk = 0, lag = 0, prev = 0; const int N = 200000;
    for (int i = 0; i < N; i++) { double v = g.generate(); s += v; q += v * v; pk = std::max(pk, std::fabs(v)); lag += v * prev; prev = v; }
    emit("mean", s / N); emit("peak", pk); emit("correlation_at_lag_1", lag / q);
}
