#include "check.hpp"
#include "snippet.inc"
int main() { emit("reversed_twice_is_the_same", reverseBits(reverseBits(0x12345678u)) == 0x12345678u); emit("reverse_of_1", (double)reverseBits(1u)); }
