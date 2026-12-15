#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0;
    for (int i = 1; i <= 100000; i++) { double x = i / 100.0; worst = std::max(worst, std::fabs(fastLog2((float)x) - std::log2(x))); }
    emit("largest_absolute_error_0p01_to_1000", worst);
}
