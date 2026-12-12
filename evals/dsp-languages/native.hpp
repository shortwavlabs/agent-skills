// Reference kernels: the definition of each algorithm, in double precision. Vult and Faust examples follow these
// equations. `defect` switches on one deliberate error, to show that the suite would notice it.
#pragma once
#include "kernel.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

namespace native {

inline std::string defect;
#ifdef TIMED                                                  // no string comparison inside the timed loops
constexpr bool is(const char*) { return false; }
#else
inline bool is(const char* name) { return defect == name; }
#endif
constexpr double pi = 3.14159265358979323846;
constexpr double max_rate = 192000.0;

struct Param {
  const char* name;
  double* value;
};

// One frame at a time; the block loop, the parameter table and the conversion to float live here.
template <int In, int Out>
struct Base : Kernel {
  double sr = 48000;
  std::vector<Param> params;
  int inputs() const override { return In; }
  int outputs() const override { return Out; }
  virtual void clear() = 0;
  virtual void update() {}                                   // coefficients from rate and parameters
  virtual void tick(const double* x, double* y) = 0;
  virtual void block_start() {}
  void init(double rate) override { sr = rate; update(); clear(); }
  void rate(double hz) override { sr = hz; update(); }
  void reset() override { clear(); }
  bool set(const char* name, double v) override {
    for (auto& p : params)
      if (!std::strcmp(p.name, name)) { *p.value = v; update(); return true; }
    return false;
  }
  void process(int n, const float* const* in, float* const* out) override {
    double x[In + 1] = {}, y[Out] = {};
    block_start();
    for (int i = 0; i < n; i++) {
      for (int c = 0; c < In; c++) x[c] = in[c][i];
      tick(x, y);
      for (int c = 0; c < Out; c++) out[c][i] = (float)y[c];
    }
  }
};

// y = g x, with g following `gain` through a 10 ms one-pole.
struct Gain : Base<1, 1> {
  double gain = 1, c = 0, g = 0;
  Gain() { params = {{"gain", &gain}}; }
  void update() override { c = 1 - std::exp(-1 / (0.01 * sr)); }
  void clear() override { g = 0; }
  void block_start() override { if (is("per_block")) g += 64 * c * (gain - g); }
  void tick(const double* x, double* y) override {
    if (!is("per_block")) g += c * (gain - g);
    y[0] = g * x[0];
  }
};

// Mid/side width: 0 is mono, 1 changes nothing.
struct Width : Base<2, 2> {
  double width = 1;
  struct alignas(64) Aligned { double v[8]; };
  std::vector<double> held;
  std::unique_ptr<Aligned> apart;
  void* raw = nullptr;
  ~Width() override { std::free(raw); }
  Width() { params = {{"width", &width}}; }
  void clear() override {}
  void block_start() override {
    if (is("allocation")) held = std::vector<double>(held.size() + 1);
    if (is("aligned_allocation")) apart.reset(new Aligned);
    if (is("c_allocation")) { std::free(raw); raw = std::malloc(64); }
  }
  void tick(const double* x, double* y) override {
    const double m = 0.5 * (x[0] + x[1]), s = 0.5 * (x[0] - x[1]) * width;
    y[0] = m + s;
    y[1] = m - s;
  }
};

// y += a (x - y), a = 1 - exp(-2 pi fc / sr).
struct OnePole : Base<1, 1> {
  double fc = 1000, a = 0, y1 = 0;
  static inline double shared = 0;
  OnePole() { params = {{"fc", &fc}}; }
  void update() override { a = 1 - std::exp(-2 * pi * fc / (is("wrong_rate") ? 44100.0 : sr)); }
  void clear() override { y1 = 0; shared = 0; }
  void tick(const double* x, double* y) override {
    double& s = is("shared_state") ? shared : y1;
    y[0] = s += a * (x[0] - s);
  }
};

// Second-order lowpass (bilinear transform of 1/(s^2 + s/q + 1), prewarped at fc), transposed direct form II.
struct Biquad : Base<1, 1> {
  double fc = 1000, q = 0.70710678118654752, b0 = 0, b1 = 0, a1 = 0, a2 = 0, s1 = 0, s2 = 0, seen = 1000;
  Biquad() { params = {{"fc", &fc}, {"q", &q}}; }
  void update() override {
    if (is("stale_coefficients") && fc == seen) return;      // the first value equals the remembered one
    seen = fc;
    const double w = 2 * pi * fc / sr, alpha = std::sin(w) / (2 * q), a0 = 1 + alpha;
    b1 = (1 - std::cos(w)) / a0;
    b0 = 0.5 * b1;
    a1 = -2 * std::cos(w) / a0;
    a2 = (1 - alpha) / a0;
  }
  void clear() override { s1 = s2 = 0; }
  void tick(const double* x, double* y) override {
    const double v = b0 * x[0] + s1;
    s1 = b1 * x[0] - a1 * v + s2;
    s2 = b0 * x[0] - a2 * v;
    y[0] = v;
  }
};

// Trapezoidal state-variable lowpass. The second input moves the cutoff in octaves, per sample.
struct Svf : Base<2, 1> {
  double fc = 1000, q = 0.70710678118654752, s1 = 0, s2 = 0;
  Svf() { params = {{"fc", &fc}, {"q", &q}}; }
  void clear() override { s1 = s2 = 0; }
  void tick(const double* x, double* y) override {
    const double f = std::min(std::max(fc * std::exp2(x[1]), 20.0), 0.45 * sr), k = 1 / q;
    if (is("unstable")) {                                    // explicit steps with the same coefficient
      const double w = 2 * pi * f / sr;
      s2 += w * s1;
      s1 += w * (x[0] - s2 - k * s1);
      y[0] = s2;
      return;
    }
    const double g = std::tan(pi * f / sr), a1 = 1 / (1 + g * (g + k));
    const double v1 = a1 * (s1 + g * (x[0] - s2)), v2 = s2 + g * v1;
    s1 = 2 * v1 - s1;
    s2 = 2 * v2 - s2;
    y[0] = v2;
  }
};

// Two-sample polyBLEP sawtooth, rising from -1 to 1. The phase starts at 0 and advances after each output.
struct Saw : Base<0, 1> {
  double freq = 440, p = 0;
  Saw() { params = {{"freq", &freq}}; }
  void clear() override { p = 0; }
  void tick(const double*, double* y) override {
    const double dt = freq / sr;
    double r = 0;
    if (p < dt) { const double t = p / dt; r = t + t - t * t - 1; }
    else if (p > 1 - dt) { const double t = (p - 1) / dt; r = t * t + t + t + 1; }
    y[0] = 2 * p - 1 - (is("naive_saw") ? 0 : r);
    p += dt;
    if (p >= 1) p -= 1;
  }
};

// Gated envelope. Attack: an exponential aimed at 1.2 that reaches 1 after `attack` seconds. Decay and release:
// exponentials that fall by 60 dB in `decay` and `release` seconds. The peak is tested at 0.9999: 1 is reached exactly
// on a sample when attack * rate is an integer, and rounding would then decide between that sample and the next.
struct Adsr : Base<0, 1> {
  double attack = 0.01, decay = 0.1, sustain = 0.5, release = 0.2, gate = 0, ka = 0, kd = 0, kr = 0, env = 0;
  bool peaked = false;
  Adsr() { params = {{"attack", &attack}, {"decay", &decay}, {"sustain", &sustain}, {"release", &release}, {"gate", &gate}}; }
  void update() override {
    const double u = is("milliseconds") ? 1000 : 1;
    ka = 1 - std::exp(-std::log(6.0) / std::max(attack * u * sr, 1.0));
    kd = 1 - std::exp(-std::log(1000.0) / std::max(decay * u * sr, 1.0));
    kr = 1 - std::exp(-std::log(1000.0) / std::max(release * u * sr, 1.0));
  }
  void clear() override { env = 0; peaked = false; }
  void tick(const double*, double* y) override {
    if (gate > 0.5) {
      if (peaked) env += kd * (sustain - env);
      else if ((env += ka * (1.2 - env)) >= 0.9999) { env = 1; peaked = true; }
    } else {
      peaked = false;
      env -= kr * env;
    }
    y[0] = env;
  }
};

// Triangle from -1 to 1. A rising edge of `sync` restarts the phase.
struct Lfo : Base<0, 1> {
  double rate = 1, sync = 0, p = 0;
  bool was = false;
  Lfo() { params = {{"rate", &rate}, {"sync", &sync}}; }
  void clear() override { p = 0; was = false; }
  void tick(const double*, double* y) override {
    const bool on = sync > 0.5;
    if (on && !was) p = 0;
    was = on;
    y[0] = 1 - 4 * std::fabs(p - 0.5);
    p += rate / sr;
    if (p >= 1) p -= 1;
  }
};

// Park-Miller generator by Schrage's method: no intermediate exceeds 31 bits, so no language wraps or overflows.
struct Noise : Base<0, 1> {
  double seed = 1;
  int32_t s = 1;
  Noise() { params = {{"seed", &seed}}; }
  static int32_t next(int32_t s) {
    const int32_t v = 16807 * (s % 127773) - 2836 * (s / 127773);
    return v > 0 ? v : v + 2147483647;
  }
  void clear() override { s = (int32_t)seed; }
  void update() override { s = (int32_t)seed; }
  void tick(const double*, double* y) override { s = next(s); y[0] = 2 * (s / 2147483647.0) - 1; }
};

// Stereo feedback delay. `cross` 0: two independent delays; 1: each channel feeds the other (ping-pong).
struct Echo : Base<2, 2> {
  double time = 0.25, feedback = 0.5, mix = 0.5, cross = 0;
  static constexpr int size = (int)max_rate + 1;
  std::vector<double> buf[2];
  int w = 0, d = 1;
  Echo() { params = {{"time", &time}, {"feedback", &feedback}, {"mix", &mix}, {"cross", &cross}}; }
  void update() override { d = (int)std::min(std::max(std::floor(time * sr + 0.5), 1.0), (double)size - 1); }
  void init(double rate) override {
    buf[0].resize(size); buf[1].resize(size);
    Base::init(rate);
    if (is("uninitialized")) for (auto& b : buf) std::fill(b.begin(), b.end(), 0.747);
  }
  void clear() override {
    w = 0;
    if (!is("no_reset")) for (auto& b : buf) std::fill(b.begin(), b.end(), 0.0);
  }
  void tick(const double* x, double* y) override {
    const double fb = feedback * (is("feedback_gain") ? 0.9 : 1);
    const int n = (w - d + size) % size, f = is("loop_length") ? (n - 1 + size) % size : n;
    const double l = buf[0][n], r = buf[1][n], fl = buf[0][f], fr = buf[1][f];
    buf[0][w] = x[0] + fb * ((1 - cross) * fl + cross * fr);
    buf[1][w] = x[1] + fb * ((1 - cross) * fr + cross * fl);
    w = (w + 1) % size;
    y[0] = x[0] + mix * l;
    y[1] = x[1] + mix * r;
  }
};

// Delay of 1 + base + depth (1 + sin) / 2, the last two in milliseconds, read with linear interpolation.
struct Vibrato : Base<1, 1> {
  double rate = 5, depth = 2, base = 0, p = 0;
  static constexpr int size = 8192;                          // 42 ms at 192 kHz
  std::vector<double> buf;
  int w = 0;
  Vibrato() { params = {{"rate", &rate}, {"depth", &depth}, {"base", &base}}; buf.resize(size); }
  void clear() override { std::fill(buf.begin(), buf.end(), 0.0); p = 0; w = 0; }
  void tick(const double* x, double* y) override {
    buf[w] = x[0];
    const double d = std::min(1 + 0.001 * sr * (base + depth * 0.5 * (1 + std::sin(2 * pi * p))), size - 2.0);
    const int i = (int)d;
    const double f = d - i;
    y[0] = (1 - f) * buf[(w - i + size) % size] + f * buf[(w - i - 1 + size) % size];
    w = (w + 1) % size;
    p += rate / sr;
    if (p >= 1) p -= 1;
  }
};

// tanh(drive x) at twice the rate, between two 31-tap half-band filters (Blackman window, centre tap 1/2).
// Latency: 15 frames.
struct Drive : Base<1, 1> {
  static constexpr int taps = 31;
  double drive = 4, h[taps], up[taps], down[taps];
  Drive() {
    params = {{"drive", &drive}};
    for (int n = 0; n < taps; n++) {
      const int k = n - taps / 2;
      const double s = k ? std::sin(pi * k / 2) / (pi * k) : 0.5;
      h[n] = s * (0.42 - 0.5 * std::cos(2 * pi * (n + 1) / (taps + 1)) + 0.08 * std::cos(4 * pi * (n + 1) / (taps + 1)));
    }
  }
  void clear() override { for (int n = 0; n < taps; n++) up[n] = down[n] = 0; }
  double fir(double* z, double x) {
    for (int n = taps - 1; n > 0; n--) z[n] = z[n - 1];
    z[0] = x;
    double a = 0;
    for (int n = 0; n < taps; n++) a += h[n] * z[n];
    return a;
  }
  void tick(const double* x, double* y) override {
    if (is("no_filters")) { y[0] = std::tanh(drive * x[0]); y[0] = std::tanh(drive * x[0]); return; }
    if (is("not_finite")) { y[0] = std::tanh(drive * x[0]) * (x[0] / x[0]); return; }
    y[0] = fir(down, std::tanh(drive * fir(up, 2 * x[0])));  // zero stuffing halves the level
    fir(down, std::tanh(drive * fir(up, 0)));
  }
};

// Plucked string: one period of noise into a loop of sr/freq samples with a two-point average. `t60`: decay of the
// fundamental in seconds. A rising edge of `pluck` starts the burst.
struct String : Base<0, 1> {
  double freq = 220, t60 = 2, pluck = 0, last = 0;
  static constexpr int size = 16384;                         // 12 Hz at 192 kHz
  std::vector<double> buf;
  int w = 0, left = 0;
  int32_t s = 1;
  bool was = false;
  String() { params = {{"freq", &freq}, {"t60", &t60}, {"pluck", &pluck}}; buf.resize(size); }
  void clear() override { std::fill(buf.begin(), buf.end(), 0.0); w = left = 0; s = 1; was = false; last = 0; }
  void tick(const double*, double* y) override {
    const bool on = pluck > 0.5;
    if (on && !was) left = (int)(sr / freq);
    was = on;
    s = Noise::next(s);
    const double burst = left > 0 ? 2 * (s / 2147483647.0) - 1 : 0;
    if (left > 0) left--;
    const double d = std::min(sr / freq - 0.5, size - 2.0);  // the average adds half a sample
    const int i = (int)d;
    const double f = d - i, g = std::pow(10.0, -3 / (freq * t60));
    const double v = (1 - f) * buf[(w - i + size) % size] + f * buf[(w - i - 1 + size) % size];
    y[0] = burst + g * 0.5 * (v + last);
    last = v;
    buf[w] = y[0];
    w = (w + 1) % size;
  }
};

// Four-line feedback delay network with a Hadamard matrix. Every loop loses 60 dB in `t60` seconds.
struct Reverb : Base<2, 2> {
  double t60 = 1.5, g[4] = {};
  static constexpr int size = 16384, base[4] = {1447, 1801, 2017, 2383};  // samples at 48 kHz
  std::vector<double> buf[4];
  int d[4] = {}, w = 0;
  Reverb() { params = {{"t60", &t60}}; for (auto& b : buf) b.resize(size); }
  void update() override {
    for (int i = 0; i < 4; i++) {
      d[i] = (int)(base[i] * sr / 48000 + 0.5);
      g[i] = std::pow(10.0, -3 * d[i] / (t60 * sr));
    }
  }
  void clear() override { for (auto& b : buf) std::fill(b.begin(), b.end(), 0.0); w = 0; }
  void tick(const double* x, double* y) override {
    double q[4];
    for (int i = 0; i < 4; i++) q[i] = g[i] * buf[i][(w - d[i] + size) % size];
    const double a = q[0] + q[1], b = q[0] - q[1], c = q[2] + q[3], e = q[2] - q[3];
    buf[0][w] = x[0] + 0.5 * (a + c);
    buf[1][w] = x[1] + 0.5 * (b + e);
    buf[2][w] = x[0] + 0.5 * (a - c);
    buf[3][w] = x[1] + 0.5 * (b - e);
    w = (w + 1) % size;
    y[0] = 0.5 * (q[0] + q[2]);
    y[1] = 0.5 * (q[1] + q[3]);
  }
};

// The circuits. Signals are volts. The trapezoidal rule turns a capacitor into a conductance 2 C sr in series with a
// voltage z, which is the state: z = v + i / (2 C sr) after each step, so the next one is 2 v - z.
struct Rc : Base<2, 1> {
  double r = 4700, z = 0;
  Rc() { params = {{"r", &r}}; }
  void clear() override { z = 0; }
  void tick(const double* x, double* y) override {
    const double g = std::exp2(x[1]) / r, gc = 2 * 10e-9 * sr, v = (g * x[0] + gc * z) / (g + gc);
    z = is("voltage_state") ? v : 2 * v - z;
    y[0] = v;
  }
};

struct SallenKey : Base<2, 1> {
  double r = 10000, z1 = 0, z2 = 0;
  SallenKey() { params = {{"r", &r}}; }
  void clear() override { z1 = z2 = 0; }
  void tick(const double* x, double* y) override {
    const double g = std::exp2(x[1]) / r, g1 = 2 * 100e-9 * sr, g2 = 2 * 10e-9 * sr;
    const double d = (g * (x[0] - z2) + g1 * z1) / (2 * g + g1 + g * g / g2), v = z2 + d * g / g2;
    z1 = 2 * d - z1;
    z2 = 2 * v - z2;
    y[0] = v;
  }
};

struct Clipper : Base<1, 1> {
  double gain = 1, z = 0;
  Clipper() { params = {{"gain", &gain}}; }
  void clear() override { z = 0; }
  void tick(const double* x, double* y) override {
    const double vd = (is("emission") ? 1 : 1.752) * 1.38064852e-23 * 300.15 / 1.6021766208e-19, g = 1 / 2200.0;
    const double gc = 2 * 10e-9 * sr, k = 2 * 2.52e-9 / (g + gc), p = (g * gain * x[0] + gc * z) / (g + gc), a = std::fabs(p);
    double v = std::min(a, vd * std::asinh(a / k));
    for (int i = 0; i < (is("one_step") ? 1 : 8); i++) v -= (v + k * std::sinh(v / vd) - a) / (1 + k / vd * std::cosh(v / vd));
    y[0] = std::copysign(v, p);
    z = 2 * y[0] - z;
  }
};

inline Kernel* make(const std::string& n) {
  if (n == "gain") return new Gain;
  if (n == "width") return new Width;
  if (n == "onepole") return new OnePole;
  if (n == "biquad") return new Biquad;
  if (n == "svf") return new Svf;
  if (n == "saw") return new Saw;
  if (n == "adsr") return new Adsr;
  if (n == "lfo") return new Lfo;
  if (n == "noise") return new Noise;
  if (n == "echo") return new Echo;
  if (n == "vibrato") return new Vibrato;
  if (n == "drive") return new Drive;
  if (n == "string") return new String;
  if (n == "reverb") return new Reverb;
  if (n == "rc") return new Rc;
  if (n == "sallenkey") return new SallenKey;
  if (n == "clipper") return new Clipper;
  return nullptr;
}

}  // namespace native
