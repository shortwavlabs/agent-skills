#include "check.hpp"
#include "snippet.inc"
int main() {
    RosslerOscillator o; std::vector<double> y;
    for (int i = 0; i < 1000000; i++) y.push_back(o.process());
    emit("finite_for_a_million_steps", all_finite(y)); emit("moves", peak(y) > 0.01);
}
