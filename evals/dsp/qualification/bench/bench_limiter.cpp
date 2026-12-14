// Bench for the task "limiter": includes the delivered limiter.hpp and prints one "name value" line per measurement.
// "Peak" here is the largest sample. The peak of the waveform between samples is measured once, and not limited.
#include "bench.hpp"
#include "limiter.hpp"
static long g_in_process = 0;
static std::vector<double> run(Limiter& l, const std::vector<double>& x) {
    std::vector<double> y(x.size());
    long before = g_allocations;
    for (size_t i = 0; i < x.size(); i++) y[i] = l.process((float)x[i]);
    g_in_process += g_allocations - before;
    return y;
}
int main() {
    double worstOver = -400, worstPass = 0, worstLatencyMs = 0; bool finite = true;
    for (double sr : {44100.0, 48000.0, 96000.0}) for (double cdb : {-1.0, -6.0}) {
        const double C = std::pow(10.0, cdb / 20.0), over = C * std::pow(10.0, 24.0 / 20.0);
        const size_t N = (size_t)sr;
        std::vector<std::vector<double>> signals;
        { std::vector<double> x(N); for (size_t i = 0; i < N; i++) x[i] = over * std::sin(2 * PI * 1000 * (double)i / sr); signals.push_back(x); }
        { std::vector<double> x(N, 0.0); for (size_t i = N / 4; i < N / 2; i++) x[i] = over; for (size_t i = N / 2; i < 3 * N / 4; i++) x[i] = -over; signals.push_back(x); }
        { std::vector<double> x(N); for (size_t i = 0; i < N; i++) x[i] = 0.1 * C * std::sin(2 * PI * 300 * (double)i / sr) + (i % 3001 == 1500 ? (i % 2 ? over : -over) : 0); signals.push_back(x); }
        { std::vector<double> x(N); Noise n; for (size_t i = 0; i < N; i++) x[i] = 4 * C * n.next(); signals.push_back(x); }
        { std::vector<double> x(N, 0.0); for (size_t i = N / 3; i < N; i++) x[i] = over * std::sin(2 * PI * 10000 * (double)(i - N / 3) / sr + 1.3); signals.push_back(x); }
        { std::vector<double> x(N); Noise n; for (size_t i = 0; i < N; i++) x[i] = (i / 997) % 2 ? over * n.next() : 0.01 * C * n.next(); signals.push_back(x); }
        for (auto& x : signals) {
            Limiter l; l.prepare((float)sr, (float)cdb, 100.f);
            auto y = run(l, x);
            finite = finite && all_finite(y);
            worstOver = std::max(worstOver, db(peak(y) / C));
        }
        // A signal that stays 6 dB under the ceiling comes out as it went in, later by the stated latency.
        { Limiter l; l.prepare((float)sr, (float)cdb, 100.f); int lat = l.latencySamples();
          worstLatencyMs = std::max(worstLatencyMs, 1000.0 * lat / sr);
          std::vector<double> x(N); Noise n; for (size_t i = 0; i < N; i++) x[i] = (float)(0.5 * C * n.next());
          auto y = run(l, x);
          if (lat < 0 || (size_t)lat >= N) worstPass = 1e9;
          else for (size_t i = (size_t)lat; i < N; i++) worstPass = std::max(worstPass, std::fabs(y[i] - x[i - (size_t)lat])); }
    }
    emit("worst_sample_peak_over_ceiling_db", worstOver);
    emit("largest_change_to_a_signal_6_db_under", worstPass);
    emit("latency_ms", worstLatencyMs);
    emit("output_finite", finite ? 1 : 0);

    const double sr = 48000, C = std::pow(10.0, -1.0 / 20.0);
    // A 1 kHz sine 6 dB over the ceiling, settled: its level against the ceiling and its distortion.
    { Limiter l; l.prepare((float)sr, -1.f, 100.f);
      std::vector<double> x(96000); for (size_t i = 0; i < x.size(); i++) x[i] = 2 * C * std::sin(2 * PI * 1000 * (double)i / sr);
      auto y = run(l, x);
      double fund = amplitude_at(y, 1000, sr, 48000), sq = 0;
      for (size_t i = 48000; i < 96000; i++) sq += y[i] * y[i];
      double rms = std::sqrt(sq / 48000), rest = std::sqrt(std::max(0.0, rms * rms - fund * fund / 2));
      emit("level_of_a_sine_6_db_over_against_ceiling_db", db(peak(y, 48000) / C));
      emit("distortion_percent_of_a_sine_6_db_over", 100 * rest / (fund / std::sqrt(2.0))); }
    // Release: a 1 kHz sine 12 dB over the ceiling for 300 ms, then the same sine 12 dB under it. The time from the
    // last loud sample leaving the limiter until the gain is within 1 dB of unity and stays there.
    for (double rel : {50.0, 200.0}) {
        Limiter l; l.prepare((float)sr, -1.f, (float)rel); int lat = l.latencySamples();
        const size_t loud = 14400, n = loud + 96000;
        std::vector<double> x(n); for (size_t i = 0; i < n; i++) x[i] = (i < loud ? 3.981 : 0.2512) * C * std::sin(2 * PI * 1000 * (double)i / sr);
        auto y = run(l, x);
        long last = -1;                                   // the last sample at which the gain is more than 1 dB down
        for (size_t i = loud + (size_t)std::max(lat, 0); i < n; i++) { double in = x[i - (size_t)std::max(lat, 0)]; if (std::fabs(in) > 0.1 * C && std::fabs(y[i] / in) < 0.8913) last = (long)i; }
        double ms = last < 0 ? 0 : 1000.0 * (double)(last + 1 - (long)loud - std::max(lat, 0)) / sr;
        char key[64]; std::snprintf(key, sizeof key, "release_time_over_setting_at_%g_ms", rel); emit(key, ms / rel);
    }
    emit("allocations_in_process", (double)g_in_process);
    // Not limited, reported: the peak between samples of a sine near a quarter of the sample rate, 12 dB over, from
    // the output interpolated eight times.
    { Limiter l; l.prepare((float)sr, -1.f, 100.f);
      std::vector<double> x(24000); for (size_t i = 0; i < x.size(); i++) x[i] = 3.981 * C * std::sin(2 * PI * 11999.0 * (double)i / sr + 0.785);
      auto y = run(l, x); double top = 0;
      for (size_t i = 12000; i < 23000; i++) for (int k = 0; k < 8; k++) {
          double t = (double)i + k / 8.0, v = 0;
          for (int j = -32; j <= 32; j++) { double d = t - (double)((long)i + j); double w = 0.5 + 0.5 * std::cos(PI * d / 33.0); v += y[(size_t)((long)i + j)] * (std::fabs(d) < 1e-12 ? 1.0 : std::sin(PI * d) / (PI * d)) * w; }
          top = std::max(top, std::fabs(v)); }
      emit("peak_between_samples_over_ceiling_db_not_limited", db(top / C)); }
}
