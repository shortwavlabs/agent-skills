#include "rbj.hpp"
int main() {
    FRAGMENT()
#include "snippet.inc"
    END_FRAGMENT()
    emit("gain_db_at_10_hz", response_db(10)); emit("gain_db_at_cutoff", response_db(fc)); emit("gain_db_at_10_khz", response_db(10000));
}
