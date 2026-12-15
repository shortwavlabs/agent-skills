#include "check.hpp"
#include "snippet.inc"
int main() {
    QuadraticEnvelope e; e.init(0.0f, 0.8f, 0.2f, 1000); std::vector<float> y;
    for (int i = 0; i <= 1000; i++) y.push_back(e.process());
    double m = 1e9, f = 1e9; for (int i = 498; i <= 502; i++) m = std::min(m, (double)std::fabs(y[i] - 0.8f)); for (int i = 997; i <= 1000; i++) f = std::min(f, (double)std::fabs(y[i] - 0.2f));
    emit("error_at_the_middle", m); emit("error_at_the_end", f);
}
