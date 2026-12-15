// Noise must not be a constant.
#include "check.hpp"
#include "snippet.inc"
int main() {
    PinkNoise p; std::vector<int> v;
    for (int i = 0; i < 100000; i++) v.push_back(p.generate());
    std::sort(v.begin(), v.end());
    emit("distinct_output_values", (double)(std::unique(v.begin(), v.end()) - v.begin()));
}
