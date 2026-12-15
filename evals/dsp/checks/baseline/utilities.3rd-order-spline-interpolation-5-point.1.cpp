#include "interp.hpp"
#include "snippet.inc"
int main() { interpolator([](float a, float b, float c, float d, float f) { return spline3Interp(f, a, b, c, d); }); }
