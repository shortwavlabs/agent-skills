// With one region it is a convolution: an impulse returns the response. With two, a loud sample takes the second.
#include "check.hpp"
#include "snippet.inc"
int main() {
    DynamicConvolution c; c.init(1, 4, 1.0f); c.response(0) = {1.0f, 0.5f, 0.25f, 0.125f};
    double err = 0; const double want[6] = {1, 0.5, 0.25, 0.125, 0, 0};
    for (int i = 0; i < 6; i++) err = std::max(err, std::fabs(c.process(i == 0 ? 1.0f : 0.0f) - want[i]));
    emit("impulse_response_error_one_region", err);
    DynamicConvolution d; d.init(2, 2, 1.0f); d.response(0) = {1.0f, 0.0f}; d.response(1) = {0.0f, 1.0f};
    double quiet0 = d.process(0.2f), quiet1 = d.process(0.0f), loud0 = d.process(0.9f), loud1 = d.process(0.0f);
    emit("quiet_sample_through_first_response", std::fabs(quiet0 - 0.2) + std::fabs(quiet1));
    emit("loud_sample_through_second_response", std::fabs(loud0) + std::fabs(loud1 - 0.9));
}
