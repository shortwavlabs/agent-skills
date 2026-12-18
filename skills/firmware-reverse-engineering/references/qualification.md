# Qualification

Qualify the tool and the method separately from a device hypothesis.

1. Create an original, small known-answer binary fixture, with source, build revision, documented encoding, expected region map, expected instruction effects, and test inputs. Keep its ground truth unavailable to the evaluated agent. Reproduce the fixture deterministically. No third-party firmware is needed.
2. Include negative cases: wrong endian/packing, truncated instruction, mixed control/data, unknown opcode and a binary that contains no audio program. Ask for a justified abstention when evidence is inadequate.
3. A tool must decode the known-answer vectors and reject malformed input. A claimed emulator must reproduce expected state, I/O and cycle effects within frozen bounds; a disassembler passing a decode test does not establish those properties.
4. For agent evaluation, freeze independent tasks, grader and criteria before sessions; record exact model, effort, visible skill revision, tools, isolation, and actual skill consultation. Use the owner's established agent environment. Keep solutions and transcripts private; do not ask for distinct sign-ins or add paid inference without authorization. Report chance, limitations, and ceiling effects rather than making a universal claim from a few tasks.
5. Run repository validation and security review of the exact revision; verify each script's self-test. A passing inspector self-test is only a file-metadata test, not evidence of real ISA or agent competence.
6. Repeat the relevant qualification after material changes; defer installation and merging to review.

A first synthetic study should exercise a harmless, original fixed-point filter or delay program. Establish an oracle from its original source and known inputs. Choose a real architecture only when the required toolchain already exists and can be justified; otherwise start with a deliberately synthetic instruction format and label it as such. Do not claim a synthetic ISA generalizes to an untested vintage DSP.
