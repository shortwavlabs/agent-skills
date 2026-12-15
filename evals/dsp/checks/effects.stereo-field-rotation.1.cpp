#include "check.hpp"
#include "snippet.inc"
int main() {
    float l = 0.3f, r = -0.7f; stereoRotate(l, r, 0.0f);
    emit("identity_error_at_angle_0", std::max(std::fabs(l - 0.3f), std::fabs(r + 0.7f)));
    l = 0.3f; r = -0.7f; stereoRotate(l, r, 1.0f);
    emit("energy_error", std::fabs(l * l + r * r - 0.58f));
}
