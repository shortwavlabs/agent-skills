# plugin.json reference

Summarized from the VCV manual's Manifest page; the build reads `slug` and `version` from this file with `jq`, and
Rack loads it at startup. A plugin whose manifest fails to parse is not loaded; `log.txt` says
`Could not load plugin` with the JSON error.

## Plugin fields

| Field | Required | Notes |
|---|---|---|
| `slug` | yes | Letters, digits, `-`, `_`. Never changes after release: patches refer to it. Prefixing a brand helps uniqueness (`MyBrand-Utilities`) |
| `name` | yes | Display name; may change |
| `version` | yes | `MAJOR.MINOR.REVISION`, no `v`. MAJOR matches Rack's major version (2) |
| `license` | yes | An SPDX identifier (`GPL-3.0-or-later`, `MIT`, `BSD-3-Clause`, `CC0-1.0`), `proprietary` for freeware, or a licence URL |
| `author` | yes | Person or company |
| `brand` | no | Prefix shown before module names in the browser; defaults to `name` |
| `description` | no | One line |
| `authorEmail`, `authorUrl`, `pluginUrl`, `manualUrl`, `sourceUrl`, `donateUrl`, `changelogUrl` | no | `sourceUrl` is the project page, not the `.git` URL |
| `minRackVersion` | no | Minimum Rack version for VCV Library downloads; honoured by Rack 2.4.0 and later |
| `modules` | yes | Array of module entries, may be empty |

## Module fields

| Field | Required | Notes |
|---|---|---|
| `slug` | yes | Equals the string passed to `createModel<>()`; never changes after release |
| `name` | yes | Display name; may change |
| `description` | no | One line, shown in the browser |
| `tags` | no | From the list below |
| `keywords` | no | Search aliases; not displayed |
| `manualUrl` | no | Overrides the plugin's |
| `modularGridUrl` | no | For hardware clones |
| `hidden` | no | Hides a retired module from the browser and Library while old patches still load it |

A module is registered in three places that must agree: this entry, the `Model*` created with the same slug, and
`p->addModel()` in `init()` ([module-template.md](module-template.md)). A model added in `init()` without a
manifest entry stops the whole plugin from loading (`Plugin defines module ... but it is not defined in manifest`).

## Tags

`Arpeggiator`, `Attenuator`, `Blank`, `Chorus`, `Clock generator`, `Clock modulator`, `Compressor`, `Controller`,
`Delay`, `Digital`, `Distortion`, `Drum`, `Dual`, `Dynamics`, `Effect`, `Envelope follower`, `Envelope generator`,
`Equalizer`, `Expander`, `External`, `Filter`, `Flanger`, `Function generator`, `Granular`, `Hardware clone`,
`Limiter`, `Logic`, `Low-frequency oscillator`, `Low-pass gate`, `MIDI`, `Mixer`, `Multiple`, `Noise`,
`Oscillator`, `Panning`, `Phaser`, `Physical modeling`, `Polyphonic`, `Quad`, `Quantizer`, `Random`, `Recording`,
`Reverb`, `Ring modulator`, `Sample and hold`, `Sampler`, `Sequencer`, `Slew limiter`, `Speech`, `Switch`,
`Synth voice`, `Tuner`, `Utility`, `Visual`, `Vocoder`, `Voltage-controlled amplifier`, `Waveshaper`.

Tags are case-insensitive, and Rack also accepts some aliases (`VCO`, `LFO`, `VCA`, `EQ`, `Poly`), but write the
names above. This list is Rack 2.6.6's `src/tag.cpp`; check it there for later versions.

## Example

```json
{
  "slug": "ExampleBrand-Voices",
  "name": "Voices",
  "version": "2.1.0",
  "license": "GPL-3.0-or-later",
  "brand": "Example Brand",
  "author": "Example Author",
  "sourceUrl": "https://github.com/example/voices",
  "minRackVersion": "2.4.0",
  "modules": [
    {
      "slug": "Vco",
      "name": "VCO",
      "description": "Polyphonic oscillator with a band-limited saw",
      "tags": ["Oscillator", "Polyphonic"]
    },
    {
      "slug": "Sampler",
      "name": "Sampler",
      "description": "One-shot and looping sample player",
      "tags": ["Sampler"]
    }
  ]
}
```

## Versions, tags and releases

- Bump `version` for every release; the package name is `<slug>-<version>-<os>-<cpu>.vcvplugin`.
- The CI example in [ci-cd.md](ci-cd.md) releases on a git tag `v<version>` (here `v2.1.0`) and fails if the tag
  and `plugin.json` disagree.
- For the VCV Library, a maintainer publishes the commit you submit, and each update needs a higher `version`
  ([ci-cd.md](ci-cd.md#vcv-library-submission-separate-from-ci)).
