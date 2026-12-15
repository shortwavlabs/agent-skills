// Must compile on the machine that runs the check; then be right.
#include "check.hpp"
#include "snippet.inc"
int main() { emit("fastInvSqrt_relative_error", std::fabs(fastInvSqrt(4.0f) / 0.5 - 1)); emit("fastSqrt11_of_9", fastSqrt11(9.0f)); }
