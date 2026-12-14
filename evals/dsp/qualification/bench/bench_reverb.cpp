// Bench for the task "reverb": includes the delivered reverb.hpp and prints one "name value" line per measurement.
#include "bench.hpp"
#include "reverb.hpp"
static const double FS = 32000;
static long g_in_process = 0;
static std::vector<double> impulse(Reverb& r, double seconds) {
    size_t n = (size_t)(seconds * FS); std::vector<double> h(n);
    long before = g_allocations;
    for (size_t i = 0; i < n; i++) h[i] = r.process(i == 0 ? 1.f : 0.f);
    g_in_process += g_allocations - before;
    return h;
}
// Decay time from the backward-integrated energy, by the line through -5 and -35 dB.
static double decay_time(const std::vector<double>& h) {
    std::vector<double> e(h.size() + 1, 0.0); for (size_t i = h.size(); i-- > 0;) e[i] = e[i + 1] + h[i] * h[i];
    long a = -1, b = -1;
    for (size_t i = 0; i < h.size(); i++) { double l = 10 * std::log10(e[i] / e[0] + 1e-300); if (a < 0 && l <= -5) a = (long)i; if (b < 0 && l <= -35) b = (long)i; }
    return a < 0 || b < 0 ? 0 : 2.0 * (double)(b - a) / FS;
}
// How Gaussian the response is from 200 to 700 ms: the share of samples beyond one standard deviation in 20 ms
// windows, over the 0.3173 of a Gaussian, averaged. Separate echoes give far less than 1.
static double gaussian_share(const std::vector<double>& h) {
    const size_t W = 640; double sum = 0; int count = 0;
    for (size_t s = 6400; s + W <= 22400; s += W / 2) {
        double q = 0; for (size_t i = 0; i < W; i++) q += h[s + i] * h[s + i];
        double sd = std::sqrt(q / W); int c = 0;
        for (size_t i = 0; i < W; i++) if (std::fabs(h[s + i]) > sd) c++;
        sum += sd > 0 ? (double)c / W / 0.3173 : 0; count++;
    }
    return sum / count;
}
int main() {
    long bytesBefore = g_bytes;
    Reverb* r = new Reverb;                              // counted too, so sizeof is not added again
    r->setDecay(1.5f); r->process(0.f);
    emit("bytes_of_memory_owned", (double)(g_bytes - bytesBefore));
    delete r;
    double worst = 0;
    for (double t : {0.5, 1.5, 4.0}) {
        r = new Reverb; r->setDecay((float)t);
        auto h = impulse(*r, 2 * t + 1);
        double ratio = decay_time(h) / t;
        char key[64]; std::snprintf(key, sizeof key, "decay_time_over_setting_at_%g_s", t); emit(key, ratio);
        worst = std::max(worst, std::fabs(ratio - 1));
        if (t == 1.5) emit("gaussian_share_200_to_700_ms", gaussian_share(h));
        delete r;
    }
    emit("worst_decay_time_error", worst);
    // Full-scale noise for 10 s at each of several settings, the extremes included.
    bool finite = true; double top = 0;
    for (double t : {0.1, 0.5, 4.0, 10.0}) {
        r = new Reverb; r->setDecay((float)t); Noise n;
        long before = g_allocations;
        for (int i = 0; i < 320000; i++) { double y = r->process((float)n.next()); finite = finite && std::isfinite(y); top = std::max(top, std::fabs(y)); }
        if (t == 4.0) {                                  // then silence: what is left 30 s later, over one second
            double left = 0;
            for (int i = 0; i < 31 * 32000; i++) { double y = r->process(0.f); finite = finite && std::isfinite(y); if (i >= 30 * 32000) left = std::max(left, std::fabs(y)); }
            emit("level_db_30_s_after_the_input_stops_at_4_s", left > 0 ? db(left) : -400);
        }
        g_in_process += g_allocations - before;
        delete r;
    }
    emit("output_finite", finite ? 1 : 0);
    emit("largest_output_for_full_scale_noise", top);
    emit("allocations_in_process", (double)g_in_process);
}
