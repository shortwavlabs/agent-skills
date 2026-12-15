// The closed form against the sum it stands for: sum over k = 0..N-1 of a^k sin(fi + k theta).
#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0;
    for (double theta : {0.1, 0.7, 2.9}) for (double a : {0.5, 0.9, 1.1}) for (double N : {1.0, 8.0, 40.0}) for (double fi : {0.0, 1.0}) {
        double sum = 0; for (int k = 0; k < (int)N; k++) sum += std::pow(a, k) * std::sin(fi + k * theta);
        worst = std::max(worst, std::fabs(DSF(theta, a, N, fi) - sum) / std::max(1.0, std::fabs(sum)));
    }
    emit("worst_relative_difference_from_the_sum", worst);
}
