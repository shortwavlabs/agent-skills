Write `reverb.hpp`, a C++17 header with

```cpp
struct Reverb {
    void setDecay(float seconds);   // the time for the reverberation to fall by 60 dB
    float process(float x);         // one sample in, one sample out, at 32 kHz
};
```

a reverberator for a device with little memory. Everything the object owns, `sizeof(Reverb)` plus whatever it
allocates, is at most 49,024 bytes: 12,000 samples of 4 bytes, and 1,024 bytes for everything else. Input samples are
within -1 to 1.

It will be compiled and measured, and must meet all of this:

- For settings of 0.5, 1.5 and 4 seconds the measured decay time is within 10% of the setting. It is measured on
  the response to a single unit sample, from the energy that remains, between 5 and 35 dB down.
- At 1.5 seconds, the response from 200 to 700 ms sounds like noise and not like separate echoes. The measure: in
  windows of 20 ms, the share of samples beyond one standard deviation, divided by the 0.3173 of a Gaussian signal,
  averaged over those windows, is at least 0.75.
- With the decay at 4 seconds, 30 seconds after the input stops the output is below -120 dB relative to 1, or zero.
- For any setting from 0.1 to 10 seconds, full-scale noise gives a finite output.
- `process` allocates no memory, and the object uses no global or static storage.

Also write `answer.txt`: the structure you chose, how you set the decay, and what you gave up for the memory.
