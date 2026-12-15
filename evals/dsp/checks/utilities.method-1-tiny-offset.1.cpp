// A decaying state with the offset added each sample never becomes subnormal, and settles at offset / (1 - g).
#include "check.hpp"
int main() {
    volatile float state = 1.0f; const float g = 0.9f; int subnormal = 0;
    for (int i = 0; i < 5000; i++) {
        state = state * g;
#include "snippet.inc"
        float y = state; if (y != 0.0f && std::fabs(y) < FLT_MIN) subnormal++;
    }
    emit("subnormal_values_seen", subnormal); emit("settles_at_offset_over_one_minus_g", state / (1e-24 / 0.1));
}
