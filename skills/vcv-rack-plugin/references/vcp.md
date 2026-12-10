# vcp: optional Shortwav Labs scaffolding

`vcp` is a command-line helper used in Shortwav Labs projects. It is optional: every step has an SDK equivalent,
and this skill's build, test and install steps never depend on it. Use it only if it is already installed
(`command -v vcp`) and the project was created with it (look for `build.sh`, `clean.sh`, `install.sh` and
`dep/Rack-SDK`).

## What each flag runs

| Flag | What it does | SDK equivalent |
|---|---|---|
| `-p`, `--create-plugin` | Interactive: prompts for name (letters only), brand, author and email, then writes `plugin.json`, `src/plugin.hpp`, `src/plugin.cpp`, wrapper scripts, a test runner, a workflow and a `.gitignore` that ignores `/dep` | `$RACK_DIR/helper.py createplugin <slug>` (also interactive) |
| `-a`, `--add-module` | Interactive: generates a module source and inserts its `extern Model*` and `addModel` lines at placeholder comments in `src/plugin.hpp` and `src/plugin.cpp` | `$RACK_DIR/helper.py createmodule <slug> [panel] [source]`, then register by hand |
| `-b`, `--build` | Runs `build.sh`: `RACK_DIR=./dep/Rack-SDK make dist` | `make dist` |
| `-c`, `--clean` | `make clean` | `make clean` |
| `-i`, `--install` | Runs `clean.sh` **then** `install.sh` (`make install`): a full rebuild, installed into the default Rack user folder | `RACK_USER_DIR=... make install` |
| `-t`, `--tag` | Interactive patch, minor or major bump of `version` in `plugin.json`. It does **not** create a git tag | edit `plugin.json`; `git tag v<version>` separately |
| `-u`, `--update-sdk` | Removes `dep/Rack-SDK`, then downloads the latest SDK for a platform and CPU chosen from a list | download a pinned archive ([build-and-install.md](build-and-install.md)) |
| `-v`, `-h` | Version, help | |

## Using it safely

- Pass one action flag per invocation. Several flags in one call are not run as a sequence you can rely on.
- Check every result yourself instead of trusting the command's output or exit status. After `--build`, check
  that this build wrote the package `plugin.json` names: `make dist` deletes `dist/` only once compilation has
  succeeded, so after a failed build the previous package is still there and `dist/*.vcvplugin` proves nothing.

  ```bash
  marker=$(mktemp)
  vcp --build
  find dist -name "$(jq -r .slug plugin.json)-$(jq -r .version plugin.json)-*.vcvplugin" -newer "$marker"
  ```

  It must print exactly one package. After `--add-module`, check that
  `grep -n "model<Name>" src/plugin.hpp src/plugin.cpp` shows both lines and that `plugin.json` lists the module;
  after `--tag`, `jq -r .version plugin.json`.
- `--install` installs into the user's real Rack folder by default. For a smoke test set `RACK_USER_DIR` to a
  disposable folder and confirm the package landed in `$RACK_USER_DIR/plugins-<os>-<cpu>/`, or skip `vcp` and use
  `make install` as in [build-and-install.md](build-and-install.md).
- `--update-sdk` replaces the vendored SDK with whatever "latest" is that day and deletes the old one first. Prefer
  a pinned archive. Record the SDK in use with `grep -m1 -oE "[0-9]+\.[0-9]+\.[0-9]+" dep/Rack-SDK/CHANGELOG.html`,
  and only offer the platforms that have SDK archives (`lin-x64`, `win-x64`, `mac-x64`, `mac-arm64` at 2.6.6).
- Run the generated test runner once with a deliberately failing test and confirm it exits nonzero before relying
  on it in CI. If it does not, call the test executable directly, as [testing.md](testing.md) shows.
- Replace the generated workflow with the one in [ci-cd.md](ci-cd.md) rather than editing it in place.
