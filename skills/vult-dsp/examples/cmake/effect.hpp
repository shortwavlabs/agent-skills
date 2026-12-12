// The host side of generated DSP: what a plug-in, a module or a firmware loop has to add around it.
#pragma once
#include "effect.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>

// A setter missing from effect.vult, or renamed there, is an error of the C++ compiler: the names meet in apply().
class Effect {
 public:
  enum Param { fc, q, drive, bypass, params };
  struct Event { int frame; Param param; float value; };     // sorted by frame, inside the block
  using State = std::array<float, params>;                   // what a session saves: parameters, never the context
  static constexpr int latency = 15;                         // frames: the half-band filters of drive.vult

  // Any thread. The audio thread picks the value up at the start of its next block.
  void set(Param p, float v) { wanted[p].store(limit(p, v), std::memory_order_relaxed); }
  State state() const {
    State s;
    for (int p = 0; p < params; p++) s[p] = wanted[p].load(std::memory_order_relaxed);
    return s;
  }
  void restore(const State& s) { for (int p = 0; p < params; p++) set(Param(p), s[p]); }

  // Not while audio runs: allocates. Called again for a new sample rate; the parameters survive.
  void prepare(double rate) {
    if (!(std::isfinite(rate) && rate > 0)) throw std::invalid_argument("Effect: no sample rate: " + std::to_string(rate));
    if (!dsp) dsp = std::make_unique<Effect_process_type>();
    Effect_process_init(*dsp);
    Effect_prepare(*dsp, float(rate));
    for (int p = 0; p < params; p++) apply(Param(p), seen[p] = wanted[p].load());
    reset();
  }

  // Audio thread, or while audio is stopped.
  void reset() {
    if (!dsp) return;
    Effect_clear(*dsp);
    for (auto& d : dry) d.fill(0.f);
    at = 0;
    wet = bypassed ? 0.f : 1.f;
  }

  // Audio thread: no allocation, no lock. `octaves` may be null. In place is fine: in[c] == out[c].
  // Silence before the first prepare(): some hosts ask for audio too early.
  void process(const float* const* in, float* const* out, int n, const float* octaves = nullptr,
               const Event* events = nullptr, int count = 0) {
    if (!dsp) {
      for (int c = 0; c < 2; c++) std::fill_n(out[c], n, 0.f);
      return;
    }
    for (int p = 0; p < params; p++) {                       // an event holds until the parameter itself moves
      const float v = wanted[p].load(std::memory_order_relaxed);
      if (v != seen[p]) apply(Param(p), seen[p] = v);
    }
    int e = 0;
    for (int i = 0; i < n; i++) {
      for (; e < count && events[e].frame <= i; e++) apply(events[e].param, limit(events[e].param, events[e].value));
      const float l = in[0][i], r = in[1][i];
      Effect_process(*dsp, l, r, octaves ? octaves[i] : 0.f);
      const float dl = dry[0][at], dr = dry[1][at];          // the dry path waits as long as the wet one
      dry[0][at] = l;
      dry[1][at] = r;
      at = (at + 1) % latency;
      wet = std::clamp(wet + (bypassed ? -1.f : 1.f) / 64, 0.f, 1.f);
      out[0][i] = dl + wet * (Effect_process_ret_0(*dsp) - dl);
      out[1][i] = dr + wet * (Effect_process_ret_1(*dsp) - dr);
    }
  }

 private:
  static float limit(Param p, float v) {                     // a host or an old session can send anything
    constexpr float lo[] = {20, 0.5f, 0.1f, 0}, hi[] = {20000, 20, 100, 1}, standard[] = {1000, 0.7071f, 1, 0};
    return std::isfinite(v) ? std::clamp(v, lo[p], hi[p]) : standard[p];
  }
  void apply(Param p, float v) {
    if (p == fc) Effect_set_fc(*dsp, v);
    if (p == q) Effect_set_q(*dsp, v);
    if (p == drive) Effect_set_drive(*dsp, v);
    if (p == bypass) bypassed = v > 0.5f;
  }

  std::unique_ptr<Effect_process_type> dsp;                  // one per instance, on the heap
  std::atomic<float> wanted[params] = {{1000.f}, {0.7071f}, {1.f}, {0.f}};
  float seen[params] = {};
  std::array<std::array<float, latency>, 2> dry{};
  int at = 0;
  float wet = 1;
  bool bypassed = false;
  static_assert(std::atomic<float>::is_always_lock_free);
};
