#include "check.hpp"
#include "snippet.inc"
int main() {
    bool finite = true; double worst = 0;
    for (int i = -4000; i <= 4000; i++) for (float k : {1.0f, 4.0f, 20.0f}) { double v = variableClip(i / 1000.0f, k), u = fastVariableClip(i / 1000.0f, k); finite = finite && std::isfinite(v) && std::isfinite(u); worst = std::max(worst, std::fabs(v)); }
    emit("finite", finite); emit("largest_output_of_variableClip", worst);
}
