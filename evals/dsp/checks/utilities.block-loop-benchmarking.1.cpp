// A positive finite figure, and ten times the work costs several times as much.
#include "check.hpp"
#include <chrono>
#include "snippet.inc"
int main() {
    volatile double sink = 0; volatile int n1 = 2000, n2 = 20000;
    auto work = [&](int n) { double a = 0; for (int i = 0; i < n; i++) a += std::sin(i * 0.001 + sink); sink = a; };
    double small = nanosecondsPerSample([&] { work(n1); }, 2000), big = nanosecondsPerSample([&] { work(n2); }, 2000);
    emit("is_a_positive_number", std::isfinite(small) && small > 0); emit("ten_times_the_work_over_once", big / small);
}
