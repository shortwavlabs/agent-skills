// A first-order process with coefficient 0.9 has autocorrelation 0.9^k: the predictor is one coefficient of size 0.9.
#include "check.hpp"
#include "snippet.inc"
int main() {
    float R[8], a[8] = {}, K[8] = {};
    for (int k = 0; k < 8; k++) R[k] = std::pow(0.9f, (float)k);
    levinsonDurbin(R, 2, a, K);
    double first = std::max(std::fabs(a[0]), std::fabs(a[1])) ;            // conventions differ on where it is stored
    emit("size_of_first_predictor_coefficient", std::fabs(a[1]) > 0.5 ? std::fabs(a[1]) : first);
    emit("size_of_second_reflection_coefficient", std::min(std::fabs(K[1]), std::fabs(K[2])));
}
