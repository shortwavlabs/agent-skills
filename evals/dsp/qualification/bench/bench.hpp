// Shared by the benches: the measurement helpers of ../checks/check.hpp, and a count of what is allocated.
#pragma once
#include "check.hpp"
#include <new>
static std::atomic<long> g_allocations{0}, g_bytes{0};
static void* counted(std::size_t n) { g_allocations++; g_bytes += (long)n; void* p = std::malloc(n ? n : 1); if (!p) throw std::bad_alloc(); return p; }
void* operator new(std::size_t n) { return counted(n); }
void* operator new[](std::size_t n) { return counted(n); }
void* operator new(std::size_t n, const std::nothrow_t&) noexcept { g_allocations++; g_bytes += (long)n; return std::malloc(n ? n : 1); }
void* operator new[](std::size_t n, const std::nothrow_t&) noexcept { g_allocations++; g_bytes += (long)n; return std::malloc(n ? n : 1); }
void* operator new(std::size_t n, std::align_val_t a) { g_allocations++; g_bytes += (long)n; void* p = nullptr; if (posix_memalign(&p, (std::size_t)a < sizeof(void*) ? sizeof(void*) : (std::size_t)a, n ? n : 1)) throw std::bad_alloc(); return p; }
void* operator new[](std::size_t n, std::align_val_t a) { return operator new(n, a); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
void operator delete(void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete[](void* p, std::align_val_t) noexcept { std::free(p); }
void operator delete(void* p, std::size_t, std::align_val_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t, std::align_val_t) noexcept { std::free(p); }

struct Noise { unsigned s = 22222; double next() { s = s * 1664525u + 1013904223u; return (double)(s >> 8) / 8388608.0 - 1.0; } };

// Amplitude of the component at hz in y[a..b), under a Hann window.
inline double tone(const std::vector<double>& y, double hz, double sr, size_t a, size_t b) {
    double c = 0, s = 0, wsum = 0; size_t n = b - a;
    for (size_t i = 0; i < n; i++) {
        double w = 0.5 - 0.5 * std::cos(2 * PI * (double)i / (double)(n - 1)), ph = 2 * PI * hz * (double)(a + i) / sr;
        c += w * y[a + i] * std::cos(ph); s += w * y[a + i] * std::sin(ph); wsum += w;
    }
    return 2 * std::sqrt(c * c + s * s) / wsum;
}
