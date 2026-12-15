// Width 0 changes nothing, a centred signal is never changed, and the side signal is scaled by 1 + width.
#include "check.hpp"
#include "snippet.inc"
int main() {
    float l = 0.3f, r = -0.2f; stereoEnhance(l, r, 0.0f);
    emit("change_at_width_0", std::fabs(l - 0.3f) + std::fabs(r + 0.2f));
    l = r = 0.4f; stereoEnhance(l, r, 1.5f);
    emit("change_of_a_centred_signal", std::fabs(l - 0.4f) + std::fabs(r - 0.4f));
    l = 0.3f; r = -0.2f; stereoEnhance(l, r, 1.0f);
    emit("side_gain_at_width_1", (l - r) / 0.5);
    emit("mid_change_at_width_1", std::fabs((l + r) - 0.1f));
}
