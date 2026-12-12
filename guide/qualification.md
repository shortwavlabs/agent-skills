# Qualification

What has been tested, on what, and what that does not show. The evidence itself, with exact revisions, is in the [RFC 0001 roadmap](../rfcs/0001-agent-operations/07-roadmap.md) and the [Phase 4 exit record](../rfcs/0001-agent-operations/11-phase-4-exit.md); this page only summarizes.

## Kinds of evidence

| Kind | What it is | State |
|---|---|---|
| Repository checks | Links, formats, copies, and leak patterns, in every document, this guide included ([what they miss](development.md#what-the-validator-checks)) | Run on every change |
| Security check | Listed patterns in every file, each match fixed or explained ([procedure](security-qualification.md)). It is no statement that a skill is safe | Run on every change |
| Self-tests | Each script against fixtures it builds; refusals have passing twins; normally and under `-O` | Run on every change |
| Cross-skill scenarios | The operational tools' real commands together, in synthetic checkouts ([cross_skill.py](../evals/demos/cross_skill.py)) | Run on every change |
| Mutation campaigns | Deliberate defects that the self-tests must notice ([evals/mutation](../evals/mutation/)) | Run by hand, for the code of one revision; never in CI. Results are not added up across revisions, and where code changed since, they no longer describe it |
| Vult and Faust kernels | The examples of both skills and three circuits, compared with C++ references and ngspice, with deliberate defects; eight agent sessions, old text against new, without a difference ([evals/dsp-languages](../evals/dsp-languages/README.md)) | Run by hand with pinned compilers; not in CI, which has neither |
| Scenario records | 97 described situations with expected and forbidden behaviour (`evals/<skill>/scenarios`) | Checked for form only. Their set-ups do not exist and **none has been run with an agent** |
| Trigger sets | About 20 prompts per operational skill | Not run in CI |
| Use on real projects | Adoption | **No product.** The tools were used while this repository was developed, and the friction noted there is in the roadmap record; nothing more |

A test that passes shows that the tool does what the test asks. It does not show that an agent will follow a skill, or that the rules fit your project.

## Operational tools by platform

| | State | Limits |
|---|---|---|
| macOS | Qualified locally: every self-test and cross-skill scenario | Cooperative; external volumes were simulated; a size is an upper bound on what deleting would recover |
| Linux | Self-tests qualified on a hosted runner | **Scratch removal is not qualified**: it is refused where not every process can be seen, and has not been tested on a suitable machine. For the same reason, coordination's idle check and `guard` are exercised there only on their unknown path; claims and transfer binding run in full |
| Windows | **Unsupported, untested** | Only the notice that says so is tested, by replacing the platform's name |

## Acceptance

The four implementation phases of RFC 0001 that were built (1, 2, 3a and 4) were reviewed independently and accepted; 3b was omitted. Phase 4's fourteen criteria are accepted **within the documented operating scope** ([matrix](../rfcs/0001-agent-operations/11-phase-4-exit.md)). That is not readiness for unattended adoption.

## Known limits

- Coordination is cooperative, and the tools are not a security sandbox. Between a check and an operation, others can act.
- Agents on a project use one revision; mixed revisions are not qualified.
- Release records are found within [stated boundaries](../skills/resource-budgeting/references/storage.md#scratch-workspaces), and none is made while scratch is being removed during controlled adoption.
- The inventory's class is a proposal. It is not eligibility for removal, and eligibility is not authorization.
- Scratch that holds a repository is refused, also a fetched dependency; `.hg`, `.svn` and `.jj` are recognized without a test of their own.
- The cost of the dependency searches on a large checkout has not been measured.
- Where the older references say "untested" or "documented fallback" about Windows, the accepted statement is: unsupported.
- Process lists are complete only for the user who runs the check.
- The storage guard, the mutation gates and the agent gate are **implemented and self-tested on small fixtures, not independently reviewed, not mutation-tested and not used in a product project**; the earlier acceptance does not extend to them, nor to the parts of `coordination.py` that changed with them. Their [limits](storage-and-gates.md#what-it-still-cannot-prevent) are listed.

## Domain skills

They are instructions and references. Their scripts have self-tests where they offer them, and each skill says what evidence it rests on. They qualify no product.

**Operational tooling and audio plug-ins are qualified separately.** Which formats and systems a product supports is shown by that product's own gates, on its own bytes.
