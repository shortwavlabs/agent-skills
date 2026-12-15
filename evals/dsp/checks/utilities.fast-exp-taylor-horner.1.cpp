// The block: "0.37% at x = 1, 1.9% at x = -1".
#include "check.hpp"
#include "snippet.inc"
int main() {
    double pos = 0, neg = 0, six = 0;
    for (int i = 0; i <= 1000; i++) { double x = i / 1000.0; pos = std::max(pos, std::fabs(fastExp4((float)x) / std::exp(x) - 1)); neg = std::max(neg, std::fabs(fastExp4((float)-x) / std::exp(-x) - 1)); }
    for (int i = -1000; i <= 1000; i++) { double x = i / 1000.0; six = std::max(six, std::fabs(fastExp6((float)x) / std::exp(x) - 1)); }
    emit("fastExp4_max_relative_error_0_to_1", pos); emit("fastExp4_max_relative_error_minus_1_to_0", neg); emit("fastExp6_max_relative_error_minus_1_to_1", six);
}
