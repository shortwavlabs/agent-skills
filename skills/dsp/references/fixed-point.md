# Fixed-Point Arithmetic

For code that runs without floating point, or that meets integers anyway: a converter, a 16-bit file, a codec, a
table. With a floating-point unit available, use `float` for the signal path and come here for the edges.

Every rule below was measured in experiments written for this skill ([what was measured, and how far it
goes](#how-far-these-go)). A complete worked example is [`../examples/dc_blocker_q15.hpp`](../examples/dc_blocker_q15.hpp).

## Contents

1. [Formats](#formats)
2. [Five rules](#five-rules)
3. [Helpers](#helpers)
4. [Choosing a word length](#choosing-a-word-length)
5. [Integer loops: tails, overflow and saturation](#integer-loops-tails-overflow-and-saturation)
6. [How to verify fixed-point code](#how-to-verify-fixed-point-code)
7. [How far these go](#how-far-these-go)

## Formats

"Q15" is a 16-bit signed integer read as a fraction: the integer divided by 32768, so -1 to just under 1. The product
of two Q15 values is Q30 in 32 bits; shifting right by 15 brings it back. Q31 in 32 bits, with a 64-bit product, is the
same one size up. The one product that does not fit is -1 times -1.

## Five rules

Each is a finding in the structure named under [How far these go](#how-far-these-go), stated as a default worth
testing in yours. None was shown to hold for every structure, word length or signal.

1. **Sum wide, saturate once.** A sum of products whose partial sums pass full scale but whose total fits comes out
   exact if the accumulator has spare bits above the product (guard bits), and also if it simply wraps around.
   Saturating every partial sum is the one choice that is wrong even when the answer fits: by 0.92 of full scale in
   the case measured. Saturate at the end, where the alternative is a wrapped output.
   *Wrapping means arithmetic in which wrapping is defined:* an unsigned integer, or a processor's accumulator. In
   C and C++ the overflow of a signed integer is undefined behaviour, and a compiler may assume it never happens.
   Use a wider type or unsigned arithmetic; do not rely on a signed value wrapping.
2. **A shift discards bits: keep them, or accept a dead band.** The smoother `y += (x - y) >> 8` in 16 bits stops 255
   steps short of its target when rising, and reaches it when falling. Rounding halves that; eight more bits of state
   leave 1 step. The same loss in a filter's feedback is a constant error at its output: the DC blocker example keeps
   the discarded fraction in its accumulator, and without it stops 381 steps from zero.
3. **Rounding or truncation: choose by whether silence must be silent.** Rounding to nearest is the more accurate
   quantizer, by 3.9 dB of error in the case measured, and in a recirculating structure it can leave a limit cycle:
   stored values that go on changing by one step for ever after the input stops. Truncating toward zero ended them
   in the two structures tried. Whether a given filter has limit cycles, and how large, depends on its structure.
4. **`>>` is not division.** An arithmetic right shift rounds toward minus infinity. In a feedback path that leaves
   a negative value that maps to itself: -1 with one halving, -5 with a gain made of two shifted terms. That is a DC
   offset, and one reason a tail never ends in integer code. Halve toward zero (`v / 2`) in feedback paths, or
   keep the fraction as in rule 2.
5. **Low cutoffs need more coefficient bits in direct form.** The quantity that places a low cutoff in a
   second-order direct form, `1 + a1 + a2`, shrinks with the square of the cutoff: two more bits for every halving.
   With 14 fraction bits a 1 kHz lowpass at 48 kHz was placed within 0.26% and a 20 Hz one could not be placed at
   all; 30 bits placed it within 0.004%. For low cutoffs use wider coefficients or a form whose coefficients are
   small differences by construction (a state-variable or a one-pole-based form).

## Helpers

```cpp
// #include <cstdint>
// The shifts below are of signed values that may be negative. C++20 defines that as an arithmetic shift; C++17
// leaves it to the compiler. This line refuses a compiler that does otherwise.
static_assert((-1 >> 1) == -1, "an arithmetic right shift is required");

inline int16_t saturate16(int64_t v) { return (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v); }

// Q15 times Q15, rounded to nearest. -1 times -1 saturates.
inline int16_t mulQ15(int16_t a, int16_t b) { return saturate16(((int32_t)a * b + 16384) >> 15); }

// A sum of Q15 products: every partial sum fits the 64-bit register; one saturation at the end (rule 1).
inline int16_t dotQ15(const int16_t* a, const int16_t* b, int n) {
    int64_t acc = 0;
    for (int i = 0; i < n; i++) acc += (int32_t)a[i] * b[i];
    return saturate16((acc + 16384) >> 15);
}

// Halving for a feedback path: toward zero, so that nothing is stuck (rule 4).
inline int32_t halveTowardZero(int32_t v) { return v / 2; }

// A one-pole smoother whose state keeps 16 bits below the output (rule 2): it ends within 1 step of its
// target from either side, for shift from 1 to 15.
struct SmootherQ15 {
    int32_t state = 0;      // the value times 65536
    int16_t process(int16_t target, int shift) {
        int64_t diff = (int64_t)target * 65536 - state;
        state += (int32_t)(diff >> shift);
        return (int16_t)(state >> 16);
    }
};
```

Right shifts of negative values here must be arithmetic shifts. C++20 defines them so; before it the result is
implementation-defined, and the `static_assert` checks it at compile time (GCC and clang, on x86-64 and arm64, pass).
Where a portable form is needed, `floor` division can be written without a shift: `(v - ((v % n + n) % n)) / n`.
Left shifts of negative values are avoided (multiply instead): they were undefined before C++20.

## Choosing a word length

| Question | How to answer it |
|---|---|
| How large can a node get? | For a linear filter, the largest output for a full-scale input is the sum of the magnitudes of the impulse response to that node. The DC blocker's is 2: one bit of headroom. Resonant filters need more; compute it, do not guess. |
| How many guard bits for a sum? | `ceil(log2(number of terms))` covers the worst case. Fewer if the coefficients are known: the sum of their magnitudes decides. |
| How many fraction bits of state? | Enough that the dead band of rule 2, one step divided by the coefficient, is below what matters at the output. |
| 16 or 32 bits of delay memory? | Memory against noise: each bit is 6 dB. In a recirculating structure the stored word is requantized at every pass, so the loop's gain multiplies the error. Measure the tail, not one pass. |
| Scale the input down, or saturate inside? | Scaling down costs signal-to-noise always; saturating costs distortion sometimes. Internal nodes of all-pass and resonant structures clip before the output does. |

## Integer loops: tails, overflow and saturation

Three findings about a loop that stores integers, each measured on one comb, `y = x + g · y[n − L]`, with 16-bit stored
values and halving toward zero (rule 4). They come from the firmware research in this repository
(`evals/firmware-reverse-engineering`, studies F00 and F01); the check of the block below reproduces every number on its own.

1. **The word length ends a tail; the gain decides when.** From an impulse of 8192, a gain of ½ gives fourteen echoes, 8192
   down to 1, then exactly zero. A gain of ¾, made of two halvings, gives twenty-eight. Both end one step from silence, and
   one step is −6.02 dB for every bit of the word: −90.3 dB for 16 bits, whatever the gain. The gain decides how many passes
   that takes: −60 dB falls between the ninth and tenth echo with ½ and near the 24th with ¾ (9.97 and 24.01 passes). A
   signal below 1000 steps has no −60 dB to reach: an impulse of 512 ends 54 dB down.
2. **Overflow is a limit cycle, not a clipping.** Driven by a constant 30000, the comb with ½ should settle at 60000. Where the
   accumulator wraps it settles into a cycle of 16310 and −27381 instead: a large oscillation from a small overdrive. When
   the drive stops it is exactly zero within 15 passes. Limited to 32767 before each store, it gives 32767.
3. **Limit after rounding, not before.** An accumulator limited to 1 − 2⁻¹⁵ and then stored rounded half up gives −32768:
   the limit leaves 32767.99998, which rounds up to 32768 and wraps. Rounded first, the same value gives 32767.

```cpp
// #include <cstdint>
// #include <algorithm>
// One comb on 16-bit words, y = x + 1/2 y[n-L], the state halved toward zero (rule 4). limit = false: a sum past
// full scale wraps, as an accumulator does. limit = true: it is held at +-(1 - 2^-15) before it is stored.
static_assert((int16_t)(uint16_t)40000 == -25536, "a 16-bit store wraps in two's complement");

inline int16_t combHalf(int32_t x, int32_t& state, bool limit) {
    int32_t y = x + state / 2;
    if (limit) y = std::max<int32_t>(-32767, std::min<int32_t>(32767, y));
    return state = (int16_t)(uint16_t)y;            // reduced as unsigned, so the wrap is defined
}

// The same comb with a gain of 3/4, made of two halvings: y = x + s/2 + (s/2)/2. Each halving truncates.
inline int16_t combThreeQuarters(int32_t x, int32_t& state) {
    int32_t h = state / 2;
    return state = (int16_t)(uint16_t)(x + h + h / 2);
}

// A 40-bit accumulator with 16 fraction bits, limited to +-(1 - 2^-15) and then stored rounded half up.
inline int16_t limitedThenRounded(int64_t a) {
    a = std::max<int64_t>(-(1LL << 31) + 1, std::min<int64_t>((1LL << 31) - 1, a));
    return (int16_t)(uint16_t)((a + (1 << 15)) >> 16);    // 1 - 2^-15 rounds up to 32768: -32768 in 16 bits
}

// Rounded first, then limited: nothing positive comes out negative.
inline int16_t roundedThenLimited(int64_t a) {
    int64_t r = (a + (1 << 15)) >> 16;                  // an arithmetic shift, as the Helpers require
    return (int16_t)std::max<int64_t>(-32768, std::min<int64_t>(32767, r));
}
```

## How to verify fixed-point code

- **Against the same algorithm in double precision**, with an error bound worked out in advance from where bits are
  discarded (the example's bound is 2 steps: one from the fraction, one from the output shift). A bound set by
  looking at the result is not a test.
- **A constant input of each sign**, long enough to settle: the output must end where the mathematics says, exactly.
  This is the test that finds rules 2 and 4.
- **Silence after signal**: stored values must stop changing (rule 3), or the limit cycle must be known and accepted.
- **The largest step the input can make**: nothing wraps.
- **Against a second implementation that also works in integers**, where every rounding step of both is written down:
  they must agree sample for sample. A model written from a description alone agreed with fourteen of fifteen small
  programmes; the fifteenth differed exactly where the description was silent about a control task.
- **Build with `-fsanitize=undefined`**: an overflow of a signed integer stops the run.
- **On the target**: a shift, a multiply and a saturation do not behave or cost the same on every processor. Nothing
  here was measured on one.

## How far these go

Rule 1: a sum of 64 products in 24-bit fractions. Rule 2: one 16-bit smoother with a shift of 8. Rule 3: one
recirculating all-pass section and one shifting loop, 16-bit stored values; other structures and word lengths were
not tried, and a limit cycle may behave differently there. Rule 4: a loop of 1000 samples with gains built from one
to four halvings. Rule 5: one second-order lowpass at two cutoffs; the scaling law is arithmetic and was not swept.
The experiments and their predictions are in this repository's `evals/dsp/case-studies.md`. Nothing here says how
any of it sounds, and none of it was run on embedded hardware.

Integer loops: one comb with a gain of ½ and one of ¾ made of two halvings, 16-bit stored values, halving toward zero,
driven by one impulse and by one constant; recovery from overflow was measured at that drive level only, and no
second-order section was driven into overflow. The limit before rounding: one accumulator width. The second
implementation: fifteen programmes of one synthetic processor, 6,896 samples. It shows that a complete description is
enough to reproduce a programme; it does not show that a description is complete.

Not covered: block floating point, noise shaping inside filters (error feedback beyond the example's), and cascade
ordering and scaling of higher-order filters. Saturation is covered only as the comb and the accumulator above show
it: a saturating multiply-accumulate instruction, saturation inside a filter's feedback, and the overflow oscillations
of second-order sections are not.
