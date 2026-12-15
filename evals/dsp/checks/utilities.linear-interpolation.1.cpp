#include "check.hpp"
#include "snippet.inc"
int main() { emit("error", std::fabs(linearInterp(2.0f, 4.0f, 0.25f) - 2.5f)); }
