#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0; std::vector<float> seen;
    for (int i = -1000; i <= 1000; i++) { float x = i / 1000.0f, v = bitcrush(x, 4.0f); worst = std::max(worst, (double)std::fabs(v - x)); seen.push_back(v); }
    std::sort(seen.begin(), seen.end());
    emit("largest_error_at_4_bits", worst); emit("levels_at_4_bits", (double)(std::unique(seen.begin(), seen.end()) - seen.begin()));
}
