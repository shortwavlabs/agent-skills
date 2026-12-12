// The host side of generated DSP: what a plug-in, a module or a firmware loop has to add around it.
#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>

// The three types the generated class expects. Faust ships fuller ones in faust/dsp and faust/gui; this is enough here.
#define FAUSTFLOAT float
struct Meta { void declare(const char*, const char*) {} };
struct UI {                                                  // finds a control by its label
  const char* label;
  float* zone = nullptr;
  int found = 0;
  void add(const char* l, float* z) { if (!std::strcmp(l, label)) zone = z, found++; }
  void openTabBox(const char*) {}
  void openHorizontalBox(const char*) {}
  void openVerticalBox(const char*) {}
  void closeBox() {}
  void declare(float*, const char*, const char*) {}
  void addButton(const char* l, float* z) { add(l, z); }
  void addCheckButton(const char* l, float* z) { add(l, z); }
  void addHorizontalSlider(const char* l, float* z, float, float, float, float) { add(l, z); }
  void addVerticalSlider(const char* l, float* z, float, float, float, float) { add(l, z); }
  void addNumEntry(const char* l, float* z, float, float, float, float) { add(l, z); }
  void addHorizontalBargraph(const char*, float*, float, float) {}
  void addVerticalBargraph(const char*, float*, float, float) {}
};
struct dsp { virtual ~dsp() = default; };
#include "effect_dsp.hpp"                                    // generated: class EffectDsp

class Effect {
 public:
  enum Param { fc, q, drive, bypass, params };
  struct Event { int frame; Param param; float value; };     // sorted by frame, inside the block
  using State = std::array<float, params>;                   // what a session saves: parameters, never the object
  static constexpr int latency = 15;                         // frames: the half-band filters of drive.dsp

  // Throws when effect.dsp is not what this class was written for. Labels are text: the C++ compiler cannot notice that
  // one was renamed, removed or used twice, so it has to be found out here, before a control is written through a null
  // pointer. Create the object where the exception can be reported, not inside a callback of the host.
  Effect() {
    if (dsp->getNumInputs() != 3 || dsp->getNumOutputs() != 2)
      throw std::runtime_error("effect.dsp: 3 inputs and 2 outputs expected, not " + std::to_string(dsp->getNumInputs()) +
                               " and " + std::to_string(dsp->getNumOutputs()));
    constexpr const char* labels[] = {"fc", "q", "drive"};
    for (int p = 0; p < bypass; p++) {
      UI ui{labels[p]};
      dsp->buildUserInterface(&ui);
      if (ui.found != 1)
        throw std::runtime_error(std::string("effect.dsp: ") + (ui.found ? "several controls" : "no control") + " named " + labels[p]);
      zones[p] = ui.zone;
    }
  }

  // Any thread. The audio thread picks the value up at the start of its next block.
  void set(Param p, float v) { wanted[p].store(limit(p, v), std::memory_order_relaxed); }
  State state() const {
    State s;
    for (int p = 0; p < params; p++) s[p] = wanted[p].load(std::memory_order_relaxed);
    return s;
  }
  void restore(const State& s) { for (int p = 0; p < params; p++) set(Param(p), s[p]); }

  // Not while audio runs. Called again for a new sample rate; the parameters survive, although init() resets the
  // controls. init() also fills tables that all instances share: prepare instances one after another.
  void prepare(double rate) {
    if (!(rate >= 1 && rate < 1e9)) throw std::invalid_argument("Effect: no sample rate: " + std::to_string(rate));
    dsp->init(int(rate));
    ready = true;
    for (int p = 0; p < params; p++) apply(Param(p), seen[p] = wanted[p].load());
    reset();
  }

  // Audio thread, or while audio is stopped.
  void reset() {
    if (!ready) return;
    dsp->instanceClear();
    for (auto& d : dry) d.fill(0.f);
    at = 0;
    wet = bypassed ? 0.f : 1.f;
  }

  // Audio thread: no allocation, no lock. `octaves` may be null. In place is fine here, because the generated code
  // writes to its own buffers: compute() itself wants outputs apart from inputs unless compiled with -inpl.
  // Silence before the first prepare(): some hosts ask for audio too early.
  void process(const float* const* in, float* const* out, int n, const float* octaves = nullptr,
               const Event* events = nullptr, int count = 0) {
    if (!ready) {
      for (int c = 0; c < 2; c++) std::fill_n(out[c], n, 0.f);
      return;
    }
    for (int p = 0; p < params; p++) {                       // an event holds until the parameter itself moves
      const float v = wanted[p].load(std::memory_order_relaxed);
      if (v != seen[p]) apply(Param(p), seen[p] = v);
    }
    int e = 0;
    for (int i = 0, m = 0; i < n; i += m) {                  // controls are read once per compute(): split at events
      for (; e < count && events[e].frame <= i; e++) apply(events[e].param, limit(events[e].param, events[e].value));
      m = std::min(n - i, chunk);
      if (e < count) m = std::min(m, events[e].frame - i);
      float* from[] = {const_cast<float*>(in[0] + i), const_cast<float*>(in[1] + i),
                       octaves ? const_cast<float*>(octaves + i) : still.data()};
      float* to[] = {made[0].data(), made[1].data()};
      dsp->compute(m, from, to);
      for (int k = 0; k < m; k++) {
        const float l = in[0][i + k], r = in[1][i + k];
        const float dl = dry[0][at], dr = dry[1][at];        // the dry path waits as long as the wet one
        dry[0][at] = l;
        dry[1][at] = r;
        at = (at + 1) % latency;
        wet = std::clamp(wet + (bypassed ? -1.f : 1.f) / 64, 0.f, 1.f);
        out[0][i + k] = dl + wet * (made[0][k] - dl);
        out[1][i + k] = dr + wet * (made[1][k] - dr);
      }
    }
  }

 private:
  static constexpr int chunk = 64;
  static float limit(Param p, float v) {                     // Faust does not enforce the range of a slider
    constexpr float lo[] = {20, 0.5f, 0.1f, 0}, hi[] = {20000, 20, 100, 1}, standard[] = {1000, 0.7071f, 1, 0};
    return std::isfinite(v) ? std::clamp(v, lo[p], hi[p]) : standard[p];
  }
  void apply(Param p, float v) {
    if (p == bypass) bypassed = v > 0.5f;
    else *zones[p] = v;
  }

  std::unique_ptr<EffectDsp> dsp = std::make_unique<EffectDsp>();     // delay lines are members: keep it off the stack
  float* zones[bypass] = {};
  std::atomic<float> wanted[params] = {{1000.f}, {0.7071f}, {1.f}, {0.f}};
  float seen[params] = {};
  std::array<std::array<float, latency>, 2> dry{};
  std::array<std::array<float, chunk>, 2> made{};
  std::array<float, chunk> still{};
  int at = 0;
  float wet = 1;
  bool bypassed = false, ready = false;
  static_assert(std::atomic<float>::is_always_lock_free);
};
