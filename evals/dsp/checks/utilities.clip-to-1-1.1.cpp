#include "check.hpp"
#include "snippet.inc"
int main() { emit("errors", (clip(2.0f, -1.0f, 1.0f) != 1.0f) + (clip(-2.0f, -1.0f, 1.0f) != -1.0f) + (clip(0.25f, -1.0f, 1.0f) != 0.25f)); }
