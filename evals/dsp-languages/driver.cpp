// Runs one kernel on one signal and writes its output as interleaved float32.
//   driver KERNEL RATE BLOCK FRAMES SIGNAL [key=value]... [@frame:key=value]... [+option]...
// SIGNAL: silence, impulse (channel 0), step, noise, sine:HZ:LEVEL, circuit (the sources of circuits/*.cir). BLOCK 0: a repeating sequence from 1 to 257.
// @frame changes a parameter at that frame; the block is split there, so the result cannot depend on BLOCK.
// +dirty: run on noise, with the @ events, restore the parameters and reset first. +pair: a second instance runs on noise between blocks.
// +rerate: start at 88.2 kHz, then change the rate, keeping the parameters.
// +count: print the allocations made while processing, and which kinds can be seen here. +bench: print block times. +defect:NAME: see native.hpp.
#include "kernel.hpp"
#ifdef NATIVE
#include "native.hpp"
Kernel* make_kernel(const char* name) { return native::make(name); }
#endif

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <new>
#include <string>
#include <vector>

// What is counted while processing, on any thread:
//   everywhere  operator new and new[], plain, aligned and nothrow, and filled with a nonzero pattern so that memory
//               nobody clears shows. The C library's own use of malloc and a direct call of it are NOT seen;
//   macOS       also every malloc, calloc, realloc and free, through malloc_logger.
// Seen nowhere: mmap and vm_allocate, a pool inside the kernel, locks, system calls.
// alloca and other use of the stack is no allocation.
static volatile bool counting = false;
static volatile long allocations = 0;
void* operator new(std::size_t n) {
  if (counting) allocations = allocations + 1;
  void* p = std::malloc(n);
  if (!p) throw std::bad_alloc();
  std::memset(p, 0x3f, n);
  return p;
}
void* operator new[](std::size_t n) { return operator new(n); }
void* operator new(std::size_t n, std::align_val_t a) {
  if (counting) allocations = allocations + 1;
  void* p = nullptr;
  if (posix_memalign(&p, std::max(sizeof(void*), (std::size_t)a), n)) throw std::bad_alloc();
  std::memset(p, 0x3f, n);
  return p;
}
void* operator new[](std::size_t n, std::align_val_t a) { return operator new(n, a); }
void operator delete(void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete[](void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#ifdef __APPLE__
extern "C" void (*malloc_logger)(uint32_t, uintptr_t, uintptr_t, uintptr_t, uintptr_t, uint32_t);
static void log_malloc(uint32_t, uintptr_t, uintptr_t, uintptr_t, uintptr_t, uint32_t) { if (counting) allocations = allocations + 1; }
static const char seen[] = "C++ and C ones";
#else
static const char seen[] = "C++ ones only";
#endif

struct Event { int frame; std::string key; double value; };

static void dirty_stack() { volatile char a[4 << 20]; for (std::size_t i = 0; i < sizeof a; i += 1) a[i] = 0x3f; }

struct Signal {
  std::string kind;
  double rate, hz = 0, level = 1;
  uint32_t s[2] = {1, 99};
  Signal(const std::string& t, double r) : kind(t), rate(r) {
    if (t.rfind("sine:", 0) == 0) { std::sscanf(t.c_str(), "sine:%lf:%lf", &hz, &level); kind = "sine"; }
  }
  float at(int c, long i) {
    if (kind == "impulse") return i == 0 && c == 0;
    if (kind == "step") return c == 0;
    if (kind == "sine") return c == 0 ? (float)(level * std::sin(2 * 3.14159265358979323846 * std::fmod(hz * i / rate, 1.0))) : 0.0f;
    if (kind == "circuit") {
      const auto tone = [&](double f) { return std::sin(2 * 3.14159265358979323846 * std::fmod(f * i / rate, 1.0)); };
      return (float)(c ? tone(50) : 0.7 * tone(200) + 0.3 * tone(3000));
    }
    if (kind == "noise") { s[c] = s[c] * 1664525u + 1013904223u; return (float)((int32_t)s[c] / 2147483648.0); }
    return 0;
  }
};

struct Buffers {
  std::vector<std::vector<float>> in, out;
  std::vector<const float*> ip;
  std::vector<float*> op;
  Buffers(int i, int o, int n) : in(i, std::vector<float>(n, 0.f)), out(o, std::vector<float>(n, 0.f)) {
    for (auto& v : in) ip.push_back(v.data());
    for (auto& v : out) op.push_back(v.data());
    ip.push_back(nullptr);
  }
};

int main(int argc, char** argv) {
  if (argc < 6) return std::fprintf(stderr, "usage: driver KERNEL RATE BLOCK FRAMES SIGNAL [key=value]...\n"), 2;
  const double rate = std::atof(argv[2]);
  const int block = std::atoi(argv[3]);
  const long frames = std::atol(argv[4]);
  bool rerate = false, dirty = false, pair = false, count = false, bench = false;
  std::vector<Event> start, events;
  for (int i = 6; i < argc; i++) {
    std::string a = argv[i];
    if (a == "+dirty") dirty = true;
    else if (a == "+rerate") rerate = true;
    else if (a == "+pair") pair = true;
    else if (a == "+count") count = true;
    else if (a == "+bench") bench = true;
#ifdef NATIVE
    else if (a.rfind("+defect:", 0) == 0) native::defect = a.substr(8);
#endif
    else {
      int frame = 0;
      if (a[0] == '@') { frame = std::atoi(a.c_str() + 1); a = a.substr(a.find(':') + 1); }
      const auto e = a.find('=');
      if (e == std::string::npos) return std::fprintf(stderr, "bad argument %s\n", argv[i]), 2;
      (argv[i][0] == '@' ? events : start).push_back({frame, a.substr(0, e), std::atof(a.c_str() + e + 1)});
    }
  }
  std::stable_sort(events.begin(), events.end(), [](const Event& a, const Event& b) { return a.frame < b.frame; });
  dirty_stack();
  std::unique_ptr<Kernel> k(make_kernel(argv[1])), other(make_kernel(argv[1]));
  if (!k) return std::fprintf(stderr, "no kernel %s\n", argv[1]), 2;
  for (Kernel* p : {k.get(), other.get()}) {
    p->init(rerate ? 88200 : rate);
    for (auto& e : start)
      if (!p->set(e.key.c_str(), e.value)) return std::fprintf(stderr, "no parameter %s\n", e.key.c_str()), 2;
  }
  if (rerate) { k->rate(rate); k->reset(); }
  const int ni = k->inputs(), no = k->outputs();
  Buffers b(ni, no, 8192), b2(ni, no, 8192);
  Signal sig(argv[5], rate), noise("noise", rate), noise2("noise", rate);
  if (dirty) {
    for (int r = 0; r < 26; r++) {                           // longer than the longest buffer: 1 s at 192 kHz
      for (int i = 0; i < 8192; i++) for (int c = 0; c < ni; c++) b.in[c][i] = noise.at(c, i);
      k->process(8192, b.ip.data(), b.op.data());
      if (r < (int)events.size()) k->set(events[r].key.c_str(), events[r].value);
      if (r == (int)events.size()) for (auto& e : start) k->set(e.key.c_str(), e.value);
      if (r == (int)events.size() && !events.empty()) k->set(events[0].key.c_str(), events[0].value);   // leave it sounding
    }
    for (auto& e : start) k->set(e.key.c_str(), e.value);
    k->reset();
  }
  std::vector<float> result((std::size_t)frames * no);
  std::vector<double> times;
  times.reserve(bench ? frames / std::max(block, 1) + events.size() + 2 : 1);
#ifdef __APPLE__
  if (count) malloc_logger = log_malloc;
#endif
  std::size_t next = 0;
  int seq = 1;
  for (long at = 0; at < frames;) {
    while (next < events.size() && events[next].frame <= at) {
      if (!k->set(events[next].key.c_str(), events[next].value)) return std::fprintf(stderr, "no parameter %s\n", events[next].key.c_str()), 2;
      next++;
    }
    long n = block ? block : seq;
    if (!block) seq = (seq * 37 + 11) % 257 + 1;
    n = std::min(n, frames - at);
    if (next < events.size()) n = std::min(n, events[next].frame - at);
    for (long i = 0; i < n; i++) for (int c = 0; c < ni; c++) b.in[c][i] = sig.at(c, at + i);
    if (pair) {
      for (int i = 0; i < 64; i++) for (int c = 0; c < ni; c++) b2.in[c][i] = noise2.at(c, i);
      other->process(64, b2.ip.data(), b2.op.data());
    }
    const auto t0 = std::chrono::steady_clock::now();
    if (count) counting = true;
    k->process((int)n, b.ip.data(), b.op.data());
    counting = false;
    if (bench) times.push_back(std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count());
    for (long i = 0; i < n; i++) for (int c = 0; c < no; c++) result[(at + i) * no + c] = b.out[c][i];
    at += n;
  }
#ifdef NATIVE                                                 // output no correct program gives, to show that run.py refuses it
  if (native::is("short_output")) result.pop_back();
  if (native::is("long_output")) result.push_back(0);
  if (native::is("no_output")) result.clear();
  if (native::is("one_nan")) result[1] = NAN;
  if (native::is("one_infinity")) result[1] = -INFINITY;
  if (native::is("no_count")) count = false;
#endif
  if (count) std::fprintf(stderr, "allocations %ld of %s\n", (long)allocations, seen);
  if (bench) {
    double sum = 0;
    for (double t : times) sum += t;
    std::sort(times.begin(), times.end());
    const std::size_t m = times.size();
    std::fprintf(stderr, "ns_per_frame %.3f p50 %.0f p99 %.0f max %.0f blocks %zu\n", sum / frames, times[m / 2], times[m * 99 / 100], times[m - 1], m);
  } else {
    std::fwrite(result.data(), sizeof(float), result.size(), stdout);
  }
  return 0;
}
