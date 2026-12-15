// Claim: -ffast-math "sets the DAZ/FTZ bits". This check is built with -ffast-math (see snippets.py) and looks
// whether a decaying value still becomes subnormal on the machine that runs it.
#include "check.hpp"
int main() {
    volatile float x = 1.0f, k = 0.5f; int subnormal = 0;
    for (int i = 0; i < 160; i++) { x = x * k; volatile float y = x; if (y != 0.0f && std::fabs(y) < FLT_MIN) subnormal++; }
    emit("subnormal_values_seen_with_fast_math", subnormal);
}
