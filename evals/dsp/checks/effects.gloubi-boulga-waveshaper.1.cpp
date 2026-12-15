#include "check.hpp"
#include "snippet.inc"
int main() {
    bool finite = true; double worst = 0;
    for (int i = -100000; i <= 100000; i += 7) { double v = gloubiBoulga(i / 1000.0f); finite = finite && std::isfinite(v); worst = std::max(worst, std::fabs(v)); }
    emit("finite_for_inputs_to_100", finite); emit("largest_output", worst);
}
