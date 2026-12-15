#include "check.hpp"
#include "snippet.inc"
int main() {
    volatile float a = -1.5f, b = 2.5f;
    emit("errors", (fastAbs(a) != 1.5f) + (fastAbs(b) != 2.5f) + (fastNeg(a) != 1.5f) + (fastNeg(b) != -2.5f));
    emit("fastSign_negative", fastSign(a)); emit("fastSign_positive", fastSign(b));
}
