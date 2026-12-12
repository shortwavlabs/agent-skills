// Stereo feedback delay. time: seconds, up to 1 s. feedback: below 1. mix: level of the echoes. cross: 0 keeps the
// channels apart, 1 is ping-pong. The "~" already delays by one sample, so the lines are one sample shorter: with
// @(d) in the loop the echoes would come every d + 1 samples.
import("stdfaust.lib");
time = hslider("time [unit:s]", 0.25, 0, 1, 0.0001);
feedback = hslider("feedback", 0.5, 0, 0.95, 0.01);
mix = hslider("mix", 0.5, 0, 1, 0.01);
cross = hslider("cross", 0, 0, 1, 0.01);

d = int(max(1, min(192000, time*ma.SR + 0.5)));
line = de.delay(192000, d - 1);
loop(wl, wr, l, r) = line(l + feedback*((1 - cross)*wl + cross*wr)), line(r + feedback*((1 - cross)*wr + cross*wl));
process(l, r) = (l, r : loop ~ (_, _)) : (mem, mem) : (*(mix) + l, *(mix) + r);
