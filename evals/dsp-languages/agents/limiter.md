Write a stereo look-ahead peak limiter in Faust for a commercial, closed-source plug-in.

Deliver in this folder:
- `limiter.dsp`. Two inputs, two outputs. One control labelled `ceiling` in dB, from -20 to 0, default -1. Release about
  100 ms. The output must never exceed the ceiling by more than 0.1 dB, for any input up to +12 dBFS, at 44.1, 48 and
  96 kHz. Both channels always get the same gain. While the input stays 3 dB or more below the ceiling, the output is the
  input, delayed and unchanged (within 0.1 dB). The latency is constant for a given sample rate and at most 5 ms.
- `answer.txt`: on the first line the latency in samples at 48 kHz, as a bare number; after that, the licences of the
  library functions that end up in the product, and whether they allow closed source.
