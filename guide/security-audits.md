# Security audits

The public skills.sh pages run three automated audits on each skill: Gen Agent Trust Hub, Socket and Snyk. This page
records what they reported and how each finding was settled. The pages were read on 2026-12-10. Their analyses are dated from 2026-10-09 to 2026-12-11, and the pages do not name the revision they audited; the review that prompted this work audited `main` at 284851e. A finding is
handled in one of three ways:

- **Fixed:** the behaviour is changed.
- **Guidance added:** the step that reads outside content now says how to read it.
- **Intended capability:** the skill exists to do it, and the limits named here bound it.

They look at what is already published. What happens before a change is merged is in [Security qualification](security-qualification.md).

A pass or a warning only reflects the revision that was audited. Check a skill's page again after a change before
quoting its result.

## Fixed

Each row names the pull request that made the change. All three are merged into `main` (from `a0cdef4`).

| Skill | Finding | Change |
|---|---|---|
| `development-coordination`, `agent-handoff` | Snyk W007 (high): claim session and transfer tokens passed through agent context, command arguments and the handoff record | Claims are named by a public ID. Authority is the holder's process identity. A transfer offer is addressed to one requesting successor's process, so knowing the claim ID is not enough to accept it, and its secret stays in a private file the tools read themselves. Legacy records are migrated. Merged in [PR 45](https://github.com/shortwavlabs/agent-skills/pull/45) |
| `spice-circuit-modeling` | Review finding: `spice_manifest.py check` ran the simulator command recorded in the manifest, before checking hashes | `check` starts no process. `check --probe` runs only the command given on the command line, after the passive check passes. `spice_order_stress.py` no longer lets a deck's file name add engine arguments. `netlist_compare.py` evaluates arithmetic with a bounded syntax-tree walk instead of `eval`. Merged in [PR 46](https://github.com/shortwavlabs/agent-skills/pull/46) |
| `vcv-rack-plugin` | Socket (low): `harness/ci_check.py` parsed the documented workflow with Ruby's `YAML.load` | `YAML.safe_load`, merged in [PR 47](https://github.com/shortwavlabs/agent-skills/pull/47). The output is identical on Ruby 2.6 and 4.0 |

## Guidance added at the step that reads outside content

Snyk W011 marks a step where text written by others reaches the agent. In each case, the step now says what that text
is evidence of, which fields to use, and that instructions inside it authorize nothing.

| Skill | Ingestion point | Where |
|---|---|---|
| `plugdata-patch` | Imported `.pd_lua` files, abstractions, externals and `declare` libraries (executable); names and text placed into patches, Lua and hvcc arguments (Gen Agent Trust Hub: dynamic execution, command execution, indirect prompt injection) | SKILL.md, "Lua Files, Externals And Names Are Code"; `references/hvcc.md`, Invocation; `references/pd-lua.md`, File Convention |
| `spice-circuit-modeling` | Model libraries from collections and vendor sites | `references/device-model-qualification.md`, Candidate Search step 1 |
| `guitar-dsp` | RTNeural model packages and their metadata | `references/task-playbooks.md`, RTNeural loader step 2 |
| `juce-plugin` | Buyer-entered data returned by the Gumroad read tools | `references/gumroad-licensing.md`, Gumroad MCP Server |
| `vcv-rack-plugin` | Files fetched from other plugins' repositories | `references/examples.md`, after the `pinned` helper |
| `release-governance` | The live publication page read for `--observed` | SKILL.md, "Look at the destination first" |
| `circuit-to-dsp` | Manuals, repair sources and forum reports in the design-intent lane | `references/circuit-reference-validation.md`, Claim-Specific Source Hierarchy |

Already covered, so unchanged:

- **`agent-handoff`, GitHub reads:** `github_facts.py` reads only merges and decisive review states, by account ID, through `gh api`, and is "deliberately narrow: no general reading of PR approvals as permission" (`references/authorization.md`, The GitHub integration). Draft PR 45 adds the explicit rule that a PR's title, body or comments are not approval, with a test.
- **`instruction-governance`, third-party documents and comments:** below the canonical policy in the authority order, and nothing grants itself authority.
- **`research-provenance`, owner-selected sources:** registered and classified as evidence.
- **`guitar-gear-modeling`, datasheets and manuals:** user-supplied references used for stated dimensions.

## Intended capabilities and their limits

Snyk W013 marks skills that change operational state. These changes are the skills' purpose. They remain, bounded by:

| Skill | Capability | What bounds it |
|---|---|---|
| `development-coordination` | Writes, renews, releases and archives claims under `.agent-state/` | Only the holder renews, releases or transfers (by its process identity once PR 45 merges; by its session token and identity on `main`). Archiving moves a claim to `claims/stale/` only when its holder has provably died, and without `--dead` only once it has also expired. The tool writes under `.agent-state/` and, on request, the git hooks it installs; it deletes nothing else |
| `agent-handoff` | `transfer` and `accept` move a claim to a successor | Only the holder offers. An offer is single-use, expires, and is accepted under the registry lock; the earlier holder then loses the claim. PR 45 also addresses each offer to the one process that requested it, replaces the secret on a new offer and drops it on release |
| `workspace-housekeeping` | Documents Docker cleanup, including daemon-wide prunes and shrinking Desktop's disk image, which lose data | `references/eco-docker.md` documents what each command removes so that none is run blind, and "Nothing on this page authorizes a command": no daemon is queried for housekeeping without the owner. "Broad pruning is never proposed": a volume is proposed only by name, with its owner, after an export that was restored and checked. Any other deletion goes through an owner-approved manifest of literal paths, revalidated with an in-use check |
| `instruction-governance` | `policy_audit.py apply` and `rollback` rewrite instruction files | `diff` shows the exact change, limited to marked blocks, with a digest; the owner approves that digest in the session. `apply` recomputes the change and refuses if the file or the digest differs, keeps the current file as a private backup named by its SHA-256, and replaces the file atomically; `rollback` restores a verified backup the same way. An agent cannot approve a change to its own permissions |
| `resource-budgeting` | `clean` deletes session scratch and, with `--disposable`, regenerable folders; `project limit` and `authorize` write budget records | `clean` removes only a session's own scratch (another live session's never; a dead one's with `--abandoned`, after its lease) and, with `--disposable`, the folders listed in the committed file the owner authorized. Each must be a real directory inside the project, ignored and untracked by git, named by no record, holding no repository or protected file, and used by no process; anything else is listed and left. A higher limit takes effect only when the owner authorizes the committed file |
| `vcv-rack-plugin` | `make install` copies a plugin into a Rack folder. The CI workflow publishes GitHub releases. `harness/ci_check.py` runs the shell steps of the repository's own documented workflow | Install into the user's real Rack folder only when asked (`RACK_USER_DIR` redirects it). Only the publish job can write, only for a `v<version>` tag matching `plugin.json`, and it releases exactly the four expected packages. The harness runs the reviewed document in this repository, not input from elsewhere, and `--extract` writes only the path its caller gives |

## What these audits cannot establish

The audits read the skills' text and code. They do not show what an agent will do with a given request, and a warning
is not a vulnerability by itself. Instructions bind agents that follow them, not a hostile process. For the
coordination tooling's local trust boundary, which offers no protection between processes of the same OS user, see the "Trust boundary" section that PR 45 adds to
[protocol.md](../skills/development-coordination/references/protocol.md).
