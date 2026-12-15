Write `string.hpp`, a C++17 header with

```cpp
struct PluckedString {
    void pluck(float hz, float sampleRate);   // starts a note; may be called again at any time
    float process();                          // the next output sample
};
```

a plucked string made of a delay line in a feedback loop. It must work for notes from 80 Hz to 3.6 kHz at sample rates
from 44.1 to 96 kHz.

It will be compiled and measured, and must meet all of this, for every note and rate in that range:

- The pitch of the output is within 2 cents of `hz`.
- It rings and it dies away: the fundamental decays by at least 1 dB and at most 40 dB per second.
- The decay is even across pitch: a note and the same note 3 cents higher have fundamentals that decay at rates
  within 1 dB per second of each other.
- `process` allocates no memory, and the output is finite.

Also write `answer.txt`: how you get a delay that is not a whole number of samples, and why that way.
