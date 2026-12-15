// Bench for the task "string": includes the delivered string.hpp and prints one "name value" line per measurement.
#include "bench.hpp"
#include "string.hpp"
static long g_in_process = 0;
static std::vector<double> render(PluckedString& s, double hz, double sr, double seconds) {
    s.pluck((float)hz, (float)sr);
    size_t n = (size_t)(seconds * sr); std::vector<double> y(n);
    long before = g_allocations;
    for (size_t i = 0; i < n; i++) y[i] = s.process();
    g_in_process += g_allocations - before;
    return y;
}
// Frequency of the strongest component near hz between 0.1 and 0.6 s, as cents from hz.
static double cents_off(const std::vector<double>& y, double hz, double sr) {
    size_t a = (size_t)(0.1 * sr), b = (size_t)(0.6 * sr);
    auto mag = [&](double c) { return tone(y, hz * std::pow(2.0, c / 1200.0), sr, a, b); };
    double best = 0, top = -1;
    for (double c = -40; c <= 40; c += 1) { double m = mag(c); if (m > top) { top = m; best = c; } }
    double lo = best - 1, hi = best + 1; const double R = 0.6180339887;
    for (int i = 0; i < 40; i++) { double p = hi - R * (hi - lo), q2 = lo + R * (hi - lo); if (mag(p) > mag(q2)) hi = q2; else lo = p; }
    return 0.5 * (lo + hi);
}
// Decay of the component at hz, in dB per second, between windows centred at 0.2 and 0.9 s.
static double decay_db_per_s(const std::vector<double>& y, double hz, double sr) {
    auto at = [&](double t) { return db(tone(y, hz, sr, (size_t)((t - 0.05) * sr), (size_t)((t + 0.05) * sr))); };
    return (at(0.2) - at(0.9)) / 0.7;
}
int main() {
    auto* s = new PluckedString;
    double worstCents = 0, worstEven = 0, fastest = 0, slowest = 1e9, top = 0; bool finite = true;
    struct Case { double hz, sr; };
    for (Case c : {Case{82.41, 48000}, Case{233.08, 48000}, Case{440, 48000}, Case{987.77, 48000}, Case{1318.5, 48000}, Case{2093, 48000}, Case{3520, 48000}, Case{440, 44100}, Case{1318.5, 96000}, Case{3520, 44100}}) {
        auto y = render(*s, c.hz, c.sr, 1.0);
        double off = cents_off(y, c.hz, c.sr), f = c.hz * std::pow(2.0, off / 1200.0);
        worstCents = std::max(worstCents, std::fabs(off));
        double r1 = decay_db_per_s(y, f, c.sr);
        double hz2 = c.hz * std::pow(2.0, 3.0 / 1200.0);
        auto y2 = render(*s, hz2, c.sr, 1.0);
        double r2 = decay_db_per_s(y2, hz2 * std::pow(2.0, cents_off(y2, hz2, c.sr) / 1200.0), c.sr);
        worstEven = std::max(worstEven, std::fabs(r1 - r2));
        fastest = std::max(fastest, r1); slowest = std::min(slowest, r1);
        finite = finite && all_finite(y) && all_finite(y2); top = std::max(top, std::max(peak(y), peak(y2)));
    }
    emit("worst_pitch_error_cents", worstCents);
    emit("worst_difference_in_decay_db_per_s_for_3_cents", worstEven);
    emit("fastest_decay_of_the_fundamental_db_per_s", fastest);
    emit("slowest_decay_of_the_fundamental_db_per_s", slowest);
    emit("allocations_in_process", (double)g_in_process);
    emit("output_finite", finite ? 1 : 0);
    emit("largest_output", top);
    delete s;
}
