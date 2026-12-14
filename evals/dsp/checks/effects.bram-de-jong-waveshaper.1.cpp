#include "check.hpp"
#include "snippet.inc"
int main() {
    bool finite = true; double worst = 0;
    for (int i = -1000; i <= 1000; i++) for (float a : {0.0f, 0.5f, 0.99f}) { double v = waveshaper(i / 1000.0f, a); finite = finite && std::isfinite(v); worst = std::max(worst, std::fabs(v)); }
    emit("finite_for_inputs_within_1", finite); emit("largest_output", worst);
}
