// "The sum of LP + HP produces a perfectly flat magnitude response": needs something that processes a sample.
#include "check.hpp"
#include <type_traits>
#include <utility>
#include "snippet.inc"
template <class T, class = void> struct can_process : std::false_type {};
template <class T> struct can_process<T, std::void_t<decltype(std::declval<T&>().process(0.0f, std::declval<float&>(), std::declval<float&>()))>> : std::true_type {};
template <class T> double sum_gain(T& x) {
    if constexpr (can_process<T>::value) {
        float lp = 0, hp = 0;
        return db(gain_at(1000, 48000, [&](float in) { x.process(in, lp, hp); return lp + hp; }));
    } else {
        return NAN;
    }
}
int main() {
    LinkwitzRiley4 x; x.init(1000, 48000);
    emit("has_a_function_that_processes_a_sample", can_process<LinkwitzRiley4>::value);
    emit("sum_gain_db_at_crossover", sum_gain(x));
}
