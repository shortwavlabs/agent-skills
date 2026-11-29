# Python

Interpreters, environments and the caches of uv, pip, Poetry and Conda. A fact carries its source ([P1] to [P14], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A
documented default is not this machine's setting. Creation and reuse: [lifecycle](lifecycle.md). Classes, approval and deletion: [policy](policy.md#6-deletion). **Nothing on this page authorizes a command.**

**New projects:** uv is a reasonable default where it fits. Existing pip, Poetry or Conda projects are **not** migrated by this skill: uv is no exact clone of pip, and reads neither `pip.conf` nor
pip's variables [P4].

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Project environment, venv | The path given when it was made | None; `.venv` is a convention |
| Project environment, uv | `UV_PROJECT_ENVIRONMENT` [P2] | `.venv` in the project or workspace root [P3] |
| Environment, Poetry | `virtualenvs.in-project`, `virtualenvs.path`, `POETRY_*` variables [P10] | **`{cache-dir}/virtualenvs`**, or an existing `.venv` in the project [P10] |
| Environments and packages, Conda | `envs_dirs`, `pkgs_dirs`, `CONDA_ENVS_PATH`, `CONDA_PKGS_DIRS` [P13] | The installation's `envs` and `pkgs` [P13] |
| uv cache | `--cache-dir`, `UV_CACHE_DIR`, `tool.uv.cache-dir` [P1] | `$XDG_CACHE_HOME/uv` or `~/.cache/uv` (macOS too) [P1] |
| uv's Pythons | `UV_PYTHON_INSTALL_DIR` [P5] | `python/` under `~/.local/share/uv` [P3] |
| pip cache | `XDG_CACHE_HOME` (on macOS since pip 26.2) [P8] | `~/Library/Caches/pip` (macOS), `~/.cache/pip` (Linux) [P8] |
| Poetry cache | `cache-dir`, `POETRY_CACHE_DIR` [P10] | `~/Library/Caches/pypoetry` (macOS), `~/.cache/pypoetry` (Linux) [P10] |

- The inventory reads `pyproject.toml` (`requires-python` only), `.python-version`, the digests of `uv.lock`, `poetry.lock` and `pdm.lock`, `pyvenv.cfg` of first-level folders, and `UV_CACHE_DIR`, `UV_PROJECT_ENVIRONMENT`,
  `UV_PYTHON_INSTALL_DIR`, `VIRTUAL_ENV`, `PIP_CACHE_DIR`. It does not read Poetry's or Conda's configuration, `uv.toml` or `pip.conf`: unknown.
- **Do not run `uv` or `poetry` to find out.** uv downloads a missing Python by default (`python-downloads = "automatic"` [P6]); commands may create or change environments.

## What it is

| Found | Usually, by evidence |
|---|---|
| An environment | Meant to be recreated, not moved or copied [P7]. With undocumented manual changes, editable installs of unpushed work or data inside, it is unknown |
| `pyvenv.cfg` | Names the Python it was made with (`home`) [P7]: at creation, not now |
| An interpreter | Shared. uv's are its "non-disposable" data [P3] |
| The uv cache | Downloaded **and locally built** packages. **Also environments:** those of scripts with inline metadata, and project environments when the `centralized-project-envs` preview is on [P3] |
| The pip cache | HTTP responses and **wheels built here** [P8] |
| The Poetry cache | Package data; **by default the environments too** [P10] |
| Conda `pkgs` | What environments are linked or copied from [P13] |
| A wheel built here | May have taken hours and depend on this machine's compiler and libraries: cost and uniqueness are part of any proposal |

## Reuse and isolation

- **An environment belongs to one project,** one interpreter and one lock file: never share it. An absolute `UV_PROJECT_ENVIRONMENT` used for several projects is overwritten by each [P2].
- Scripts in an environment hold the absolute path of its interpreter; after a move, of a parent folder too, it is recreated [P7].
- What is shared is the cache. uv's takes several readers and writers at once, and locks the environment it installs into [P1]. It should be on the environment's filesystem, or uv copies [P1].
- A lock file says what was resolved, not what is installed. `uv sync` is **exact** by default: it removes what is not selected for installation (`--inexact` keeps it). `uv run` is inexact by default, exact with `--exact` [P9]. A Conda explicit list is usually for one platform; lock files for several need Conda 26.5 [P14].
- pip uses a cached wheel of the same name and version, also one that was built where optional extensions could not be [P8]: a local wheel is not evidence of a full build.
- Conda: hard links where possible, else copies; symlinks only with `allow_softlinks`, off by default [P13].

## Who depends on it

| Shared thing | Who, and how |
|---|---|
| An interpreter | Every environment whose `bin` links to it or whose `pyvenv.cfg` names it [P7]. uv's environments follow a link per minor version, so `uv python upgrade` changes them; one made with an exact patch version stays [P5] |
| uv cache | Clones (macOS, Linux) and hard links (Windows) survive its removal. **With `link-mode = "symlink"` every installed package breaks** [P6]. Script and centralized environments are inside it [P3] |
| pip cache | Whether an installed package depends on it is not stated [U] |
| Conda `pkgs` | With symlinks, environments break; those that `conda info --envs` does not list are not checked [P12] |
| Poetry cache folder | The environments of every project that uses the default [P10] |

## Growth

- Large packages (scientific, machine learning) repeat across environments. Hard links share an inode and can be counted once. **Clones share blocks without sharing an inode,** so no inode count deduplicates them: their allocated sizes are an upper bound, and removing one may free little.
- uv estimates what a cleanup reclaims; a preview feature accounts for hard links and clones [P1]. Neither is a measurement of the volume.
- uv keeps old Pythons after an upgrade, because environments may use them [P5].
- No automatic eviction is documented on the uv, pip, Poetry and Conda pages read.

## What removes it

| Command | Documented scope | Dry run | Also affects |
|---|---|---|---|
| `uv cache clean [package]` | All entries, or one package's [P1] | None documented | Symlinked packages; script and centralized environments |
| `uv cache prune` | Unused entries **and all centralized project environments**; "safe to run periodically" is the vendor's word [P1] | None documented | Those environments are recreated when needed, which may download |
| Either, with `--force` | Ignores the lock that waits (5 min) for other uv processes [P1] | — | Not used |
| Deleting inside the uv cache | "Never safe" [P1] | — | — |
| `uv sync`, `uv run --exact` | Packages not selected for installation, in the environment it targets; a system environment can break [P2][P9] | Not read [U] | Manual additions |
| `pip cache purge`, `remove` | Everything, or a pattern [P8] | None documented | Wheels built here |
| `poetry env remove --all` | All managed environments of the project; with `in-project`, `.venv` without any argument [P11] | None documented | — |
| `poetry cache clear` | Packages of a cached repository [P11] | None documented | That it spares the environments in the cache folder is not stated [U] |
| `conda clean -p` / `-a` | Unused packages; `-a` adds index, archives, temporary files, logs [P12] | `--dry-run` [P12] | Symlinked environments it does not list |
| `conda clean -f` | **All** writable package caches, not part of `-a` [P12] | `--dry-run` [P12] | Breaks symlinked environments |

Environments of one project: proposed after a look for manual changes, with its lock file and interpreter named. Caches and interpreters: the owner's, with the dependants known.

## Pitfalls

| Mistake | Correction |
|---|---|
| Deleting `~/.cache/pypoetry` or the uv cache as "only a cache" | Environments may be inside [P3][P10] |
| "It has a lock file, so it can be rebuilt" | Resolution is not re-obtainability: yanked, private and locally built packages |
| Trusting `pyvenv.cfg` for the current interpreter | It is from creation; the link behind it can move [P5][P7] |
| `uv sync` into a shared or system environment | It removes what it does not know [P2] |
| Letting a tool pick the Python | It may download one [P6]. Poetry too can install and remove Pythons [P11] |
| `virtualenvs.create = false` | Poetry may install into the system's Python [P10] |

## Sources

All read 2026-11-29 from the published page. uv, Poetry pages state no version: latest releases then, uv 0.13.10 and Poetry 2.5.2.

| Key | Page | Version |
|---|---|---|
| P1 | [uv: caching](https://docs.astral.sh/uv/concepts/cache/) | not stated |
| P2 | [uv: project configuration](https://docs.astral.sh/uv/concepts/projects/config/) | not stated |
| P3 | [uv: storage](https://docs.astral.sh/uv/reference/storage/) | not stated |
| P4 | [uv: compatibility with pip](https://docs.astral.sh/uv/pip/compatibility/) | not stated |
| P5 | [uv: Python versions](https://docs.astral.sh/uv/concepts/python-versions/) | not stated |
| P6 | [uv: settings](https://docs.astral.sh/uv/reference/settings/) (`link-mode`, `python-downloads`) | not stated |
| P7 | [venv](https://docs.python.org/3/library/venv.html) | Python 3.15.2 |
| P8 | [pip: caching](https://pip.pypa.io/en/stable/topics/caching/), [pip cache](https://pip.pypa.io/en/stable/cli/pip_cache/) | pip 26.3 |
| P9 | [uv: syncing](https://docs.astral.sh/uv/concepts/projects/sync/) | not stated |
| P10 | [Poetry: configuration](https://python-poetry.org/docs/configuration/) | not stated |
| P11 | [Poetry: commands](https://python-poetry.org/docs/cli/) | not stated |
| P12 | [conda clean](https://docs.conda.io/projects/conda/en/stable/commands/clean.html) | conda 26.10.0 |
| P13 | [conda settings](https://docs.conda.io/projects/conda/en/stable/user-guide/configuration/settings.html) | stable |
| P14 | [conda: managing environments](https://docs.conda.io/projects/conda/en/stable/user-guide/tasks/manage-environments.html) | stable |

**Not verified, so no guidance:** dry runs of `uv sync`; what `poetry cache clear` leaves; pyenv and other version managers; PDM and Hatch; sizes and eviction of Conda caches; wheel build caches of compilers.
