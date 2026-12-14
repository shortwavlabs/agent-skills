// Case study 3: three reverberator structures given the same delay memory (8052 words at 32 kHz, a quarter of a second)
// and the same target decay of 1.5 s. Structures from the open literature, written here; delay lengths chosen here.
#include "check.hpp"
#include <chrono>
static const double FS = 32000, T60 = 1.5;
static double gain_for(double samples) { return std::pow(10.0, -3.0 * samples / (T60 * FS)); }
struct Delay { std::vector<double> b; int p = 0; explicit Delay(int n) : b(n, 0.0) {} double read() const { return b[p]; } void write(double v) { b[p] = v; p = (p + 1) % (int)b.size(); } };
struct Allpass { Delay d; double g; Allpass(int n, double g) : d(n), g(g) {} double run(double x) { double v = x - g * d.read(), y = d.read() + g * v; d.write(v); return y; } };

struct Combs {                                             // four parallel recirculating delays, optionally two all-passes after
    Delay c[4] = {Delay(1687), Delay(1601), Delay(2053), Delay(2251)}; Allpass a1{347, 0.7}, a2{113, 0.7}; bool series;
    explicit Combs(bool s) : series(s) {}
    double run(double x) { double s = 0; for (auto& d : c) { double y = x + gain_for((double)d.b.size()) * d.read(); d.write(y); s += y; } s *= 0.25; return series ? a2.run(a1.run(s)) : s; }
};
struct Network {                                           // four delays fed back through an orthogonal (Hadamard) matrix
    Delay d[4] = {Delay(1801), Delay(1933), Delay(2111), Delay(2207)}; bool lossless;
    explicit Network(bool l = false) : lossless(l) {}
    double run(double x) {
        double o[4], s = 0; for (int i = 0; i < 4; i++) { o[i] = d[i].read() * (lossless ? 1.0 : gain_for((double)d[i].b.size())); s += o[i]; }
        double m[4] = {o[0] + o[1] + o[2] + o[3], o[0] - o[1] + o[2] - o[3], o[0] + o[1] - o[2] - o[3], o[0] - o[1] - o[2] + o[3]};
        for (int i = 0; i < 4; i++) d[i].write(x + 0.5 * m[i]);
        return 0.5 * s;
    }
    double energy() const { double e = 0; for (auto& x : d) for (double v : x.b) e += v * v; return e; }
};
struct Ring {                                              // two all-pass-and-delay sections in a loop, each feeding the other
    Allpass a1{907, 0.6}, a2{941, 0.6}; Delay d1{2903}, d2{3301}; double g1 = gain_for(907 + 2903), g2 = gain_for(941 + 3301);
    double run(double x) { double u = d1.read(), v = d2.read(); d1.write(a1.run(x + g2 * v)); d2.write(a2.run(x + g1 * u)); return 0.5 * (u + v); }
};
struct Diffused {                                          // follow-up: four all-pass sections in series before the matrix network
    Allpass a[4] = {Allpass(151, 0.75), Allpass(113, 0.75), Allpass(397, 0.625), Allpass(281, 0.625)}; Network n;
    double run(double x) { for (auto& s : a) x = s.run(x); return n.run(x); }
};
template <class R> std::vector<double> impulse(R& r, int n) { std::vector<double> h(n); for (int i = 0; i < n; i++) h[i] = r.run(i == 0 ? 1.0 : 0.0); return h; }
// Decay time from the backward-integrated energy, by a line through -5 and -35 dB.
static double decay_time(const std::vector<double>& h) {
    std::vector<double> e(h.size() + 1, 0.0); for (size_t i = h.size(); i-- > 0;) e[i] = e[i + 1] + h[i] * h[i];
    int a = -1, b = -1; for (size_t i = 0; i < h.size(); i++) { double l = 10 * std::log10(e[i] / e[0] + 1e-300); if (a < 0 && l <= -5) a = (int)i; if (b < 0 && l <= -35) b = (int)i; }
    return 2.0 * (b - a) / FS;
}
// Time at which the share of samples beyond one standard deviation, in 20 ms windows, first reaches 0.9 of a Gaussian's.
static double mixing_time_ms(const std::vector<double>& h) {
    const int W = 640;
    for (size_t s = 0; s + W <= h.size(); s += W / 4) {
        double q = 0; for (int i = 0; i < W; i++) q += h[s + i] * h[s + i]; double sd = std::sqrt(q / W); int c = 0;
        for (int i = 0; i < W; i++) if (std::fabs(h[s + i]) > sd) c++;
        if (sd > 0 && c / (double)W / 0.3173 >= 0.9) return 1000.0 * (s + W / 2) / FS;
    }
    return 1e9;                                            // never, in the 3 s examined
}
template <class R> double ns_per_sample(R& r) { auto t = std::chrono::steady_clock::now(); double s = 0; unsigned q = 1; for (int i = 0; i < 2000000; i++) { q = q * 1664525u + 1013904223u; s += r.run((q >> 8) * 1e-9); } volatile double keep = s; (void)keep; return std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t).count() / 2e6; }
int main() {
    const int N = 3 * 32000;
    Combs plain(false), schroeder(true); Network net; Ring ring;
    auto hp = impulse(plain, N), hs = impulse(schroeder, N), hn = impulse(net, N), hr = impulse(ring, N);
    emit("parallel_delays_decay_time_over_target", decay_time(hp) / T60);
    emit("parallel_delays_and_allpasses_decay_time_over_target", decay_time(hs) / T60);
    emit("matrix_network_decay_time_over_target", decay_time(hn) / T60);
    emit("allpass_ring_decay_time_over_target", decay_time(hr) / T60);
    emit("parallel_delays_mixing_time_ms", mixing_time_ms(hp));
    emit("parallel_delays_and_allpasses_mixing_time_ms", mixing_time_ms(hs));
    emit("matrix_network_mixing_time_ms", mixing_time_ms(hn));
    emit("allpass_ring_mixing_time_ms", mixing_time_ms(hr));
    emit("matrix_network_mixes_no_later_than_parallel_delays", mixing_time_ms(hn) <= mixing_time_ms(hp));
    Diffused dif; auto hd = impulse(dif, N);                                   // 942 more words of memory
    emit("diffused_matrix_network_decay_time_over_target", decay_time(hd) / T60);
    emit("diffused_matrix_network_mixing_time_ms", mixing_time_ms(hd));
    emit("diffused_mixing_time_over_plain_matrix_network", mixing_time_ms(hd) / mixing_time_ms(hn));
    Network loop(true); loop.run(1.0); double e0 = loop.energy(); for (int i = 0; i < 320000; i++) loop.run(0.0);
    emit("matrix_network_without_loss_energy_change_after_10_s", std::fabs(loop.energy() / e0 - 1));
    Combs t1(true); Network t2; Ring t3;
    emit("desktop_ns_per_sample_parallel_delays_and_allpasses", ns_per_sample(t1));
    emit("desktop_ns_per_sample_matrix_network", ns_per_sample(t2));
    emit("desktop_ns_per_sample_allpass_ring", ns_per_sample(t3));
}
