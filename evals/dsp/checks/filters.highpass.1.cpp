#include "rbj.hpp"
int main() {
    FRAGMENT()
#include "snippet.inc"
    END_FRAGMENT()
    emit("gain_db_at_20_khz", response_db(20000)); emit("gain_db_at_cutoff", response_db(fc)); emit("gain_db_at_100_hz", response_db(100));
}
