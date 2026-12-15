# Utilities

DSP utility functions and optimizations in C/C++. Covers fast math approximations, interpolation, clipping, denormal prevention, dithering, MIDI conversion, parameter mapping, benchmarking, and lock-free communication.

## Table of Contents

1. [Fast Math Approximations](#fast-math-approximations)
2. [Interpolation](#interpolation)
3. [Branchless Clipping](#branchless-clipping)
4. [Denormal Prevention](#denormal-prevention)
5. [Dithering and Noise Shaping](#dithering-and-noise-shaping)
6. [MIDI Note / Frequency Conversion](#midi-note--frequency-conversion)
7. [Exponential Parameter Mapping](#exponential-parameter-mapping)
8. [Fast Float Random Numbers](#fast-float-random-numbers)
9. [IEEE 754 Float Bit Manipulation](#ieee-754-float-bit-manipulation) (removed: what to use instead)
10. [Block/Loop Benchmarking](#blockloop-benchmarking)
11. [Lock-Free FIFO](#lock-free-fifo)

---

## Fast Math Approximations

### Fast exp2

The block this section used to carry (after the MusicDSP entry "Fast exp2 approximation") was described as 2^(x-1)
within 0.3%; it was within 6.7% of 2^x and nowhere near 2^(x-1), and was removed. `std::exp2` is exact; where it is too
slow, measure first, then use a table with interpolation and state the error you measured.

### Fast log2

IEEE 754 bit manipulation to extract the exponent, with the mantissa used as it stands for the fraction.

```cpp
// Largest error 0.086 (of a log2, so about 6% in the value): good for meters and curves, not for tuning.
// (#include <cstring>.) memcpy is how C++ reads the bits of a float: a cast of the pointer is undefined behaviour.
inline float fastLog2(float val) {
    uint32_t x;
    std::memcpy(&x, &val, sizeof x);
    const int log_2 = (int)((x >> 23) & 255) - 128;
    x &= ~(255u << 23);
    x += 127u << 23;
    std::memcpy(&val, &x, sizeof x);
    return (val + log_2);
}
```

### Fast exp() (Taylor / Horner)

```cpp
// 4th-order Taylor. The error is not symmetric: 0.37% at x = 1, 1.9% at x = -1.
inline float fastExp4(float x) {
    return (24.0f + x * (24.0f + x * (12.0f + x * (4.0f + x)))) * 0.041666666f;
}
// 6th-order for wider range:
inline float fastExp6(float x) {
    return (720 + x*(720 + x*(360 + x*(120 + x*(30 + x*(6 + x)))))) * 0.0013888888f;
}
```

### Fast atan

```cpp
inline float fastAtan(float x) {
    return x / (1.0f + 0.28f * x * x);
}
```

### Fast Power, Root and Square Root

Two blocks were removed here. "Fast power and root" (after the MusicDSP entry "Fast power and root estimates for
32bit floats") read a `float` through a `long*`: where `long` is 64 bits, which is every 64-bit Unix, it returned its
input unchanged and read out of bounds. "Fast square root" used x86 intrinsics without their header and the
bit-pattern inverse square root. On current processors `std::sqrt` is one instruction, and `1.0f / std::sqrt(x)`
is close to it; neither needs a trick.

---

## Interpolation

### Linear Interpolation

```cpp
inline float linearInterp(float y0, float y1, float frac) {
    return y0 + frac * (y1 - y0);
}
```

### Cubic Interpolation (4-point)

```cpp
inline float cubicInterp(float xm1, float x0, float x1, float x2, float frac) {
    float a = (3.0f * (x0 - x1) - xm1 + x2) / 2.0f;
    float b = 2.0f * x1 + xm1 - (5.0f * x0 + x2) / 2.0f;
    float c = (x1 - xm1) / 2.0f;
    return (((a * frac) + b) * frac + c) * frac + x0;
}
```

### Hermite Interpolation (Laurent de Soras)

Preferred for audio — best quality/performance ratio.

```cpp
inline float hermiteInterp(float frac, float xm1, float x0, float x1, float x2) {
    float c  = (x1 - xm1) * 0.5f;
    float v  = x0 - x1;
    float w  = c + v;
    float a  = w + v + (x2 - x0) * 0.5f;
    float bn = w + a;
    return ((((a * frac) - bn) * frac + c) * frac + x0);
}
```

### Spline Interpolation (4-point, 5th-degree)

Four points (two each side of the position), a fifth-degree polynomial in the fraction. The MusicDSP entry calls it
"5-point spline interpolation"; it takes four.

```cpp
inline float spline3Interp(float x, float L1, float L0, float H0, float H1) {
    return L0 + 0.5f * x * (H0 - L1 + x * (H0 + L0 * (-2.0f) + L1
         + x * ((H0 - L0) * 9.0f + (L1 - H1) * 3.0f
         + x * ((L0 - H0) * 15.0f + (H1 - L1) * 5.0f
         + x * ((H0 - L0) * 6.0f + (L1 - H1) * 2.0f)))));
}
```

---

## Branchless Clipping

Eliminates branch prediction penalties in hot loops. Side effect: eliminates denormals and quantizes to 23-bit mantissa precision.

### Clip to [-1, 1]

```cpp
inline float clip(float x, float lo, float hi) {
    float x1 = fabsf(x - lo);
    float x2 = fabsf(x - hi);
    x = x1 + (lo + hi);
    x -= x2;
    x *= 0.5f;
    return x;
}
// For [-1, 1]: clip(x, -1.0f, 1.0f)
```

### Fast Clamp

```cpp
inline float clampf(float x, float lo, float hi) {
    return fmaxf(lo, fminf(x, hi));
}
```

---

## Denormal Prevention

Denormal (subnormal) floating-point numbers near zero cause 10-100x CPU slowdown on x86. Prevent them in any feedback loop.

### Method 1: Tiny Offset

```cpp
static constexpr float kDenormal = 1e-24f;
// Add to state variables each sample:
state += kDenormal;
```

The offset is a constant, so anything downstream that removes DC (a highpass, a DC blocker) removes it too, and the
values after that stage can become subnormal again. Add it after such a stage, or use method 2.

### Method 2: Flush-to-Zero (CPU Mode)

Set once on the audio thread (the mode is per thread). `-ffast-math` does **not** do this reliably: with GCC on x86 it
links start-up code that sets the bits for the main thread only, and on AArch64 (measured on arm64 macOS) subnormal
values are still produced.

```cpp
#if defined(__SSE__) || defined(_M_X64) || defined(__x86_64__)
#include <xmmintrin.h>
inline void enableFlushToZero() { _mm_setcsr(_mm_getcsr() | 0x8040); }   // FTZ (bit 15) and DAZ (bit 6) of MXCSR
#elif defined(__aarch64__)
inline void enableFlushToZero() {
    uint64_t fpcr;
    __asm__ __volatile__("mrs %0, fpcr" : "=r"(fpcr));
    fpcr |= (1ull << 24);                                                // FZ
    __asm__ __volatile__("msr fpcr, %0" : : "r"(fpcr));
}
#else
inline void enableFlushToZero() {}   // unknown target: use method 1 or 3
#endif
```

### Method 3: Conditional Zeroing

```cpp
inline float flushDenormal(float x) {
    if (fabsf(x) < 1e-15f) return 0.0f;
    return x;
}
```

---

## Dithering and Noise Shaping

### Highpass Triangular-PDF Dither with 2nd-Order Noise Shaping

Lowers noise floor 11dB below 0.1 Fs.

```cpp
class TriangularDither {
    float s1 = 0, s2 = 0;
    float s = 0.5f;     // 0 for no noise shaping, 0.5 for 2nd-order
    float wi, o;
    int w;
    uint32_t state = 2463534242u;     // own generator: rand() may lock, and is shared with the rest of the program
    float uniform() {                 // 0..1, xorshift32
        state ^= state << 13; state ^= state >> 17; state ^= state << 5;
        return (float)(state >> 8) * (1.0f / 16777216.0f);
    }
public:
    void init(int bits) {
        w = 1 << (bits - 1);  // e.g., 32768 for 16-bit
        wi = 1.0f / w;
        o = wi * 0.5f;
    }
    int process(float input) {
        input += s * (s1 + s1 - s2);           // error feedback
        float tmp = input + o + wi * (uniform() - uniform());  // TPDF dither, 2 LSB peak to peak
        int out = (int)(w * tmp);
        if (tmp < 0.0f) out--;
        s2 = s1;
        s1 = input - wi * (float)out;          // quantization error
        return out;
    }
};
```

### Gaussian Dither (Central Limit Theorem)

```cpp
// `state`: the caller's generator state, any non-zero start. Returns a value within -0.5..0.5 whose standard
// deviation is 0.289 / sqrt(N).
float gaussianDither(uint32_t& state, int N = 4) {
    // Average N uniform randoms; N=4 or 5 is generally enough
    float sum = 0;
    for (int i = 0; i < N; i++) {
        state ^= state << 13; state ^= state >> 17; state ^= state << 5;
        sum += (float)(state >> 8) * (1.0f / 16777216.0f) - 0.5f;
    }
    return sum / N;
}
```

---

## MIDI Note / Frequency Conversion

```cpp
// MIDI note number to frequency (Hz)
// A4 = MIDI 69 = 440 Hz
double midiToFreq(int note) {
    return 440.0 * pow(2.0, (double)(note - 69) / 12.0);
}
// Frequency (Hz) to MIDI note number (the nearest)
int freqToMidi(double freq) {
    return (int)round(12.0 * log2(freq / 440.0)) + 69;
}
// Note name to MIDI (C4 = 60): "C4", "A#3", "Bb2", "C-1". Returns -1 for anything else.
int noteNameToMidi(const char* name) {
    static const int semitone[7] = {9, 11, 0, 2, 4, 5, 7};   // A B C D E F G
    char c = name[0] & ~0x20;                                // upper case
    if (c < 'A' || c > 'G') return -1;
    int n = semitone[c - 'A'], i = 1;
    if (name[i] == '#') { n++; i++; } else if (name[i] == 'b') { n--; i++; }
    int sign = 1;
    if (name[i] == '-') { sign = -1; i++; }
    if (name[i] < '0' || name[i] > '9' || name[i + 1] != 0) return -1;
    return n + 12 * (sign * (name[i] - '0') + 1);
}
```

---

## Exponential Parameter Mapping

Maps a linear parameter (0..1) to an exponential range. Essential for frequency knobs where linear scaling feels wrong.

```cpp
class ExponentialParameter {
    float minVal, maxVal;
    float logMin, logMax;
public:
    void init(float min, float max) {
        minVal = min;
        maxVal = max;
        logMin = logf(min);
        logMax = logf(max);
    }
    float map(float param) {  // param in [0..1]
        float logVal = param * (logMax - logMin) + logMin;
        float result = expf(logVal);
        return fmaxf(minVal, fminf(result, maxVal));
    }
};
// Optimization: use ln/exp instead of log10/pow(10,x)
// Further: ln(x) - ln(y) == ln(x/y) trades expensive ln for cheaper divide
```

---

## Fast Float Random Numbers

```cpp
// One per thread or per voice: a generator hidden in a static is shared by every caller, which is a data race.
struct FastRandom {
    uint32_t seed = 12345;
    uint32_t next() { return seed = seed * 1664525u + 1013904223u; }
    // The top 24 bits: the low bits of a generator of this kind repeat quickly.
    float bipolar()  { return (float)(next() >> 8) * (2.0f / 16777216.0f) - 1.0f; }   // [-1, 1)
    float unipolar() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }          // [0, 1)
};
```

---

## IEEE 754 Float Bit Manipulation

The block of bit tricks for absolute value, negation and sign that stood here (after the MusicDSP entry "Fast abs,
neg, sign for 32bit floats") read floats through `int` pointers and shifted negative values left, both undefined in
C++, and was removed. `std::fabs`, unary minus and `std::signbit` or `std::copysign` each compile to one or two
instructions without branches. Where the bits themselves are wanted, copy them out with `std::memcpy` (or
`std::bit_cast` in C++20), as `fastLog2` above does.

---

## Block/Loop Benchmarking

Time many blocks and keep the *smallest* time: the others include interruptions by the rest of the machine. Report
nanoseconds per sample; a cycle count needs the clock rate of the core that ran it, which moves. The block that stood
here read the x86 time-stamp counter in inline assembly and compiled for no other processor.

```cpp
// #include <chrono>
// `processBlock()` renders numSamples samples. Returns the best of `repeats` runs, in nanoseconds per sample.
template <class F>
double nanosecondsPerSample(F&& processBlock, int numSamples, int repeats = 200) {
    double best = 1e300;
    for (int r = 0; r < repeats; r++) {
        auto t0 = std::chrono::steady_clock::now();
        processBlock();
        auto t1 = std::chrono::steady_clock::now();
        best = std::min(best, std::chrono::duration<double, std::nano>(t1 - t0).count());
    }
    return best / numSamples;
}
// Make the work depend on something the compiler cannot see and use its result, or it is optimised away.
// A desktop figure says nothing about a microcontroller: see resource-budgets.md.
```

---

## Lock-Free FIFO

Single-reader/single-writer circular buffer for passing audio between threads (e.g., audio thread to UI).

```cpp
template<typename T, int SIZE>
class LockFreeFIFO {
    T buffer[SIZE];
    std::atomic<int> readPos{0};
    std::atomic<int> writePos{0};
public:
    bool push(const T& item) {
        int nextWrite = (writePos.load(std::memory_order_relaxed) + 1) % SIZE;
        if (nextWrite == readPos.load(std::memory_order_acquire))
            return false;  // full
        buffer[writePos.load(std::memory_order_relaxed)] = item;
        writePos.store(nextWrite, std::memory_order_release);
        return true;
    }
    bool pop(T& item) {
        if (readPos.load(std::memory_order_relaxed) == writePos.load(std::memory_order_acquire))
            return false;  // empty
        item = buffer[readPos.load(std::memory_order_relaxed)];
        readPos.store((readPos.load(std::memory_order_relaxed) + 1) % SIZE,
                      std::memory_order_release);
        return true;
    }
};
```

Warning: The original musicdsp.org lock-free FIFO was noted as flawed for multi-processor systems. Use `std::atomic` with proper memory ordering (as shown above) or established libraries like `moodycamel::ReaderWriterQueue` for production.
