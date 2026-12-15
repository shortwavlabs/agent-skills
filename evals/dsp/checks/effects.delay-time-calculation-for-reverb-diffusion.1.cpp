// Every line must imply the same reverberation time: 60 dB of decay after revTime of trips round its delay.
#include "check.hpp"
#include "snippet.inc"
int main() {
    auto lines = calculateDiffusionLines(8, 50.0f, 0.7f);
    double rt0 = -3.0 * lines[0].delayMs / std::log10(lines[0].gain), worst = 0, longest = 0, shortest = 1e9;
    for (auto& l : lines) {
        worst = std::max(worst, std::fabs(-3.0 * l.delayMs / std::log10(l.gain) / rt0 - 1));
        longest = std::max(longest, (double)l.delayMs); shortest = std::min(shortest, (double)l.delayMs);
    }
    emit("first_line_gain", lines[0].gain);
    emit("worst_relative_difference_of_implied_rt60", worst);
    emit("longest_delay_ms", longest);
    emit("shortest_over_longest", shortest / longest);
}
