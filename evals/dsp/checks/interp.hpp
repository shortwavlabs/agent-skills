// For the four-point interpolators: P(m1, 0, 1, 2 samples, fraction). Ends, a straight line, and a sine at a tenth of the rate.
#include "check.hpp"
template <class P> void interpolator(P&& p) {
    emit("error_at_fraction_0", std::fabs(p(1.0f, 2.0f, 5.0f, 3.0f, 0.0f) - 2.0f));
    emit("error_at_fraction_1", std::fabs(p(1.0f, 2.0f, 5.0f, 3.0f, 1.0f) - 5.0f));
    emit("error_on_a_straight_line", std::fabs(p(1.0f, 2.0f, 3.0f, 4.0f, 0.3f) - 2.3f));
    double worst = 0;
    for (int i = 0; i < 1000; i++) {
        double t = i * 0.37, fr = (i % 97) / 97.0; auto s = [&](double n) { return (float)std::sin(2 * PI * 0.1 * (t + n)); };
        worst = std::max(worst, std::fabs(p(s(-1), s(0), s(1), s(2), (float)fr) - std::sin(2 * PI * 0.1 * (t + fr))));
    }
    emit("largest_error_on_a_sine_at_a_tenth_of_the_rate", worst);
}
