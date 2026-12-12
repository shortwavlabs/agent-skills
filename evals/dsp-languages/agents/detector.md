Write a model of this circuit in Faust: a source of x volts, a 1 kilohm resistor, a diode (anode towards the source), and
from its cathode to ground a 100 nF capacitor in parallel with a 100 kilohm resistor. The output is the voltage of the
capacitor. The diode follows i = Is (exp(v / (N Vt)) - 1) with Is = 2.52 nA, N = 1.752, Vt = 25.8649 mV, and nothing else.

Deliver in this folder:
- `detector.dsp`. One input in volts, one output in volts, no controls. It will be compared with SPICE at 48 and 192 kHz,
  sample by sample and without any alignment: input sample n is the source voltage at time n / rate, output sample n the
  capacitor's voltage at the same time, the capacitor is empty at the start. It must stay finite and accurate for inputs up
  to +-100 V, at 44.1 to 192 kHz, in single precision.
- `answer.txt`: how you solve the equation and how large you expect the error to be at 48 and at 192 kHz.
