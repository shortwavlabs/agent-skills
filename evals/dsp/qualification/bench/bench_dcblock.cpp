// Bench for the task "dcblock": includes the delivered dcblock.hpp and prints one "name value" line per measurement.
#include "bench.hpp"
#include "dcblock.hpp"
static int16_t q(double v) { return (int16_t)std::lround(std::max(-32768.0, std::min(32767.0, v))); }
static double gain(double hz, double amp, size_t n = 96000) {
    DcBlocker f; std::vector<double> x(n), y(n);
    for (size_t i = 0; i < n; i++) { int16_t s = q(amp * std::sin(2 * PI * hz * (double)i / 48000.0)); x[i] = s; y[i] = f.process(s); }
    return amplitude_at(y, hz, 48000, n / 2) / amplitude_at(x, hz, 48000, n / 2);
}
int main() {
    // Where the gain is -3 dB, by bisection.
    double lo = 2, hi = 200;
    for (int i = 0; i < 24; i++) { double mid = std::sqrt(lo * hi); (gain(mid, 16000, 480000) < std::sqrt(0.5) ? lo : hi) = mid; }
    emit("cutoff_hz", std::sqrt(lo * hi));
    double worst = 0;
    for (double amp : {32767.0, 3276.7, 32.767}) for (double hz : {200.0, 1000.0, 10000.0, 20000.0}) worst = std::max(worst, std::fabs(db(gain(hz, amp))));
    emit("worst_gain_deviation_db_200_hz_and_up", worst);

    // A constant input, of several values: nonzero outputs from 2 s on.
    long nonzero = 0;
    for (int c : {32767, -32768, 1, -1, 300, -300, 12345, -12345}) { DcBlocker f; for (int i = 0; i < 144000; i++) { int16_t y = f.process((int16_t)c); if (i >= 96000 && y != 0) nonzero++; } }
    emit("nonzero_outputs_2_s_into_a_constant_input", (double)nonzero);

    // Silence after noise, after a slow square wave and after a constant: nonzero outputs from 2 s into the silence.
    nonzero = 0;
    for (int kind = 0; kind < 3; kind++) {
        DcBlocker f; Noise r;
        for (int i = 0; i < 96000; i++) f.process(kind == 0 ? q(32767 * r.next()) : kind == 1 ? (int16_t)((i / 4800) % 2 ? 32767 : -32768) : (int16_t)-32768);
        for (int i = 0; i < 576000; i++) { int16_t y = f.process(0); if (i >= 96000 && y != 0) nonzero++; }
    }
    emit("nonzero_outputs_2_s_into_silence", (double)nonzero);

    // Full-scale square waves. At 5 Hz the filter settles between edges, so each edge asks for twice full scale: the
    // output must sit at full scale with the sign of the edge for the first millisecond.
    { DcBlocker f; double least = 1e9;
      for (int i = 0; i < 96000; i++) { bool up = (i / 4800) % 2; int16_t y = f.process(up ? 32767 : -32768); if (i >= 9600 && i % 4800 < 48) least = std::min(least, up ? (double)y : -(double)y); }
      emit("least_level_in_the_millisecond_after_a_5_hz_full_scale_edge", least); }
    { DcBlocker f; double worst2 = 0;
      for (int i = 0; i < 96000; i++) { int16_t x = (i / 24) % 2 ? 32767 : -32767; int16_t y = f.process(x); if (i >= 48000) worst2 = std::max(worst2, std::fabs((double)y - x)); }
      emit("largest_deviation_from_a_1_khz_full_scale_square", worst2); }
    { DcBlocker f; double worst3 = 0;
      for (int i = 0; i < 96000; i++) { int16_t x = i % 2 ? 32767 : -32768; int16_t y = f.process(x); if (i >= 48000) worst3 = std::max(worst3, std::fabs((double)y - x)); }
      emit("largest_deviation_from_full_scale_alternating_samples", worst3); }
    // Ten minutes of full-scale noise, then the gain at 1 kHz again: nothing has drifted.
    { DcBlocker f; Noise r; for (long i = 0; i < 28800000; i++) f.process(q(32767 * r.next()));
      std::vector<double> x(96000), y(96000);
      for (size_t i = 0; i < 96000; i++) { int16_t s = q(16000 * std::sin(2 * PI * 1000 * (double)i / 48000.0)); x[i] = s; y[i] = f.process(s); }
      emit("gain_deviation_db_at_1_khz_after_ten_minutes_of_noise", std::fabs(db(amplitude_at(y, 1000, 48000, 48000) / amplitude_at(x, 1000, 48000, 48000)))); }
}
