// What the driver asks of a kernel, whatever language it was written in.
#pragma once

struct Kernel {
  virtual ~Kernel() = default;
  virtual int inputs() const = 0;
  virtual int outputs() const = 0;
  virtual void init(double rate) = 0;                        // sets the rate, default parameters, clears the state
  virtual void rate(double hz) = 0;                          // new sample rate, parameters kept; reset() follows
  virtual void reset() = 0;                                  // clears the state; keeps the rate and the parameters
  virtual bool set(const char* name, double value) = 0;      // false: no such parameter
  virtual void process(int frames, const float* const* in, float* const* out) = 0;  // in and out never alias
};

Kernel* make_kernel(const char* name);                       // nullptr: no such kernel
