#include "rbj.hpp"
int main() {
    Q = 2;
    FRAGMENT()
#include "snippet.inc"
    END_FRAGMENT()
    emit("peak_gain_db_minus_q_db", response_db(fc) - db(Q)); emit("gain_db_at_dc", response_db(0.001));
}
