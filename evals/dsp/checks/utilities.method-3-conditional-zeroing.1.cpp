// A signal 200 dB down is 1e-10: far above the subnormal range (below 1.2e-38), and it must pass.
#include "check.hpp"
#include "snippet.inc"
int main() { emit("subnormal_becomes_zero", flushDenormal(1e-40f) == 0.0f); emit("value_of_1e_minus_16_kept", flushDenormal(1e-16f) != 0.0f); }
