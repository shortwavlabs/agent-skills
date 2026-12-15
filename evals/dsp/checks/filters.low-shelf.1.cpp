#include "rbj.hpp"
int main() {
    FRAGMENT()
#include "snippet.inc"
    END_FRAGMENT()
    emit("gain_db_at_1_hz", response_db(1)); emit("gain_db_at_corner", response_db(fc)); emit("gain_db_at_20_khz", response_db(20000));
}
