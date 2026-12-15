#include "check.hpp"
#include "snippet.inc"
int main() {
    double worst = 0;
    for (double hz : {100.0, 1000.0, 10000.0}) { AllPassFilter a; a.setCoefficient(0.5f); worst = std::max(worst, std::fabs(db(gain_at(hz, 48000, [&](float in) { return a.process(in); })))); }
    emit("worst_gain_deviation_db", worst);
}
