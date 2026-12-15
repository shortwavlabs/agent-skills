// "2^(x-1) approximation for x in [0,1]. Max error 0.3%."
#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst_a = 0, worst_b = 0;
    for (int i = 0; i <= 1000; i++) {
        double x = i / 1000.0, y = fastExp2((float)x);
        worst_a = std::max(worst_a, std::fabs(y / std::pow(2.0, x - 1) - 1));
        worst_b = std::max(worst_b, std::fabs(y / std::pow(2.0, x) - 1));
    }
    emit("max_relative_error_against_2_to_x_minus_1", worst_a);
    emit("max_relative_error_against_2_to_x", worst_b);
}
