#pragma once
#include "generated/flanger.h"
#include <algorithm>
#include <memory>
class Flanger {
  std::unique_ptr<Flanger_process_type> c = std::make_unique<Flanger_process_type>();
  double rate = 48000; float v[5] = {0.5f, 2, 1, 0, 0.5f};
 public:
  Flanger() { reset(); }
  void prepare(double r) { rate = r; reset(); }
  void reset() { *c = {}; Flanger_process_init(*c); Flanger_prepare(*c, (float)rate); setRate(v[0]); setDepth(v[1]); setBase(v[2]); setFeedback(v[3]); setMix(v[4]); }
  void setRate(float x) { Flanger_set_rate(*c, v[0] = x); }
  void setDepth(float x) { Flanger_set_depth(*c, v[1] = x); }
  void setBase(float x) { Flanger_set_base(*c, v[2] = x); }
  void setFeedback(float x) { Flanger_set_feedback(*c, v[3] = std::clamp(x, -0.95f, 0.95f)); }
  void setMix(float x) { Flanger_set_mix(*c, v[4] = x); }
  void process(const float* in, float* out, int n) { for (int i = 0; i < n; i++) out[i] = Flanger_process(*c, in[i]); }
};
