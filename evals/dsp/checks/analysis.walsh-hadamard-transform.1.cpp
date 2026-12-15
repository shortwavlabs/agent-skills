#include "check.hpp"
#include "snippet.inc"
int main() {
    std::vector<int> d = {3, -1, 4, 1, -5, 9, 2, -6}, o = d;
    FWHT(d); FWHT(d);
    int worst = 0; for (int i = 0; i < 8; i++) worst = std::max(worst, std::abs(d[i] - 8 * o[i]));
    emit("error_of_transform_applied_twice", worst);
}
