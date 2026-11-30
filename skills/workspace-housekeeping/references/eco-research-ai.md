# Research and AI

Downloaded models and datasets, locally generated artifacts, traces and baselines. A fact carries its source ([H1] to [H8], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is not
this machine's setting. Provenance, retention, runs and retirement: `research-provenance`, which this page does not repeat. Creation and reuse: [lifecycle](lifecycle.md). Evidence and deletion: [policy](policy.md#5-research-evidence).
**Nothing on this page authorizes a command.** Nothing is downloaded, trained or run to find something out.

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Hugging Face hub cache | `HF_HUB_CACHE`, `HF_HOME`, `cache_dir` in code [H1][H2] | `~/.cache/huggingface/hub` [H2] |
| **Its login token** | `HF_TOKEN`, `HF_TOKEN_PATH` [H2] | **In `HF_HOME`**, beside the caches [H2] |
| Assets and upload staging | `HF_ASSETS_CACHE`, `HF_XET_CACHE` [H2] | `assets`, `xet` in `HF_HOME` [H2] |
| Files placed elsewhere | `local_dir` in code or on the command line [H3] | None; it keeps a `.cache/huggingface` folder inside [H3] |
| `datasets` library | `HF_DATASETS_CACHE`, `HF_HOME` [H4] | `~/.cache/huggingface/datasets` [H4] |
| Torch Hub, weights | `set_dir()`, `TORCH_HOME`, `XDG_CACHE_HOME` [H6] | `~/.cache/torch/hub`, weights in `checkpoints` [H6] |
| Ollama models | `OLLAMA_MODELS` [H8] | `~/.ollama/models` (macOS) [H8] |
| Run outputs, traces, baselines | The project's own folders | Its registers, manifests and run records |

- The inventory reads `HF_HOME`, `HF_HUB_CACHE` and `TORCH_HOME` for existence and mount, the registers a project declares, and the records that name a location. It never opens `HF_HOME`: the token is there. `HF_DATASETS_CACHE`, `OLLAMA_MODELS` and what code sets are
  unknown to it.
- Which model a program uses is in code: read it for repository, **revision** and destination.

## What it is

| Found | Usually, by evidence |
|---|---|
| `blobs`, `snapshots/REVISION`, `refs` | Files named by hash; one folder per known revision with links to them; `refs/main` is where a branch **was** at the last download [H1] |
| The same with no links | A platform without symlinks, or the option that disables them: files are duplicated or moved into the snapshot folders [H1][H2] |
| A shared `blobs` folder at the top | Newer clients share files **between repositories**; other tools may delete one that another repository uses [H1] |
| `xet`, `.incomplete` | Upload staging, interrupted downloads [H1]: work in progress until nobody uses them |
| Torch `hub` | Repository code and weights [H6]: code from the network, not only data |
| A gated, private, deleted or revised model or dataset | **Not re-obtainable** on its name: access can be refused or reset by its author [H5], a branch moves [H1] |
| Trained, fine-tuned, converted, quantized, merged models; embeddings; derived datasets | **Unique** until a regeneration was demonstrated and compared |
| Simulation outputs, traces, measurements | By their run's retention; unregistered: unknown |
| Regression baselines, reference outputs | **Evidence,** even where a tool could write them again: rewriting changes a criterion |
| Prepared data in the `datasets` cache | Arrow files and indices of transformations [H4]: derived, as reproducible as the code and inputs that made them |
| Inference temporaries | Scratch only when a run registered it |

## Reuse and isolation

- **Exact revision:** a commit hash, not a branch or tag; and the digest of each file. A revision can be requested by branch, tag, pull request or commit [H3]: record what it **resolved** to.
- Downloaded and local are kept apart: a download has a repository, revision and digests; a local artifact has a run, inputs, code and environment. A converted copy inside a download cache is local evidence in the wrong place.
- A snapshot folder is a set of links [H1]: copying it without following them copies nothing, and moving `blobs` breaks every snapshot. Hard-linked or cloned copies: count and compare by content, not by name. Clones share blocks without sharing inodes.
- Offline use only with everything cached: with `HF_HUB_OFFLINE` a missing file is an error [H2].
- "Same seed" is not the same result: PyTorch does not guarantee it **across releases, commits, platforms, or between CPU and GPU** [H7].

## Who depends on it

- The hub cache: every program of the user that names no other place. The caches do not say which project uses a revision.
- A revision without a branch or tag may be **the pinned one** of some project; `hf cache prune` removes exactly those [H1].
- A local model or dataset: results, papers, products and manifests that cite it.
- Baselines: gates and releases.

## Growth

- Several revisions, quantizations and formats of one model; unfinished downloads. Torch Hub does not clean up by default [H6]. Ollama: [U].
- Hugging Face counts a shared file for each repository in per-repository sizes, and once in the total on disk [H1]: they do not add up, by design.
- Download size and price come before any "it can be fetched again": `hf download --dry-run` is documented to list sizes [H3], and needs the network and perhaps a login. It is not static discovery.

## What removes it

| Command | Documented scope | Dry run | Also affects |
|---|---|---|---|
| `hf cache rm` | Repositories, revisions, or one file **from every cached revision** [H1] | `--dry-run` [H1] | Every project that uses them |
| `hf cache prune` | **Unreferenced revisions,** unfinished downloads, unused shared files [H1] | `--dry-run`, which is off unless given [H9] | Projects pinned to a commit. `--yes` skips its confirmation [H9] |
| Removing the `xet` folder, as a page suggests | All of it [H1] | — | Uploads in progress. A recursive removal from a page is not a procedure |
| Deleting `HF_HOME` | Caches, assets **and the login** [H2] | — | Everything |
| `cleanup_cache_files()` | Arrow cache files in a dataset's directory [H4] | None documented | Other programs on that dataset |
| `torch.hub` with `force_reload` | **Deletes** the repository folder and weights, then downloads [H6] | None documented | Other users of them; what is offered now may differ |

Proposed per revision or file, with its repository, exact revision, digests, who uses it, whether it is offered **today**, size and cost; checked with the owner. Local and evidence classes are never proposed: retirement is `research-provenance`'s.

## Pitfalls

| Mistake | Correction |
|---|---|
| "Unreferenced, so unused" | A pin by commit has no reference |
| "It was downloaded, so it can be again" | Gated, deleted, revised [H5]; size, price, time |
| "The script can recompute it" | Not demonstrated, not equal [H7] |
| Publishing a listing of `HF_HOME` | The token is in that folder |
| Re-recording a baseline to make a check pass | An amendment, by the owner |

## Sources

All read 2026-11-29. A release named here is the latest then, which does not establish that a page of a main branch describes it.

| Key | Page | Version |
|---|---|---|
| H1, H2, H3 | huggingface_hub: [manage the cache](https://github.com/huggingface/huggingface_hub/blob/main/docs/source/en/guides/manage-cache.md), [environment variables](https://github.com/huggingface/huggingface_hub/blob/main/docs/source/en/package_reference/environment_variables.md), [download](https://github.com/huggingface/huggingface_hub/blob/main/docs/source/en/guides/download.md) | `main`; release 2.5.0 |
| H4 | [datasets: cache](https://github.com/huggingface/datasets/blob/main/docs/source/cache.mdx) | `main` |
| H5 | [Gated models](https://github.com/huggingface/hub-docs/blob/main/docs/hub/models-gated.md) | `main` |
| H6, H7 | PyTorch: [hub](https://docs.pytorch.org/docs/2.15/hub.html), [reproducibility](https://docs.pytorch.org/docs/2.15/notes/randomness.html) | 2.15 |
| H9 | [hf CLI reference](https://huggingface.co/docs/huggingface_hub/main/package_reference/cli#hf-cache-prune) | `main` |
| H8 | [Ollama FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx) | `main` |

**Not verified, so no guidance:** removing Ollama models; vector databases, experiment trackers and data version control; other model servers; caches of TensorFlow and JAX; licences.
