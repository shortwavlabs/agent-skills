// FM accumulates and PM does not; the phase stays in the table however long it runs.
#include "check.hpp"
#include "snippet.inc"
int main() {
    Oscillator o; o.freq = 1; o.phase = 0; for (int i = 0; i < 512; i++) o.wavetable[i] = i;
    double a = o.process(0, 0, 1), b = o.process(0, 100, 1), c = o.process(0, 0, 1);
    emit("pm_offset_in_table_steps", b - a - 1); emit("pm_does_not_accumulate", c - a - 2);
    double d = o.process(10, 0, 1), e = o.process(0, 0, 1);
    emit("fm_accumulates", e - c - 12 + (d - d));
    Oscillator p; p.freq = 400.25; p.phase = 0; for (int i = 0; i < 512; i++) p.wavetable[i] = i; bool ok = true;
    for (long i = 0; i < 20000000; i++) { double v = p.process(0, -3, 1); ok = ok && v >= 0 && v <= 511; }     // 8e9 table steps: past the range of an int
    emit("in_the_table_after_8e9_steps", ok); emit("phase_bounded", p.phase < 512.0 && p.phase >= 0);
}
