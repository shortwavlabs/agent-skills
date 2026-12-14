#include "rbj.hpp"
int main() {
    FRAGMENT()
#include "snippet.inc"
    END_FRAGMENT()
    emit("gain_db_at_centre", response_db(fc)); emit("gain_db_at_10_hz", response_db(10)); emit("gain_db_at_20_khz", response_db(20000));
}
