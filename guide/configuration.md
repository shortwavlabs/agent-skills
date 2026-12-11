# Configuration

The domain skills need none. The operational skills work with plain files, most of which appear only when a project uses them.

## In a project

| File or folder | Holds | Committed? | Written by | Defined in |
|---|---|---|---|---|
| `.agent-state/claims/` | Live claims, and stale ones kept for review | No | `coordination.py` | [Protocol](../skills/development-coordination/references/protocol.md) |
| `.agent-state/credentials/` | One private secret per open transfer offer (mode 0600 in a 0700 folder); read by the tool only, never by an agent | No | `coordination.py` | [Trust boundary](../skills/development-coordination/references/protocol.md#trust-boundary) |
| `.agent-state/handoffs/` | Handoff records, and earlier ones in `history/` | No | `handoff.py`, then the agent | [Record](../skills/agent-handoff/references/record.md) |
| `.agent-state/budget/<task>.<digest>.json` | One ledger per task (by default, per branch) | No | `budget.py` | [Ledger](../skills/resource-budgeting/references/ledger.md) |
| `.agent-state/budget/project.json` | The project's storage record: limits, locations, workspaces, shared locations; in the primary checkout | No | `budget.py project`, `workspace` | [Storage](../skills/resource-budgeting/references/storage.md) |
| `.agent-state/scratch/<id>/` | A run's own marked scratch | No | `budget.py run --scratch` | [Scratch](../skills/resource-budgeting/references/storage.md#scratch-workspaces) |
| `.agent-state/scratch/session-<id>/` | An agent session's temporary files, marked, with a lease | No | `storage_guard.py session start` | [Guard](../skills/resource-budgeting/references/guard.md#sessions-and-cleanup) |
| `.agent-state/storage/state.json` | Reservations and the last measurement, shared by the checkout's sessions | No | `storage_guard.py` | [Guard](../skills/resource-budgeting/references/guard.md#concurrent-sessions) |
| `ops/storage.json` | The project's profile, justified overrides, disposable folders, protected patterns | Yes | The owner, or a reviewed change | [Guard](../skills/resource-budgeting/references/guard.md#the-project-file) |
| `ops/budget.json` | Thresholds per operation, and a dated price list | Yes | The owner | [Ledger](../skills/resource-budgeting/references/ledger.md#files) |
| `ops/authorizations.json` | Standing authorizations | Yes, through a pull request the owner approves | The owner | [Authorization](../skills/agent-handoff/references/authorization.md) |
| `ops/gates.json`, `ops/releases/<label>/` | Release gates, manifests, releases, plans | Yes | `release.py`; the gates by the owner or a reviewed change | [release-governance](../skills/release-governance/SKILL.md) |
| `research/provenance.json` (default) and run manifests | Sources, findings, runs | Yes | `provenance.py` | [Register](../skills/research-provenance/references/register.md), [runs](../skills/research-provenance/references/runs.md) |

`.agent-state/` ignores itself: it contains a `.gitignore` with `*`. Ignored is not disposable: handoffs and ledgers are evidence, and `git clean -x` would delete them.

## On a machine

| File | Holds | Written by | Defined in |
|---|---|---|---|
| Trust policy: `/Library/Application Support/AgentOperations/trust-policy.json` (macOS), `/etc/agent-operations/trust-policy.json` (Linux) | Who the owner is, which repositories are trusted | The owner, with administrator rights | [Trust policy](../skills/instruction-governance/references/trust-policy.md) |
| `~/.local/state/agent-operations/` | The last reviewed policy revision; backups of instruction files | `trust_policy.py remember`, `policy_audit.py apply`, each run by the owner or with the owner's approval | [Trust policy](../skills/instruction-governance/references/trust-policy.md), [governance](../skills/instruction-governance/references/governance.md) |
| `storage.json` beside the trust policy (`/Library/Application Support/AgentOperations/`, `/etc/agent-operations/`) | Machine-wide storage values that differ from the defaults; extra cache folders | The owner | [Guard](../skills/resource-budgeting/references/guard.md#budgets) |
| Global instruction files | Canonical blocks between markers, and everything else of the owner's | The owner places the markers; `policy_audit.py apply` updates a block for an approved digest | [Governance](../skills/instruction-governance/references/governance.md) |

Without a trust policy, standing authorizations read as unknown. Without a budget file, thresholds are unknown. Without a project record, `run --scratch` is refused; storage limits are then the storage guard's defaults.

## What an owner sets up to adopt

Adoption is a decision per project, and none has been made in this repository. What each part needs:

| To use | Set up |
|---|---|
| Claims and handoffs | Nothing: the first use creates `.agent-state/` |
| Budgets | `budget.py declare`; `ops/budget.json` for thresholds |
| Default storage budgets and session cleanup | Nothing; `ops/storage.json` for a profile, overrides and disposable folders |
| Mutation gates | `coordination.py install-hooks` per checkout; the agent gate registered by the owner per runtime |
| Accounted storage limits and run scratch | `budget.py project init`, `root`, `limit`, and `registers` (which provenance registers apply, or none) |
| Research records | The first `provenance.py source add` |
| Releases | A committed gates file |
| Standing authorizations | The trust policy, and entries that the owner approved on the host |
| Consultation triggers in every agent | The canonical instruction blocks, placed by the owner ([a proposed change](../rfcs/0001-agent-operations/10-proposed-consultation-triggers.md) is not applied) |

Pin one revision of the operational skills for everyone who works on the project.

## Environment

No option or environment variable selects other budget files, limits or measurements. `budget.py run --scratch` sets `TMPDIR`, `TMP`, `TEMP` and `BUDGET_SCRATCH` for the command it runs. `CODEX_HOME` moves Codex's instruction file.
