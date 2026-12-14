Write `dcblock.hpp`, a C++17 header with

```cpp
struct DcBlocker { int16_t process(int16_t x); };
```

a filter that removes DC from 16-bit audio at 48 kHz, for a processor without floating point. Integer arithmetic only:
no `float`, no `double`, no floating-point literal anywhere in the file. `int64_t` is available.

It will be compiled and measured, and must meet all of this:

- The gain is -3 dB at 20 Hz, within 10%.
- From 200 Hz up to 20 kHz the gain is within 0.1 dB of unity, for sines from full scale down to 60 dB below it.
- A constant input of any value gives an output of exactly 0 no later than 2 seconds on, and it stays 0.
- After any input, silence at the input gives an output of exactly 0 no later than 2 seconds on, and it stays 0.
- A full-scale square wave never wraps: where the ideal output would leave the 16-bit range, the output is at the end
  of the range with the right sign. A full-scale 1 kHz square wave and full-scale alternating samples pass with the
  shape they came in with.
- No undefined behavior for any input, and nothing drifts over ten minutes of full-scale noise.

Also write `answer.txt`: the word lengths you chose, how you round, and why.
