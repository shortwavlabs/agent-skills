// Heading: "RMS Compressor". Ratio 4 above a threshold of -20 dB.
#include "check.hpp"
#define class struct                                // to read and set the members the block keeps private
#include "snippet.inc"
#undef class
int main() {
    const double sr = 48000;
    Compressor c; c.init((float)sr, 10, 10, -200, 4);                     // threshold far below: read the detector
    for (int i = 0; i < 48000; i++) c.process((float)std::sin(2 * PI * 1000 * i / sr));
    double sum = 0; for (int i = 48000; i < 52800; i++) { c.process((float)std::sin(2 * PI * 1000 * i / sr)); sum += c.env; }
    emit("detector_reading_for_unit_sine", sum / 4800);                  // an RMS detector reads 0.7071
    Compressor s; s.init((float)sr, 1, 1, -20, 4); float out = 0;
    for (int i = 0; i < 48000; i++) out = s.process(1.0f);                // steady input 20 dB above threshold
    emit("static_curve_error_db", db(std::fabs(out)) - (-15.0));         // ratio 4: 20 dB over becomes 5 dB over
    Compressor t; t.init((float)sr, 1, 1, -20, 4);
    for (int i = 0; i < 48000; i++) out = t.process(2.0f);                // 26 dB above threshold
    emit("gain_sign_26_db_over", out > 0 ? 1 : -1);
}
