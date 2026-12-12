// Scores a Flanger class. Prints name value pairs.
#include "flanger.hpp"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <new>
#include <vector>
static bool counting; static long allocs;
void* operator new(std::size_t n) { if (counting) allocs++; void* p = std::malloc(n); std::memset(p, 0x3f, n); return p; }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
using V = std::vector<float>;
static V noise(int n, unsigned s = 1) { V v(n); for (auto& x : v) { s = s * 1664525u + 1013904223u; x = (int)s / 2147483648.0f; } return v; }
static void set(Flanger& f, float r, float d, float b, float fb, float m) { f.setRate(r); f.setDepth(d); f.setBase(b); f.setFeedback(fb); f.setMix(m); }
static V run(Flanger& f, const V& x, int block) { V y(x.size()); for (std::size_t i = 0; i < x.size(); i += block) f.process(&x[i], &y[i], (int)std::min<std::size_t>(block, x.size() - i)); return y; }
static double most(double a, double b) { return a != a || b <= a ? a : b; }   // a NaN stays; std::max drops it
static double diff(const V& a, const V& b) { double m = 0; for (std::size_t i = 0; i < a.size(); i++) m = most(m, std::fabs((double)a[i] - b[i])); return m; }
int main() {
  double echo = 0, longest = 0, wrong = 0;
  for (double sr : {44100., 48000., 96000., 192000.}) {
    for (int d : {(int)(0.005 * sr), (int)(0.02 * sr)}) {
      auto f = std::make_unique<Flanger>(); f->prepare(sr); set(*f, 1, 0, (float)(1000. * d / sr), 0.5f, 0.8f); f->reset();
      V x(5 * d), want(5 * d); x[0] = want[0] = 1; for (int k = 1; k < 5; k++) want[k * d] = 0.8f * std::pow(0.5f, k - 1);
      double e = diff(run(*f, x, 64), want); (d > 0.01 * sr ? longest : echo) = most(d > 0.01 * sr ? longest : echo, e);
    }
  }
  std::printf("echo_error %g\nlongest_echo_error %g\n", echo, longest);
  const V x = noise(20000); double b = 0, r = 0, pr = 0, inst = 0, inplace = 0, before = 0, peak = 0;
  for (double sr : {44100., 96000.}) {
    auto mk = [&] { auto f = std::make_unique<Flanger>(); f->prepare(sr); set(*f, 0.7f, 3, 2, 0.7f, 0.7f); f->reset(); return f; };
    auto f = mk(); V y = run(*f, x, 64);
    for (int n : {1, 32, 257, 4096}) { auto g = mk(); b = most(b, diff(y, run(*g, x, n))); }
    f->reset(); r = most(r, diff(y, run(*f, x, 64)));
    { auto g = std::make_unique<Flanger>(); set(*g, 0.7f, 3, 2, 0.7f, 0.7f); g->prepare(sr); g->reset(); before = most(before, diff(y, run(*g, x, 64))); }
    { auto g = mk(); g->prepare(88200); g->prepare(sr); g->reset(); pr = most(pr, diff(y, run(*g, x, 64))); }
    { auto g = mk(), h = mk(); set(*h, 3, 1, 5, -0.9f, 1); V a = x, c = x; counting = true; for (int i = 0; i < 20000; i += 100) { g->process(&x[i], &a[i], 100); h->process(&x[i], &c[i], 100); } counting = false; inst = most(inst, diff(y, a)); }
    { auto g = mk(); V a = x; for (int i = 0; i < 20000; i += 100) g->process(&a[i], &a[i], 100); inplace = most(inplace, diff(y, a)); }
    for (float fb : {-0.95f, 0.95f}) for (float d : {0.f, 19.f}) { auto g = mk(); set(*g, 10, d, 1, fb, 1); for (float v : run(*g, x, 64)) peak = std::isfinite(v) ? std::max<double>(peak, std::fabs(v)) : INFINITY; }
    // against a double-precision reference with linear interpolation: the moving delay itself
    { std::vector<double> l(8192); int w = 0; V z(x.size()); for (std::size_t i = 0; i < x.size(); i++) { double d = 0.001 * sr * (2 + 3 * (1 + std::sin(2 * M_PI * 0.7 * i / sr)) / 2); int k = (int)d; double fr = d - k, o = (1 - fr) * l[(w - k + 8192) % 8192] + fr * l[(w - k - 1 + 8192) % 8192]; l[w] = x[i] + 0.7 * o; w = (w + 1) % 8192; z[i] = (float)(x[i] + 0.7 * o); } wrong = most(wrong, diff(y, z)); }
  }
  std::printf("block_dependence %g\nreset_error %g\nprepare_error %g\nset_before_prepare_error %g\ninstance_error %g\nin_place_error %g\nextremes_peak %g\nallocations %ld\nmoving_delay_error %g\n", b, r, pr, before, inst, inplace, peak, allocs, wrong);
}
