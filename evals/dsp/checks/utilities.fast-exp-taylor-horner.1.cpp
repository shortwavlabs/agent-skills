// "4th-order Taylor, max error 0.36% in [-1,1]"
#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0;
    for (int i = -1000; i <= 1000; i++) { double x = i / 1000.0; worst = std::max(worst, std::fabs(fastExp4((float)x) / std::exp(x) - 1)); }
    emit("fastExp4_max_relative_error", worst);
}
