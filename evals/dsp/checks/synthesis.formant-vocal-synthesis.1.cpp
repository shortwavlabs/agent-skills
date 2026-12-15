// A carrier must carry something.
#include "check.hpp"
#include "snippet.inc"
int main() {
    double m = 0;
    for (int i = 0; i < 4800; i++) m = std::max(m, (double)std::fabs(formantCarrier(i * 0.00123f, 0.5f)));
    emit("peak_output", m);
}
