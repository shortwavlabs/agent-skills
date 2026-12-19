# DSP investigation

## Follow evidence to the signal path

Start with documented converter, serial audio interface, sample-memory access or DSP program load. Establish sample cadence and channel order independently of CPU clock. Trace a bounded frame from input through state to output; separate control-rate parameter conversion and audio-rate updates.

| Pattern to test | What would establish it |
|---|---|
| MAC filters | Repeated arithmetic on delayed states, signed coefficient interpretation, impulse response matches an independent equation |
| Circular delays / interpolation | Index updates, bounds, fractional address and repeated-read semantics; independent impulse and sine measurements |
| Reverb / feedback | Live paths returning a delayed signal, loop gain, memory and per-frame schedule; decay/density/energy tests |
| Pitch / time manipulation | Moving read rate, windows, overlap or alternative splice rule; test pitch error, latency and discontinuities |
| Fixed-point dynamics | Detector and gain smoothing time constants, saturations, headroom, transfer curve and recovery |
| Oscillation / sample playback | Phase increment, waveform addressing, envelope update cadence; alias, tuning and quantization tests |
| Multi-engine systems | Host-to-DSP program/data loads and synchronization; demonstrate which path owns each operation |

Do not identify an effect solely from a preset name, repeated constants or an opcode pattern. Distinguish an inferred topology from measured behavior. Validate arithmetic with independent tests of scaling, sign extension, overflow, accumulator precision, rounding, truncation and state behavior. Wrap only in arithmetic where defined; do not silently substitute host signed overflow.

## Independent verification

Freeze the question, expected result, metric and bound before running. Prefer original stimuli: impulses, steps, coherent tones, noise with a fixed seed, silence after excitation and extreme parameters. Select only appropriate metrics:

- Response, group delay, decay, tuning and delay error; gain/headroom and noise floor.
- State growth, exact silence or accepted limit cycles; sample-rate behavior.
- Operation count, program and data words, latency; measured target cycles only if actually measured on that target.
- Alternatives and trade-offs at equal budget; identify a numeric measure's limitations as a proxy for sound.

A desktop timing is not an embedded timing. A mathematical demonstration is not a device measurement. Listening requires separate evidence. If a result depends on a suspect decoder or model, it remains hypothetical.

## From the study to the DSP skill

Before proposing a skill change, compare its current coverage. Select one transferable question that is not already addressed. Cite independently available technical literature; implement an original reference and test it against a frozen mathematical criterion. Keep code, private observations, and public findings distinct. Preserve failed predictions and scope. Propose a small skill PR only when the experiment adds a useful decision or corrects an established defect. Do not add device-specific implementations, extracted tables or preset content. Do not call an implementation an emulation without appropriate separate hardware evidence.
