// One thread only: order and capacity. Whether it is safe between two threads is not what this shows.
#include "check.hpp"
#include "snippet.inc"
int main() {
    LockFreeFIFO<int, 8> q; int accepted = 0, v = 0, errors = 0;
    for (int i = 0; i < 20; i++) if (q.push(i)) accepted++;
    for (int i = 0; i < accepted; i++) { if (!q.pop(v) || v != i) errors++; }
    emit("accepted_of_size_8", accepted); emit("order_errors", errors); emit("empty_pop_refused", !q.pop(v));
}
