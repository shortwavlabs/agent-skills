// Run under the address and undefined-behaviour sanitizers: a report ends the program, and the run counts as unclean.
#include "check.hpp"
#include "snippet.inc"
int main() {
    emit("sizeof_long", sizeof(long));               // the block stores a float through a long*
    volatile float a = 3.0f, b = 16.0f;
    emit("fastPower_3_squared", fastPower(a, 2));          // "rough": within 25% of 9
    emit("fastRoot_16_square", fastRoot(b, 2));            // within 25% of 4
}
