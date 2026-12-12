// Runs the effect the way a host would and checks what a host relies on. Exit status 0: every check passed.
#include "effect.hpp"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <stdexcept>
#include <thread>
#include <vector>

static std::atomic<long> allocations{0};
void* operator new(std::size_t n) {
  allocations++;
  if (void* p = std::malloc(n)) return p;
  throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

static int failures = 0;
static void check(bool ok, const char* what) {
  std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
  failures += !ok;
}

constexpr int frames = 4800;
struct Audio {
  std::vector<float> l = std::vector<float>(frames), r = l, m = l;
  bool operator==(const Audio& o) const { return l == o.l && r == o.r; }
};

static Audio input(double rate, double hz, float level) {
  Audio a;
  for (int i = 0; i < frames; i++) {
    a.l[i] = level * float(std::sin(2 * 3.141592653589793 * hz * i / rate));
    a.r[i] = -0.5f * a.l[i];
    a.m[i] = 0.5f * float(std::sin(0.001 * i));
  }
  return a;
}

// block 0: lengths from 1 to 300. The event belongs at frame 1000 whatever the blocks are.
static Audio run(Effect& e, const Audio& a, int block, bool modulate = false, bool event = false) {
  Audio o;
  int n = 0, next = 1;
  for (int i = 0; i < frames; i += n) {
    n = std::min(block ? block : next, frames - i);
    next = next * 31 % 300 + 1;
    const float* in[] = {&a.l[i], &a.r[i]};
    float* out[] = {&o.l[i], &o.r[i]};
    const Effect::Event ev{1000 - i, Effect::fc, 3000};
    e.process(in, out, n, modulate ? &a.m[i] : nullptr, &ev, event && i <= 1000 && 1000 < i + n);
  }
  return o;
}

static double gain(const Audio& out, const Audio& in) {
  double a = 0, b = 0;
  for (int i = frames / 2; i < frames; i++) {
    a += out.l[i] * out.l[i];
    b += in.l[i] * in.l[i];
  }
  return 10 * std::log10(a / b);
}

int main() try {
  const Audio loud = input(48000, 220, 0.8f);
  Effect a, b, c;
  for (Effect* e : {&a, &b, &c}) {
    e->set(Effect::drive, 4);
    e->prepare(48000);
  }

  const Audio whole = run(a, loud, frames, true, true);
  check(whole == run(b, loud, 0, true, true), "any block length gives the same samples, with modulation and an event");
  check(!(whole == run(c, loud, frames, true)), "the event is heard");
  a.prepare(48000);
  check(whole == run(a, loud, 64, true, true), "prepare starts again from silence and keeps the parameters");

  c.reset();
  Effect fresh;
  fresh.restore(c.state());
  fresh.prepare(48000);
  check(run(c, loud, 64) == run(fresh, loud, 64), "reset equals a new instance restored from the saved state");

  for (double rate : {44100.0, 96000.0}) {
    c.set(Effect::drive, 1);
    c.prepare(rate);
    const Audio t = input(rate, 1000, 1e-3f);
    check(std::fabs(gain(run(c, t, 64), t) + 3.01) < 0.1, "the cutoff stays at 1 kHz after a change of sample rate");
  }

  Audio pulse;
  pulse.l[0] = 1;
  a.set(Effect::bypass, 1);
  a.prepare(48000);
  const Audio dry = run(a, pulse, 64);
  check(dry.l[Effect::latency] == 1 && dry.l[0] == 0, "bypass is the input, delayed by the reported latency");

  Audio flat;
  std::fill(flat.l.begin(), flat.l.end(), 1.f);
  a.set(Effect::bypass, 0);
  a.prepare(48000);
  run(a, flat, 64);
  a.set(Effect::bypass, 1);
  const Audio fade = run(a, flat, 64);
  bool moves = false, smooth = true;                         // not std::max: it drops a NaN
  for (int i = 1; i < frames; i++) {
    const float step = std::fabs(fade.l[i] - fade.l[i - 1]);
    moves |= step > 0;
    smooth &= step < 0.005f;
  }
  check(moves && smooth, "bypass fades");

  b.set(Effect::fc, NAN);
  b.set(Effect::q, 1e9f);
  bool finite = true;
  std::atomic<bool> stop{false};
  std::thread ui([&] { for (int i = 0; !stop; i++) b.set(Effect::fc, float(20 + i % 20000)); });
  for (int k = 0; k < 20; k++)
    for (float v : run(b, loud, 64, true).l) finite &= std::isfinite(v);
  stop = true;
  ui.join();
  check(finite, "finite while another thread moves a parameter, and after bad values");

  Audio out;
  const float* in[] = {loud.l.data(), loud.r.data()};
  float* to[] = {out.l.data(), out.r.data()};
  const long before = allocations;
  b.process(in, to, frames, loud.m.data());
  check(allocations == before, "process calls no operator new (malloc is not watched here)");

  Effect early;
  early.reset();
  check(run(early, loud, 64) == Audio(), "silence, and no crash, before prepare");
  bool refused = false;
  try { early.prepare(0); } catch (const std::invalid_argument&) { refused = true; }
  check(refused, "prepare refuses a sample rate of 0");
  return failures ? EXIT_FAILURE : EXIT_SUCCESS;
} catch (const std::exception& e) {                          // the .dsp and the host class do not fit together
  std::printf("FAIL  %s\n", e.what());
  return EXIT_FAILURE;
}
