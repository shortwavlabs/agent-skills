#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0; bool finite = true;
    for (int i = -10000; i <= 10000; i++) { double v = foldBack(i / 1000.0f, 1.0f); finite = finite && std::isfinite(v); worst = std::max(worst, std::fabs(v)); }
    emit("finite", finite); emit("largest_output_for_threshold_1", worst);
    emit("identity_below_threshold", foldBack(0.5f, 1.0f));
}
