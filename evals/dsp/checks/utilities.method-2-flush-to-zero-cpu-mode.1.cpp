// After the call, a decaying value goes to zero without passing through subnormal values. No special flags.
#include "check.hpp"
#include "snippet.inc"
int main() {
    enableFlushToZero();
    volatile float x = 1.0f, k = 0.5f; int subnormal = 0;
    for (int i = 0; i < 160; i++) { x = x * k; volatile float y = x; if (y != 0.0f && std::fabs(y) < FLT_MIN) subnormal++; }
    emit("subnormal_values_seen_after_the_call", subnormal); emit("reaches_zero", x == 0.0f);
}
