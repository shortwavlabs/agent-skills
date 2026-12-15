#include "check.hpp"
#include "snippet.inc"
int main() {
    float l = 0.3f, r = -0.7f; stereoWidth(l, r, 1.0f);
    emit("identity_error_at_width_1", std::max(std::fabs(l - 0.3f), std::fabs(r + 0.7f)));
    l = 0.3f; r = -0.7f; stereoWidth(l, r, 0.0f);
    emit("left_minus_right_at_width_0", std::fabs(l - r)); emit("mono_level_at_width_0", l);
}
