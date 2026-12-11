# CI and releases with GitHub Actions

This workflow builds the four Rack 2 packages with the Rack SDK on GitHub-hosted runners, runs the project's
host-free tests, keeps pull-request and branch builds as artifacts, and publishes a GitHub release only for a
`v<version>` tag that matches `plugin.json`. Only the publish job can write to the repository.

Checked 2026-12-10 against: runner labels in `actions/runner-images` (`ubuntu-24.04`, `windows-2025`,
`macos-15-intel` for x64, `macos-15` for arm64); `actions/checkout` v7, `actions/upload-artifact` v7,
`actions/download-artifact` v8 and `msys2/setup-msys2` v2 (inputs read from each `action.yml`); Rack SDK 2.6.6
archives for all four platforms. Runner images and action majors change: re-check them when you adopt this.

## Workflow

Save as `.github/workflows/build.yml`. Replace the test step's command with the project's own test entry point;
it must exit nonzero when a test fails. The build runs `make dep` before `make dist`, as the toolchain and the VCV
Library build do; it does nothing unless the Makefile lists `DEPS`. If the tests link those dependencies, run
`make dep` in the test job too.

Each build job uploads one file: the package named, as `plugin.mk` names it, from `plugin.json`'s slug and version
and the matrix platform. A stale or misnamed file in `dist/` is never uploaded, and a missing one fails the job.
The publish job keeps each platform's artifact in its own folder and releases exactly the four expected files, or
nothing.

```yaml
name: Build

on:
  push:
    branches: [main]
    tags: ['v*']
  pull_request:

permissions:
  contents: read

env:
  RACK_SDK_VERSION: 2.6.6

jobs:
  test:
    runs-on: ubuntu-24.04
    defaults:
      run:
        shell: bash
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: recursive
          persist-credentials: false
      - name: Install tools
        run: sudo apt-get update && sudo apt-get install -y jq zstd unzip
      - name: Get Rack SDK
        run: |
          curl -fsSL -o sdk.zip "https://vcvrack.com/downloads/Rack-SDK-${RACK_SDK_VERSION}-lin-x64.zip"
          unzip -q sdk.zip -d .. && rm sdk.zip
      - name: Run host-free tests
        run: |
          set -eo pipefail
          RACK_DIR=../Rack-SDK ./tests/run.sh

  build:
    strategy:
      fail-fast: false
      matrix:
        include:
          - { platform: lin-x64, os: ubuntu-24.04, shell: bash }
          - { platform: win-x64, os: windows-2025, shell: 'msys2 {0}' }
          - { platform: mac-x64, os: macos-15-intel, shell: bash }
          - { platform: mac-arm64, os: macos-15, shell: bash }
    runs-on: ${{ matrix.os }}
    defaults:
      run:
        shell: ${{ matrix.shell }}
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: recursive
          persist-credentials: false
      - if: runner.os == 'Windows'
        uses: msys2/setup-msys2@v2
        with:
          msystem: MINGW64
          update: true
          install: make tar zip unzip zstd jq curl mingw-w64-x86_64-gcc
      - if: runner.os == 'Linux'
        run: sudo apt-get update && sudo apt-get install -y jq zstd unzip
      - if: runner.os == 'macOS'
        run: brew install jq zstd
      - name: Check tag matches plugin.json
        if: startsWith(github.ref, 'refs/tags/v')
        run: |
          set -eo pipefail
          version=$(jq -r .version plugin.json)
          if [ "v$version" != "$GITHUB_REF_NAME" ]; then
            echo "Tag $GITHUB_REF_NAME does not match plugin.json version $version" >&2
            exit 1
          fi
      - name: Get Rack SDK
        run: |
          set -eo pipefail
          curl -fsSL -o sdk.zip "https://vcvrack.com/downloads/Rack-SDK-${RACK_SDK_VERSION}-${{ matrix.platform }}.zip"
          unzip -q sdk.zip -d .. && rm sdk.zip
      - name: Build package
        run: |
          set -eo pipefail
          make dep RACK_DIR=../Rack-SDK
          make -j4 dist RACK_DIR=../Rack-SDK
          # The name plugin.mk gives the package, from the same jq calls; copy exactly that file, alone.
          package="$(jq -r .slug plugin.json)-$(jq -r .version plugin.json)-${{ matrix.platform }}.vcvplugin"
          rm -rf upload && mkdir upload
          cp "dist/$package" upload/
      - uses: actions/upload-artifact@v7
        with:
          name: package-${{ matrix.platform }}
          path: upload/
          if-no-files-found: error

  publish:
    if: startsWith(github.ref, 'refs/tags/v')
    needs: [test, build]
    runs-on: ubuntu-24.04
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      # Without merge-multiple, each artifact gets its own folder: packages/package-<platform>/.
      - uses: actions/download-artifact@v8
        with:
          pattern: package-*
          path: packages
      - name: Check and publish exactly the four packages
        shell: bash
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          set -eo pipefail
          slug=$(jq -r .slug plugin.json)
          version=$(jq -r .version plugin.json)
          expected=()
          for platform in lin-x64 win-x64 mac-x64 mac-arm64; do
            expected+=("packages/package-$platform/$slug-$version-$platform.vcvplugin")
          done
          found=$(find packages -type f | sort)
          if [ "$found" != "$(printf '%s\n' "${expected[@]}" | sort)" ]; then
            echo "Expected exactly these packages:" >&2
            printf '  %s\n' "${expected[@]}" >&2
            echo "Found:" >&2
            echo "$found" >&2
            exit 1
          fi
          gh release create "$GITHUB_REF_NAME" "${expected[@]}" \
            --repo "$GITHUB_REPOSITORY" --title "$GITHUB_REF_NAME" --verify-tag --generate-notes
```

## Event behaviour

| Event | test | build | Tag check | publish |
|---|---|---|---|---|
| Pull request | runs | four packages kept as artifacts | skipped | skipped |
| Push to `main` | runs | four artifacts | skipped | skipped |
| Push of tag `v2.1.0` with `"version": "2.1.0"` | runs | four artifacts | passes | release `v2.1.0` with the four packages |
| Tag `v2.1.0` with `"version": "2.0.9"` | runs | every build job fails | fails | skipped (needs `build`) |
| Any test exits nonzero | fails | runs | | skipped (needs `test`) |

The workflow token is read-only everywhere except `publish`. A pull request from a fork never reaches `publish`
because it is not a tag push. `--verify-tag` makes `gh release create` refuse to create the tag itself.

`harness/ci_check.py` in this skill checks the workflow above without GitHub: its structure, the `if:` conditions
for each event, and the `run:` scripts under bash with `make` and `gh` stubbed. In its fixtures, a build whose
`dist/` also holds an older package and a stray file uploads only the named package, and a build producing
`WrongSlug-9.0.0-lin-x64.vcvplugin` fails. The publish step releases exactly the four packages when they are
present, and publishes nothing for four `WrongSlug-9.0.0` packages plus an extra, the wrong version, an extra
package, a duplicate in another platform's artifact, a missing platform, or a package outside the artifact
folders. It does not run the Windows or macOS legs, the actions themselves or GitHub's expression engine.

## Caveats

- The Linux package is built on Ubuntu 24.04 and links against its glibc, so it may not load on older
  distributions. For the widest compatibility, build `lin-x64` with the toolchain, whose Linux compiler targets an
  Ubuntu 16.04 sysroot ([toolchain.md](toolchain.md)).
- On the macOS runners `make dist` signs the library ad hoc (`codesign -f -s -`, the default `CODESIGN` in
  `plugin.mk`); the toolchain's macOS cross builds sign it ad hoc with `rcodesign sign`. Nothing here signs with
  a Developer ID or notarizes.
- Releases are for users installing packages by hand. They are not how the VCV Library distributes plugins.

## VCV Library submission (separate from CI)

From the [`VCVRack/library` README](https://github.com/VCVRack/library/blob/48c088ba5367d63e3d3d3d02168aad141739d535/README.md):

- **Open-source plugins**: open an issue in `VCVRack/library` titled with the plugin **slug** (not its name), giving
  the Git URL and the commit hash to publish; a Library maintainer publishes that commit. For an update,
  increment `version` in `plugin.json` and post the new commit hash as a comment on the **existing** issue.
- **Closed-source freeware or commercial plugins**: contact VCV Support instead of opening an issue.
- Plugins must follow the VCV third-party module guidelines linked from that README.

Opening the issue or posting the comment is a public action on the owner's behalf: prepare the text, and let the
owner submit it. The Library entry is a submodule under `repos/<slug>` pinned to the published commit (a gitlink),
and the manifest is copied to `manifests/<slug>.json`; see [examples.md](examples.md) for how to read them.
