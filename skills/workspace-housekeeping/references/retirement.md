# Retiring a project

A project that is no longer developed should cost almost nothing to keep, and should still give back what it taught.
Retirement keeps the technical value. It does not keep the ability to replay every experiment that led to it: that
ability is given up deliberately, by the owner, once.

Retirement is the owner's decision, for a named project. It is R3 for everything unique, so it runs from a written
checklist that the owner approves, not from this page.

## What is kept

| Kind | Examples | Kept as |
|---|---|---|
| 1. Source and research intellectual property | The repository with all branches and tags; derivations, models, findings, decisions, negative results | The private remote, plus a verified bundle in the independent backup |
| 2. Irreplaceable inputs and authoritative references | Original measurements, recordings, schematics, sealed held-out data, the frozen reference deck | The independent backup, restored and compared before anything local goes |
| 3. Accepted product candidates | Released and approved builds with their manifests, signing evidence, rollback targets | As above, with digests in the retirement record |
| 4. Reproducible intermediate results | Reference renders, sweep tables, fixtures | **Their manifests, digests and generating commands only.** The bytes go, unless one is the only evidence for a finding that is kept |
| 5. Disposable experiments and failed hypotheses | Diagnostic traces, abandoned variants, build trees, caches | **A paragraph each in the findings:** what was tried and why it failed. The bytes go |

## Procedure

1. **Inventory** by kind, with allocated sizes (`artifact_ops.py measure`, `storage_guard.py scan`). Everything gets
   exactly one kind; what nobody can place is kind 2 until someone can.
2. **Write the retirement record** in the repository: what the project established, what stays open, where kinds 1
   to 3 are kept, the digests of what was removed from kind 4, and which reproducibility is given up.
3. **Push and bundle** every branch, tag, stash and reflog-only commit that is to survive.
4. **Back up kinds 1 to 3** to independent storage; restore a representative part and compare contents.
5. **The owner approves the deletion manifest** for the local kinds 4 and 5, and for the local copies of 1 to 3 if the
   checkout itself is to go.
6. **Revalidate and remove:** nothing running in the project, the set unchanged, the backup still verified.
7. **Measure** the volume's free space before and after, and record the recovered figure as measured.

## What retirement does not need

- Regenerating anything to prove it could be regenerated.
- Keeping intermediate data because a manifest once named it: the manifest and the digest are the record.
- A complete historical experiment log. The findings and the negative results are what a later project reuses.

A retired project reopens from its remote and its backup. Until the owner reopens it, agents leave it alone.
