#include "check.hpp"
#include "snippet.inc"
int main() { emit("errors", (clampf(2.0f, -1.0f, 1.0f) != 1.0f) + (clampf(-2.0f, -1.0f, 1.0f) != -1.0f) + (clampf(0.25f, -1.0f, 1.0f) != 0.25f)); }
