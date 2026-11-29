# Publication, rollback, withdrawal and recovery

## Contents
- [From preparation to publication](#from-preparation-to-publication)
- [The plan](#the-plan)
- [Confirmations](#confirmations)
- [One step at a time](#one-step-at-a-time)
- [When a step fails](#when-a-step-fails)
- [Changing something already published](#changing-something-already-published)
- [Rollback and withdrawal](#rollback-and-withdrawal)
- [Recovery](#recovery)
- [What the release workflows use](#what-the-release-workflows-use)
- [Limitations](#limitations)

## From preparation to publication

| Stage | Command | What it permits |
|---|---|---|
| Qualified | `check` | Nothing |
| Decided | `decide` | Nothing outside the repository |
| Rehearsed | `review` | Nothing: it changes nothing and can be repeated |
| Authorized | `authorize`, per destination, with the owner's confirmation | That one step, now, once |

A draft product, an unlisted page or a scheduled post is a publication step as soon as someone outside can reach it, or it will happen by
itself. Creating an unpublished draft in a store is an external change too: ask under the project's own rules.

## The plan

```json
{"kind": "publication-plan", "version": 1, "product": "synth-drive", "product_version": "1.4.0",
 "store_product_id": "<the store's stable ID>", "price": {"amount": "29.00", "currency": "USD"},
 "release": {"path": "ops/releases/1.4.0-rc.2/release.json", "candidate": "<sha256 of the manifest>", "basis": "<sha256: see below>"},
 "artifacts": [{"name": "mac", "sha256": "<the subject's digest>"}],
 "copy": [{"path": "marketing/store.md", "sha256": "<digest>"}], "assets": [{"path": "marketing/cover.png", "sha256": "<digest>"}],
 "destinations": [
   {"id": "store", "kind": "store", "target": "https://store.example/l/synth-drive", "action": "publish",
    "artifacts": ["mac"], "copy": ["marketing/store.md"], "assets": ["marketing/cover.png"], "undo": "Unpublish; buyers keep their downloads"},
   {"id": "newsletter", "kind": "newsletter", "target": "the customer list", "action": "send",
    "artifacts": [], "copy": ["marketing/store.md"], "assets": [], "undo": "Impossible once sent"}],
 "valid_until": "2030-01-17T12:00:00Z"}
```

- `basis` is the full digest recorded in the last release decision (`decisions[].basis`).
- The price is exact, with two decimals, in an ISO currency. Discounts, taxes and bundles that differ need their own field in the copy.
- Every listed artifact, text and asset goes to at least one destination, and nothing else goes to any. Only files are published: package a bundle.
- Order matters: put what is reversible first and what cannot be unsent last. `undo` says what is, and is not, reversible.
- `action` is `publish`, `update` (something published), `send` (a message that cannot be taken back) or `correct` ([below](#when-a-step-fails)).
- A destination is its `id`, its `target` (the exact address) and the store product ID: the same id at another address is another destination.
- `valid_until` bounds the approval: after it, nothing starts. Days, not months.

## Confirmations

The owner confirms by a fixed line, which `check` and `review` print. The tool compares the owner's **whole** statement with it (case and spacing aside) and interprets nothing.

| For | The whole statement |
|---|---|
| A release decision | `CONFIRM RELEASE 1.4.0 5be2c41d90aa` |
| A waiver | `CONFIRM WAIVE gate:win-installer 07d3be91c2f4 UNTIL 2027-01-31T00:00:00Z` |
| Publishing steps | `CONFIRM PUBLISH 9c03f1e2b7d4 AT store, website`; `UPDATE`, `SEND` or `CORRECT` where that is the step |
| A rollback step | `CONFIRM WITHDRAW 41aa07c3d9e2 AT store` or `CONFIRM RESTORE 41aa07c3d9e2 AT store` |

"I reviewed 9c03f1e2b7d4", "is 9c03f1e2b7d4 ready for the store?", "if the tests pass, CONFIRM ..." and "CONFIRM ... unless ..." are not confirmations. Destinations are separated by a comma
and a space, and may be fewer than printed; every one must have that action in the plan. So sending a newsletter is always confirmed apart from publishing a page.

**The code** is 12 hexadecimal digits of a digest of the plan file's bytes, the release's current state, every decision, every failed, partial, unknown, reconciled or withdrawn outcome, and
everything the review shows (waivers, issues, earlier failures). For a rollback also of the target's state, decisions and events. Show the owner the whole review before asking for the line.

A confirmation counts for the command it is given with. Afterwards it is history: a later step needs it again, from the session that heard it; another session asks. It is **expired** when the plan's validity
has passed, and **mismatched** when anything above changed. Standing authorizations are not counted: what they could cover is an owner decision that has not been made.

## One step at a time

1. Look at the destination (`--observed`): is it already there, from here or from another machine?
2. `authorize`. It checks everything again: the files on disk, the gates, the waivers' dates, the decision, the plan, the order. It records the start.
3. Do exactly that step, with the domain skill or the owner.
4. Look again: download what customers download and compare digests where possible. `outcome`.

A started destination is never started twice. All release records of a checkout share one lock: the check, and the record of the start, happen under it, so two sessions cannot both start
the same destination, two candidates cannot both start one product version, and an unresolved operation of any release at the same address (compared loosely: case and a final slash aside) refuses
the next one, rollbacks included.

## When a step fails

`outcome --result failed`, `partial` (something is public, not all of it, or not the right thing) or `unknown` (a timeout, a page that does not load). Everything else in the release, and other
releases at that address, are then refused: no retry, no next destination, no repair, no rollback.

1. Look at what is really there. `reconcile` records what was found, and may be repeated; every observation stays in the record.

   | `--found` | Meaning | Unblocks |
   |---|---|---|
   | `published`, `not-published`, `withdrawn` | Settled. Needs evidence: a saved page or listing, downloaded digests, a link | Yes, with a new confirmation |
   | `partial` | Looked, and part of it is public, or wrong | No |
   | `unverified` | The check is not complete | No |
   | `unknown` | Looked, and the final state could not be established | No |

2. Tell the owner what is public, what is not and what is not known, and the choices: leave it, wait, correct it, withdraw it.
3. **A correction is a separate plan:** one destination, found `partial`, with `"action": "correct"`, and the files, price and texts it should have. **Or a rollback plan** for it. `review` shows it; its code covers
   the observation; the owner's decision is its own confirmation (`CONFIRM CORRECT` or `CONFIRM WITHDRAW`). Anything else unresolved still refuses it. A partial withdrawal is recovered only by a
   rollback plan.
4. Record the outcome; reconcile until it is settled. The first plan may then continue with its next destination, confirmed again.

A start without an outcome (an interrupted session) is treated as unresolved. Reconcile it only when the session that started it is known to have ended: the tool cannot see an upload in progress.

## Changing something already published

A price, a text or an image at a published destination is a **new plan** with `"action": "update"`, its own code and its own approval. New artifact
bytes are a new candidate with its own label and product version: two different builds are never published as one version.

## Rollback and withdrawal

R3: confirmed every time, never by an earlier approval, and recorded as a confirmation that cannot be transferred.

```json
{"kind": "rollback-plan", "version": 1, "product": "synth-drive", "store_product_id": "<the store's stable ID>",
 "withdraws": {"path": "ops/releases/1.4.0-rc.2/release.json", "version_label": "1.4.0-rc.2", "candidate": "<sha256>"},
 "target": {"path": "ops/releases/1.3.2/release.json", "version_label": "1.3.2", "candidate": "<sha256>"},
 "destinations": [{"id": "store", "target": "https://store.example/l/synth-drive", "action": "restore"}],
 "reason": "Crash on load in one host", "compatibility": "Presets saved by 1.4.0 do not open in 1.3.2",
 "cannot_undo": ["Downloads already made", "License keys already issued"], "recovery": ["Tell the buyers of the last day"],
 "valid_until": "2030-01-12T12:00:00Z"}
```

`action` is `withdraw` (take it down; `target` may be null) or `restore` (put the target back). `review` refuses when:
- the withdrawn release is not the one named, or is not published (or partial) at that destination: the id, the address **and** the store product must be the recorded ones;
- another release was published at that address later, or left something unresolved there;
- the target is missing, is another candidate or product, is the withdrawn one, or **is ambiguous**: another record has its label, or was exposed under its version;
- the target is not qualified **now**: a changed or missing file, an expired waiver, a decision against it, an unreconciled destination;
- the target was never published at that destination, or its recorded address or store product is another;
- anything in the withdrawn release is unreconciled, the plan expired, or it does not say what cannot be undone and how to recover.

The confirmation's code covers the target as it is: if the target gets another result, issue, waiver, decision or event after the review, the owner is asked again, even when it still qualifies. The review reads
**local records**; what the store shows now is the separate observation of `--observed`.

"The previous version" is not a target. If no target qualifies, withdraw without one, or prepare a corrective release: usually the better choice, since
users who already updated keep the bad version until a higher one exists.

## Recovery

- **Keep every published candidate's bytes** (`workspace-housekeeping`): without them there is no rollback.
- After a withdrawal, the same candidate is never published again: a fix is a new candidate.
- A compromised signing identity, a leaked key or a legal demand is an owner matter first. Withdraw if asked; never revoke a credential from here.

## What the release workflows use

The workflows are not implemented here ([RFC 0002](https://github.com/shortwavlabs/agent-skills/tree/main/rfcs/0002-composable-workflows)). What they can rely on:

| Workflow | Uses |
|---|---|
| `/setup-signing` | Gates of kind `signing`, `notarization`, `installer`, with the facts they must record. No release record: it publishes nothing |
| `/check-signing` | The same gates on a rehearsal candidate: results without a decision, so nothing is publishable |
| `/prepare-release` | `manifest`, `open`, `result`, `issue`, `waive`, `decide`, the plan and `review`. It ends with the confirmations to ask for, and stops |
| `/publish-release` | `authorize`, `outcome`, `reconcile`, and nothing that is not in the approved plan. Resuming: `check` shows every destination's state |

## Limitations

- **The journal and the lock are per checkout.** Another clone, worktree or machine does not see an uncommitted start and shares no lock. Commit and push records (privately) as they change, and
  publish one product from one checkout. The lock coordinates this tool's commands, not other edits of the files. Addresses are compared as text: two addresses of one page are two destinations.
- **The speaker is not verified,** nor is who `--by` is. A fixed form keeps descriptions, questions and conditions from counting; it does not keep an agent from typing the line itself.
- **Destinations are not fetched.** Outcomes are what the agent saw.
- **Evidence behind links** is not re-checked; keep a file where it matters.
- Platforms: macOS and Linux. Windows has no tested file lock here.
- Not covered: staged rollouts, several stores' taxes and regions, automatic update feeds. Each destination is one step.
