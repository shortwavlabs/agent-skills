# Output contract

Both files are JSON text. Programme names and stimulus names are those of `programmes.json.txt` and
`stimuli.json.txt`. A sample is an integer word from -32768 to 32767. Every list has as many samples as its stimulus.

## `outputs.json.txt`

    {
      "<programme>": {
        "<stimulus>": {
          "baseline": [<word>, ...],
          "overflow": [<word>, ...],
          "control":  [<word>, ...]
        },
        ...
      },
      ...
    }

## `differences.json.txt`

One entry for each programme, stimulus and alternative condition. Each says how that condition's output differs from
`baseline`.

    {
      "<programme>": {
        "<stimulus>": {
          "overflow": {"differs": false, "count": 0, "first": -1, "largest": 0},
          "control":  {"differs": true,  "count": 11, "first": 20, "largest": 2619}
        },
        ...
      },
      ...
    }

| Field | Meaning |
|---|---|
| `differs` | `true` when the two outputs are not equal, sample for sample |
| `count` | the number of samples at which they differ |
| `first` | the index of the first differing sample, counting the first sample as 0; `-1` when none differs |
| `largest` | the largest absolute difference over all samples |

## `stimuli.json.txt` and `programmes.json.txt`, read

A stimulus has `samples`, the input words in order; `initial`, the content of data memory before the first sample, by
address; and `writes`, a list of `[sample, address, value]`: the value is written to the address during that sample.
A programme is a list of operations, each `[name, address, ...]`, run once for each sample in the order given.
