# Digital audio architectures in the archive: preliminary survey

2026-12-14. This is the survey as far as the first checkpoint goes: what could be established from sources read
today, and what is only remembered. The two are kept apart, and only the first may be cited.

Classes are those of the repository's research-provenance rules: **documented** (a source says so), **measured**,
**inferred**, **hypothetical**. Every documented row here rests on a *secondary* source, the MAME emulator's driver
sources at one commit ([sources.tsv](sources.tsv), S2 to S6); no service manual or processor manual has been read yet.

## What the firmware in an archive entry is

The question that decides whether an entry can teach anything about signal processing. Four different answers were
found in the fourteen device rows, all documented (secondary):

| Relation | Device | What the source says | Consequence |
|---|---|---|---|
| The algorithm is a ROM of its own, read by hard-wired logic | Alesis MIDIverb, MIDIFEX (S2) | An 80C31 handles buttons, display and MIDI and selects a program. A processor built from discrete logic loops over 128 two-byte instructions per sample, each a 2-bit opcode and a 14-bit delay-memory offset. The MIDIFEX is the same hardware "with a different DSP ROM" | The whole signal path is a small table. The architecture is the lesson. In the emulation there is no multiplier: each value put on the bus is halved and added to a 16-bit accumulator, and the other operations are clearing it, negating, and reading or writing delay memory. A fixed step count; delay memory as the only state |
| One image holds control code and DSP code | Access Virus B, C (S3) | One flash chip, bank-switched into an 8051-family controller; some banks hold DSP56300-family code and data that the controller uploads at start | The DSP program is in the entry but in another instruction set than the surrounding code. The transferable knowledge is the processor family's arithmetic, which its manufacturer documented |
| The algorithm is inside the DSP chip | Roland DEP-5 (S5) | The MB87126 reverb processor runs 160 steps per 32 kHz frame from 35-bit words in its own mask ROM, which others recovered from the die. The EPROM is control firmware | Inferred: the entry does not contain the reverb. Worth studying as an architecture, from the emulator's description, not from the entry |
| Unknown | Sony DPS-D7 and DPS-V55, Boss SE-70 and SX-700, Alesis QS7 (S6); Ensoniq families (S4) | Skeleton drivers: the control processor is identified, the audio processor is a commented-out line or absent. For the Ensoniq machines a 68000 or 68340 sits beside ES5505/ES5510 or "ESP2" chips; where the effect programs live was not read | No conclusion until a service manual or a fuller source is read |

So an EPROM image is control firmware by default, and holds signal processing only where a source shows it. Of the
1,238 entries, 45 have a sourced hardware row so far ([devices.tsv](devices.tsv)); for the rest every hardware column of
the inventory says `unknown`.

## Processor families

| Family | Evidence in the archive | State |
|---|---|---|
| Discrete-logic sample processors with a microprogram | MIDIverb, MIDIFEX | Documented (secondary), S2 |
| Fixed-program reverb processors on one chip | Roland MB87126 | Documented (secondary), S5 |
| Motorola DSP56300 | Virus B (56311), Virus C (56362); the driver also includes 56303 and 56364 | Documented (secondary), S3 |
| Ensoniq ES5510 and its successor | VFX, SD-1, SQ, KS-32, EPS-16 Plus, TS, KT; MR and ASR-X | Documented (secondary), S4 |
| Other vendor-specific audio processors | Toshiba TC6088AF and TC170C140AF in two Boss units; an Alesis effects chip in the QS7 | Named in comments only, S6 |
| Control processors | 8051 family, MCS-96, H8/500, H8/300H, F2MC-16, 68000, 68340 | Documented (secondary), S2 to S6 |

### Remembered, not verified: do not cite

These come from the author's memory of the field. They were not checked against any source today, some may be
wrong, and each is **hypothetical** until a primary source is recorded for it. They are here only to say where to
look next.

- Eventide H3000: several first-generation TMS320 processors beside a 68000-family controller. H949: logic and
  memory, no general-purpose processor.
- Lexicon 224: a processor of discrete arithmetic logic under an 8080-family controller. PCM 70: a vendor-specific
  chip. PCM 80: a 68000-family controller with a vendor-specific chip and DSP56000-family parts.
- Yamaha SPX90 and REV series: vendor-specific signal-processing chips.
- Clavia Nord Lead and Nord Modular: DSP56000 and DSP56300 family. A skeleton MAME driver for the Nord Lead exists and
  was not read.
- Yamaha DX7 family, Casio CZ, Roland linear-arithmetic and sample-playback machines: vendor-specific tone generators;
  MAME drivers exist for several and were not read.
- E-mu and Linn drum machines and early samplers: companded 8-bit sample data played at variable rate. One entry's
  own name says its contents are "u-Law encoded recordings" and "not official".
- Arithmetic of the two documented general-purpose families: 24-bit fractional words with 56-bit accumulators,
  convergent rounding and modulo address arithmetic for the DSP56000; 16-bit words, a 32-bit accumulator and no
  modulo addressing for the first TMS320. To be confirmed from the manuals L8 and L9 before use.

## How the constraints shaped the engineering

Not yet answered. The per-family questions of the assignment (word length, accumulator precision, saturation,
rounding, addressing, delay-memory organization, throughput, latency, converters, scheduling) need the manuals and
service documents of the selected case studies; filling them in from memory would manufacture findings. Two
observations are already supported and will be developed:

- **A fixed number of steps per sample** (128 in one device, 160 in another) is a hard real-time budget stated in
  the hardware: an algorithm either fits or does not exist. That is the question an embedded target still asks.
- **Delay memory was the scarce resource and the main state** of the two reverberation machines read so far, which
  makes their designs relevant to memory placement on a small board.

## Limits

- MAME is an emulator written by third parties from schematics, photographs, die images and, in one case, video
  analyses. It is evidence about hardware, not a manufacturer's statement, and several of the drivers say what they
  did not verify.
- A code search of MAME that found nothing for a device is not evidence that no driver exists; three searches were
  cut short by a rate limit. The directory listing at the pinned commit was used instead for the manufacturers' own
  folders. Folders named after other things were only searched by keyword.
- No year of introduction was established except those MAME gives for Ensoniq machines.
