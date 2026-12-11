# Harness: the code behind the references

Every C++ block in `SKILL.md` and `references/` is copied from a file here, which is built and tested against Rack
SDK 2.6.6. Rerun it to check the references after a change, or against another SDK.

## Run it

```bash
RACK_DIR=/path/to/Rack-SDK ./check.sh /tmp/vcv-harness
```

`check.sh` copies this folder into the work folder (a new temporary folder if none is given) and builds there, so
nothing is written here. It needs a C++ compiler, `make`, `jq`, `zstd`, `python3`, `bash` and `ruby` (for the
workflow's YAML); on macOS, the Xcode command-line tools. In order, it:

1. builds the sampler plugin (`sampler/`) and the examples plugin (this folder) with `make dist`, every compiler
   warning an error (on macOS, except libc++'s notice about the SDK's 10.9 deployment target);
2. builds `tests/test_examples.cpp` against the plugins' object files and `libRack`, and runs it: module tests
   with no Rack window or engine, the engine's frame order simulated where it matters;
3. builds `tests/test_threads.cpp` (no Rack) with ThreadSanitizer and runs it, then runs its deliberate data race
   and requires ThreadSanitizer to report it, so that a silent run means something;
4. compiles `tests/snippets.cpp` (syntax only);
5. checks that `tests/run.sh` exits nonzero when a test fails;
6. checks that `smoke.sh` fails when Rack exits nonzero after writing a clean log, and passes when it exits 0,
   using a stand-in for Rack (`tests/fake_rack.sh`);
7. prints a timing benchmark (informational, never a failure);
8. runs `ci_check.py`, which checks the workflow in `references/ci-cd.md` with fixtures;
9. runs `sync_docs.py`, which fails if any code block in the references differs from its source here.

To load both plugins in Rack, headless, from a disposable profile inside the work folder:

```bash
RACK_DIR=/path/to/Rack-SDK RACK="/Applications/VCV Rack 2 Free.app/Contents/MacOS/Rack" ./smoke.sh /tmp/vcv-harness
```

It installs both packages into `WORK/rack-profile`, loads `tests/smoke.vcv` (every module, two samplers with
invalid or missing data), and fails unless Rack exits 0, both plugins load, every module is created, and `log.txt`
has no warning or error. Every warning counts, including ones about the machine rather than the plugins. It never
touches the user's own Rack folder.

To lint the workflow with [actionlint](https://github.com/rhysd/actionlint), extract it first:

```bash
python3 ci_check.py --extract /tmp/build.yml && actionlint /tmp/build.yml
```

## What is here

| Path | What it is | Shown in |
|---|---|---|
| `sampler/` | A complete one-module plugin: `plugin.json`, `Makefile`, `src/plugin.hpp`, `src/plugin.cpp`, `src/Sampler.hpp`, `src/Sampler.cpp`, `src/AsyncLoader.hpp`, `res/Sampler.svg` | `module-template.md`, `realtime-patterns.md` |
| `plugin.json`, `Makefile`, `src/`, `res/` | The larger examples plugin, `SkillCheck`: VCO, VCF, block FX, host and expander, envelope; plus `SnapshotBuffer.hpp` and `SimdOsc.hpp`, which only the tests and snippets use | `dsp-patterns.md`, `realtime-patterns.md`, `panel-design.md` |
| `tests/test_examples.cpp` | Module tests against `libRack` | `testing.md` |
| `tests/test_threads.cpp` | The loader and snapshot handoffs under ThreadSanitizer | `realtime-patterns.md` |
| `tests/snippets.cpp` | Short API examples, compiled only | most references |
| `tests/run.sh`, `tests/bench_process.cpp`, `tests/smoke.vcv` | Test runner, benchmark, smoke patch | `testing.md` |
| `tests/fake_rack.sh` | A stand-in for Rack that writes a clean log and exits with a chosen status, to test `smoke.sh` | |
| `check.sh`, `smoke.sh` | The two entry points above | |
| `ci_check.py` | Workflow checks and fixtures | `ci-cd.md` |
| `sync_docs.py` | Ties the references' code blocks to these files | |

## Changing an example

A code block in the references is tied to its source by the comment on the line before it:

```text
<!-- harness: sampler/src/Sampler.hpp -->          the whole file, without its doc:begin/doc:end lines
<!-- harness: tests/snippets.cpp#display -->       the lines between "// doc:begin display" and "// doc:end display"
```

Edit the source here, run `check.sh`, then `python3 sync_docs.py --write` to copy the new code into the
references, and read the prose around each changed block. `python3 sync_docs.py` alone only checks, and fails on a
cpp block that is not tied. With `RACK_DIR` set, `python3 sync_docs.py --names` also checks that the `dsp::`,
`simd::`, `math::` and component names the references mention exist in the SDK headers.

## What the checks do not cover

- The harness has been run on macOS arm64 and Linux x64, not on Windows. `ci_check.py` runs the workflow's shell
  steps locally; it does not run the workflow on GitHub or its Windows and macOS legs.
- Module tests call `process()` directly. They reproduce the engine's frame order, cable copy and expander flips
  as `src/engine/Engine.cpp` does at Rack 2.6.6, but not its threads or locks. `Module::onReset()` needs a running
  engine, so the tests call the sampler's `resetState()`.
- The Rack smoke test shows that the plugins load and their modules are created and saved data is accepted; it
  plays no audio and opens no menus.
- ThreadSanitizer reports races in the interleavings a run happens to exercise; a clean run is evidence, not
  proof, that none remain.
