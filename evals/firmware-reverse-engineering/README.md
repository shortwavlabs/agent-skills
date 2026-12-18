# Vintage audio firmware research — candidate register

2026-12-18. **Planning and documentation only. No firmware acquired, opened, decoded or executed.** The preceding DSP research is complete: [its inventory and prior studies](../dsp/README.md) remain the source of the archive metadata. The proposed [firmware-analysis skill](../../skills/firmware-reverse-engineering/SKILL.md) is a separate domain skill; the existing DSP skill is unchanged.

## Source and selection

The [DBWBP index](https://dbwbp.com/index.php/9-misc/37-synth-eprom-dumps) was checked on 2026-12-18; it states its latest update was 2026-04-23 and acknowledges that listings and verification are incomplete. The previous inventory contains 1,238 archive entries (not 1,238 devices). Use [archive-inventory.csv](../dsp/archive-inventory.csv) for listed filenames and sizes; [devices.tsv](../dsp/devices.tsv) and [sources.tsv](../dsp/sources.tsv) record the earlier architecture evidence and its qualifications. This register selects device families, not every revision, and does not duplicate the archive or list direct binary download URLs.

**Rank is a research judgement, not a measured score.** P1 = documented architecture plus a plausible distinctive learning opportunity; P2 = useful hypothesis pending a memory-map or primary-source gate; P3 = defer as a binary study or use documentation only. All binary access is unapproved and source-specific rights remain unresolved. The following filenames are from the existing inventory. The author checked source snippets listed below, not entire manuals; retrieve and read the relevant sections before relying on them in a study. A manual or emulator describing a machine is not proof of what is inside an archive.

## P1 — first investigations

| ID | Device / exact example archive filename | Evidence and uncertainty | Question worth transferring to DSP | First gate |
|---|---|---|---|---|
| F01 | Alesis MIDIverb / MIDIFEX — `ALESIS_MIDIVERB1_04-07-1986.zip`, `Alesis MIDIFEX EPROM.zip` | Prior S2: discrete-logic sample processor with separate microprogram ROM, control MCU separate; which image contains which is unknown. Secondary source, medium confidence. | Microprogram scheduling, delay memory and add/halve arithmetic; how to estimate operations and demonstrate decay/density under a fixed instruction budget. Prior multiplierless study was original, not a device analysis. | Check board/ROM labels and S2 against service documents; establish actual program store before requesting any bytes. Synthetic micro-ISA first. |
| F02 | Eventide H3000 — `Eventide_H3000.zip`, `Eventide H3000SE 2.16 with SV.zip` | Manufacturer service manual [R1] names three TMS32010-family chips; archival image roles unknown. | Time-domain pitch-shift splice/window artifacts and latency; partition across fixed-point engines and frame scheduling. | Read service/manual and processor ISA documents; map which ROMs feed DSPs; identify public pitch-shift literature. |
| F03 | Lexicon PCM 70 — `Lexicon_PCM70_V2_0.zip`, `Lexicon_PCM70_V3.zip` | Service packet mirror [R2], section 4.3, describes dual Z80 control processors and writable DSP control store, dedicated arithmetic/delay memory. Archive contents unknown. | Program-store updates, delay-memory addressing and fixed-point headroom; compare original FDN/diffuser designs with an explicit step budget. | Read complete service packet and determine ROM role; determine whether the question exceeds prior reverb studies. |
| F04 | Access Virus B/C — `Access Virus B (am29f040b_4v9).zip`, `Access Virus C (am29f040b_5v5).zip` | Prior S3: DSP56311/56362 and a flash image containing host and DSP banks by driver author's reading; skeleton driver, medium confidence. NXP document [R3] establishes family arithmetic, not the actual image layout. | Harvard program/data spaces, parallel MAC/address generation, fixed-point filter and oscillator kernels; timing/precision trade-offs. | Validate original DSP56300 known-answer vectors; reconcile bank layout against documented device evidence. |
| F05 | Ensoniq VFX / ASR-10 — `Ensoniq_VFX_OS_ROM_v2.30.zip`, `Ensoniq ASR-10 (v1.5b) Firmware [verified checksums].zip` | Prior S4 names ES5510 effects processor; whether the OS carries its program is unknown. MAME lists an ES5510 decoder [R4], not qualified. | Host loading of programmable effects DSP, microinstruction scheduling, accumulation and delay-store semantics. | Read processor documentation and driver loading path; if program not available, use a public-source-only study. |

## P2 — high-value, documentation gate first

| ID | Device / exact example archive filename | Current evidence | Engineering hypothesis worth testing | Required next step |
|---|---|---|---|---|
| F06 | Ensoniq DP/2 and DP/4 — `Ensoniq DP2 EPROM Firmware (v1.00).zip`, `Ensoniq DP4 EPROM Firmware (v1.15).zip` | Filename only; do not transfer ES5510 architecture from other Ensoniq units by brand. | Parallel effects/routing, shared gain staging, modulation and feedback scheduling. | Identify board/chips and DSP load mechanism from service documentation. |
| F07 | Eventide H949 — `Eventide H949 Roms.zip` | Manufacturer retrospective [R5] describes glitch reduction and small pitch shifts; no ROM role established. | Compare independent pitch splicing and crossfade strategies; measure pitch error and splice energy. | Seek original manual/patents on the general method; the ROM may not hold the complete process. |
| F08 | Yamaha SPX90 — `Yamaha_SPX90_ROM_V1.1_XB410B0_IC151_TMM24256AP.zip` | Filename only; chip role unverified. | Gated/nonlinear reverb, modulation and short-window pitch effects under memory limits. | Identify DSP and whether program ROM is external; obtain service document, not inferred internals. |
| F09 | Lexicon PCM 80 — `Lexicon_PCM80_v1.00.zip`, `Lexicon_PCM80_v1.10.zip` | Manufacturer product documentation index [R6]; processor and EPROM role unestablished. | Modulated reverb, control-rate modulation and gain/decay coupling; compare independent networks. | Read service architecture; do not assume PCM 70 design applies. |
| F10 | Sony DPS-series — `sony_dps-v77.zip`, `sony_dps-d7.zip`, `sony_dps-v55.zip` | Prior S6 identifies control CPUs for D7/V55; their audio processors not identified. V77 filename only. | Multi-effect scheduling, diffusion, modulation, stereo effects; identify distinctions before choosing a single question. | Locate service documents and actual DSP program store. |
| F11 | Boss SE-70 — `Boss SE-70 v1.01 (27C4001).rar` | Prior S6 names control MCU and custom DSP in a comment; no DSP emulation or image mapping. | Control-rate updates versus audio processing; constrained guitar multi-effects. | Confirm custom DSP programmability and EPROM contents; likely documentation-only if code is internal. |
| F12 | Digitech Studio Quad — `digitech_studio_quad_v101.zip` | Filename only. | Multi-path effects allocation, processing order and worst-case cost. | Identify processor family and ROM role before proposing a study. |
| F13 | Korg A2 — `korg_a2.zip` | Filename only. | Multi-effect processing and modulation architectures; parameter smoothing. | Find service documentation and establish a unique transferable question. |
| F14 | E-mu SP-1200 — `E-mu SP1200 OS Firmware ROM.zip` | Filename only; no claim OS implements sample playback. | Sample-rate conversion, quantization, playback interpolation, bandwidth and anti-alias trade-offs. | Establish playback hardware and converters; use original samples and public specifications rather than factory ROM data. |
| F15 | Nord Modular — `NORD-MODULAR-RACK-VER-3.03.BIN.zip` | Filename only. | Graph scheduling, multirate signals and resource accounting, relevant to modular DSP hosts. | Determine whether listed firmware contains DSP execution or only host/control code; prefer published architecture. |

## P3 — negative controls and architecture-only research

| ID | Device / exact example archive filename | Why defer binary analysis | Useful alternate question |
|---|---|---|---|
| F16 | Roland DEP-5 — `Roland - DEP-5 - ROM -  V1.6.zip` | Prior S5 reports reverb microprogram inside a dedicated chip; listed EPROM inferred control-only. This is an excellent negative-control case for the intake decision. | What service documentation establishes about separation of audio/control functions; no ROM needed. |
| F17 | Yamaha DX7 — `DX7-V1-8.zip`, `yamaha_dx7_(original_maskrom).zip` | Yamaha's history [R7] confirms FM tone generation; secondary hardware documentation [R8] names envelope and operator VLSI chips. Listed ROM role not established. | Phase accumulation, envelope timing, fixed-point PM/FM and anti-aliasing through independent experiments, not a recreation. |
| F18 | E-mu SP-12 — `E-mu SP12 Factory Sound ROMs.zip`, `SP12_IC62_from_PAL12H6.zip` | Sample ROM and programmable logic labels, not established audio program; neither is needed for generalized research. | Documented timing and sample playback with self-authored synthetic stimuli. Do not acquire or reuse factory samples. |

## Sources examined for this ranking

- R1: [Eventide H3000 documentation](https://www.eventideaudio.com/rackmount/h3000/) and [manufacturer H3000 service manual](https://cdn.eventideaudio.com/uploads/2021/09/H3000-Service.pdf), technical modifications page 17, processor names. Primary-source excerpt checked, entire manual not read.
- R2: [Lexicon PCM 70 Service Packet mirror](https://medias.audiofanzine.com/files/lexicon-pcm-70-v1-service-manual-anglais-480953.pdf), section 4.3, p. 4-12. Manufacturer-authored primary document viewed through third-party mirror; verify revision and complete relevant sections.
- R3: [NXP DSP56362 documentation index](https://www.nxp.com/products/DSP56362) and [DSP56300 Family Manual](https://www.nxp.com/docs/en/reference-manual/DSP56300FM.pdf), core overview excerpt. Primary; obtain exact relevant revision for a study.
- R4: [MAME unidasm source](https://github.com/mamedev/mame/blob/master/src/tools/unidasm.cpp), ES5510 registration observed in indexed source. Secondary and unpinned in this lookup; pin and review exact revision before use.
- R5: [Eventide H949 retrospective](https://www.eventideaudio.com/plug-ins/h949-harmonizer/), features and history only. Manufacturer marketing, not a circuit/service manual.
- R6: [Lexicon PCM80 product documentation index](https://lexiconpro.com/en-US/products/pcm80), manufacturer documentation availability only.
- R7: [Yamaha FM history](https://usa.yamaha.com/musical-instruments/keyboards/explore/synth-50th/history/chapter002.html), manufacturer retrospective, not processor internals.
- R8: [DX7 hardware notes](https://github.com/google/music-synthesizer-for-android/blob/master/wiki/Dx7Hardware.wiki), secondary hardware notes; unpinned in this lookup, validate against primary documentation.
- S2–S6: prior pinned sources and confidence in [DSP source register](../dsp/sources.tsv) and [hardware rows](../dsp/devices.tsv); reused as prior evidence, not newly verified in full.

## Proposed execution order (no binary access approval)

1. **F00, original fixture:** qualify the method on a known-answer program (see [qualification plan](qualification.md)).
2. **F01, Alesis:** bounded toy microprogram; exercise word packing and arithmetic semantics. This should be the first proposal for a particular image only if documentation cannot answer a genuine remaining question.
3. **F02, H3000:** pitch shifting and multi-DSP scheduling, starting with the service and processor documents.
4. **F03, PCM 70:** microprogrammed delay architecture and resource trade-offs.
5. **F04, Virus:** general-purpose fixed-point DSP instruction/addressing semantics.
6. **F05, Ensoniq:** host-loaded program architecture as documented for the specific unit.

Start with documentation, never an entire archive. Request specific approval for each later binary candidate, including question, expected value, provenance/restrictions, tool choice and storage estimate. The preceding 250 MB outside Git / 2 MB repository / 25 MB per-download research limits were approved for the prior DSP study, not a new spending authority; propose reusing them only with owner agreement. Respect the existing storage guard. No new tools, paid service, device firmware distribution or DSP skill modifications are authorized by this register.

Report a compact case record per accepted or abandoned study. Transfer knowledge only through independent, reproducible public-source-based experiments and a separately reviewed DSP skill PR. This is not a list of products to recreate.
