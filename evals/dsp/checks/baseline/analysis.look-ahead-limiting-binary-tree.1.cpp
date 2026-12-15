// "tracking the maximum in a sliding window": after two values, the maximum is the larger.
#include "check.hpp"
#include "snippet.inc"
int main() {
    BinaryTreeLimiter t; t.init(8);
    t.add(0, 8, 5); t.add(0, 8, 3);
    emit("max_of_5_and_3", t.getMax());
}
