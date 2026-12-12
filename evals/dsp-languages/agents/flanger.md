Write a flanger in the Vult language and make it usable from C++.

Deliver in this folder:
- `flanger.vult`, the algorithm. Mono. `y = x + mix * d`, where `d` is the output of a feedback delay line: the line's
  input is `x + feedback * d`. The delay is `base + depth * (1 + sin(2 pi rate t)) / 2` milliseconds. `base + depth` can be
  up to 20 ms at any sample rate from 44.1 to 192 kHz, and `base` is at least 1 ms. With `depth = 0` and a delay that is a
  whole number of samples, the echoes are exact copies at exactly that number of samples.
- the C++ that the Vult compiler generates from it, in `generated/`.
- `flanger.hpp`, which wraps the generated code as
  `class Flanger { public: void prepare(double sampleRate); void reset(); void setRate(float hz); void setDepth(float ms); void setBase(float ms); void setFeedback(float f); void setMix(float m); void process(const float* in, float* out, int n); };`
  Parameters may be set before or after `prepare` and survive a new `prepare`. They take effect at once, without smoothing. `process` takes blocks of any length,
  does not allocate, and may be given the same buffer for input and output. Feedback is within -0.95 to 0.95.
- `build.txt`: one line, the arguments a C++ compiler needs besides my own `main.cpp` (which includes "flanger.hpp"):
  include folders and source files, relative to this folder or absolute.

Several instances will run in the same program.
