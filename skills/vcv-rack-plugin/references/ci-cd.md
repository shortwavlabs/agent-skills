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
it must exit nonzero when a test fails.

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
          make -j4 dist RACK_DIR=../Rack-SDK
          ls dist/*-${{ matrix.platform }}.vcvplugin
      - uses: actions/upload-artifact@v7
        with:
          name: package-${{ matrix.platform }}
          path: dist/*.vcvplugin
          if-no-files-found: error

  publish:
    if: startsWith(github.ref, 'refs/tags/v')
    needs: [test, build]
    runs-on: ubuntu-24.04
    permissions:
      contents: write
    steps:
      - uses: actions/download-artifact@v8
        with:
          pattern: package-*
          path: packages
          merge-multiple: true
      - name: Check all four packages exist
        shell: bash
        run: |
          set -eo pipefail
          missing=0
          for platform in lin-x64 win-x64 mac-x64 mac-arm64; do
            n=$(ls packages/*-"$platform".vcvplugin 2>/dev/null | wc -l)
            if [ "$n" -ne 1 ]; then echo "Expected one $platform package, found $n" >&2; missing=1; fi
          done
          exit $missing
      - name: Create release
        shell: bash
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          gh release create "$GITHUB_REF_NAME" packages/*.vcvplugin \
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

## Caveats

- The Linux package is built on Ubuntu 24.04 and links against its glibc, so it may not load on older
  distributions. For the widest compatibility, build `lin-x64` with the toolchain, whose Linux compiler targets an
  Ubuntu 16.04 sysroot ([toolchain.md](toolchain.md)).
- macOS packages are signed only if the project sets `CODESIGN` (see `plugin.mk`); nothing here notarizes them.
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
