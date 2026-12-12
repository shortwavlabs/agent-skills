// Stereo lowpass into a saturator, built from two other files. cutoff: an audio-rate input in octaves, third input.
// The two channels write the same controls, and Faust merges equal controls: one slider moves both.
channel = component("../svf.dsp") : component("../drive.dsp");
process(l, r, octaves) = channel(l, octaves), channel(r, octaves);
