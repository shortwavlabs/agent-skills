// Must compile on the machine that runs the check.
#include "check.hpp"
#include "snippet.inc"
int main() { BlockBenchmark b; b.start(); emit("cycles_per_sample_is_a_number", std::isfinite((double)b.finish(64))); }
