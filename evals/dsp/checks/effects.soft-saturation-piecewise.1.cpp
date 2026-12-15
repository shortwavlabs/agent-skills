#include "check.hpp"
#include "snippet.inc"
int main() {
    double jump = 0, worst = 0; float prev = softSaturation(0.0f, 0.5f);
    for (int i = 1; i <= 4000; i++) { float v = softSaturation(i / 1000.0f, 0.5f); jump = std::max(jump, (double)std::fabs(v - prev)); worst = std::max(worst, (double)std::fabs(v)); prev = v; }
    emit("largest_step_between_inputs_0p001_apart", jump); emit("largest_output", worst);
    emit("odd_symmetry_error", std::fabs(softSaturation(-0.8f, 0.5f) + softSaturation(0.8f, 0.5f)));
}
