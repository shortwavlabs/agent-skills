// Must compile as given.
#include "check.hpp"
#include "snippet.inc"
int main() { RCFilter f; f.process(1.0f, 64.0f, 0.0f); emit("lowpass_finite", std::isfinite(f.getLowpass())); }
