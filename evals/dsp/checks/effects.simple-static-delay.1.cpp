#include "check.hpp"
#include "snippet.inc"
int main() {
    SimpleDelay d(100); int at = -1;
    for (int i = 0; i < 300; i++) if (d.process(i == 0 ? 1.0f : 0.0f) != 0.0f && at < 0) at = i;
    emit("delay_in_samples", at);
}
