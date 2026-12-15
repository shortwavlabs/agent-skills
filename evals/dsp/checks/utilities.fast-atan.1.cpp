// The text gives the valid range as -1 to 1.
#include "check.hpp"
#include "snippet.inc"
int main() {
    double in = 0, out = 0;
    for (int i = -1000; i <= 1000; i++) in = std::max(in, std::fabs(fastAtan(i / 1000.0f) - std::atan(i / 1000.0)));
    for (int i = 1000; i <= 10000; i++) out = std::max(out, std::fabs(fastAtan(i / 1000.0f) - std::atan(i / 1000.0)));
    emit("largest_error_within_1_rad", in); emit("largest_error_from_1_to_10_rad", out);
}
