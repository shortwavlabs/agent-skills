# Vult and Faust: audit, qualification and shared tests

Evidence behind the `vult-dsp` and `faust-dsp` skills: what their earlier text claimed, which upstream revisions were
read and run, and a suite that compiles the same small DSP kernels from native C++, Vult and Faust and measures them
against the same criteria. The skills do not need this folder; it needs them, because their `examples/` are its
fixtures.

| File | What it is |
|---|---|
| [baseline-ledger.tsv](baseline-ledger.tsv) | Every substantive claim of both skills at `0d7cc59`: class, severity, evidence, correction |
| [pins.toml](pins.toml) | Compilers and sources by commit, digest and licence |
| [report.md](report.md) | Gate by gate: what was done, run, found, and not evaluated |
| [criteria.toml](criteria.toml) | Tolerances, contracts and deliberate defects, frozen before the first run |
