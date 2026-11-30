# Development

## Set up

Clone the repository. There is nothing to install: the validator and the operational tools use the Python standard library, and some tests use `git`, `ps` and `lsof`.

## Check a change

```bash
python3 scripts/validate_skills.py          # everything; takes minutes
python3 -O scripts/validate_skills.py       # the same, optimized: asserts must not matter
```

The validator takes no other option than `--self-test` (its own fixtures); anything else, `--help` included, runs all of it. While working, these are faster:

| Command | Checks |
|---|---|
| `python3 skills/<name>/scripts/<tool>.py --self-test` | One tool |
| `python3 evals/demos/cross_skill.py --self-test` | The operational tools together |
| `python3 scripts/operational_sync.py` | Generated copies are in sync (read-only) |
| `python3 scripts/operational_records.py FILE...` | Records are valid |
| `python3 scripts/validate_skills.py --self-test` | The validator's own rules |

[GitHub Actions](../.github/workflows/validate-skills.yml) runs the validator on every pull request and on pushes to `main`, on Linux.

## What the validator checks

Self-tests of every script, normally and under `-O`; links and anchors in the README, `skills/`, `rfcs/`, `operational/` and `evals/`; frontmatter and `agents/openai.yaml`; home-directory paths and embedded vendor models; generated copies; example records and scenario files; and that no new relative link leads from one skill into another. Its [docstring](../scripts/validate_skills.py) is the exact list.

**It does not read `guide/`.** It checks links into these pages from the README and the RFCs, and not the pages' own links or leaks. Those were checked once, for the revision that introduced them, with the validator's own functions.

## Change a skill

- `SKILL.md` has one-line `name` and `description` frontmatter. The description is at most 1024 characters, parses as one YAML scalar, and carries the triggers.
- `agents/openai.yaml` has a display name, a short description and a default prompt that names the skill as `$<name>`.
- Detail goes into `references/`, one level deep. Operational skills keep `SKILL.md` under 500 lines, and aim at about 150.
- Operational scripts are standard library only and have a `--self-test` that builds its own fixtures in a temporary folder and uses no `assert`.
- Operational skills name their siblings and say what to do without them. No new relative link leads into another skill; [the existing ones](../scripts/cross-skill-links.json) only shrink.
- No private paths, host names, product names or unpublished results.

The full list is the [definition of done](../rfcs/0001-agent-operations/07-roadmap.md#definition-of-done-for-every-skill-pr).

## Change a shared source

Edit the source, never a copy. Then:

```bash
python3 scripts/operational_sync.py --diff      # what would change
python3 scripts/operational_sync.py --write     # regenerate the copies
```

The copies are reviewed with their source, in the same pull request. `core.md` and `instructions.md` have a revision that goes up; a format keeps its version only when a field is added as optional. [operational/README.md](../operational/README.md) has the rules.

## Change a document

| What changed | Where it is written down |
|---|---|
| What an agent does | The skill's `SKILL.md` or reference |
| How parts fit together, for a reader | The page of this guide |
| A decision, a design, accepted evidence | The RFC; earlier text stays, and a correction is added beside it |
| What the project is, and where to look | The root README, kept short |

Implementation history does not go into the README. A statement about what works names what was tested, and where.

## Pull requests

Work on a branch; open a draft; the owner reviews and merges. Pull requests are squash-merged at the reviewed revision, and branches are kept. Evidence that a change relies on (validator runs, CI, mutation results) is in the pull request with the exact revision it belongs to.
