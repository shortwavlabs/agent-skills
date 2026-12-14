#include "check.hpp"
#include "snippet.inc"
int main() {
    ExponentialParameter p; p.init(20.0f, 20000.0f);
    emit("map_0", p.map(0.0f)); emit("map_1", p.map(1.0f)); emit("map_half_over_geometric_mean", p.map(0.5f) / std::sqrt(20.0 * 20000.0));
}
