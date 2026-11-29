# Publication, rollback, withdrawal and recovery

## Contents
- [From preparation to publication](#from-preparation-to-publication)
- [The plan](#the-plan)
- [The approval code](#the-approval-code)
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
| Authorized | `authorize`, per destination, with the owner's words | That one step, now, once |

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
- `valid_until` bounds the approval: after it, nothing starts. Days, not months.

## The approval code

`review` prints it: 12 hexadecimal digits of a digest of the plan file's bytes, the release's current state, every decision, and every failure,
unknown outcome, reconciliation and withdrawal so far. Show the owner the whole review (product, version, price, files, texts, images, destinations,
waivers, limitations) with the code, for example as the answer's label: "Publish 9c03f1e2b7d4 to store and website".

`authorize` needs words that contain the code and the destination's id, in the same command. They are history afterwards: a later step needs
them again, from the session that heard them; another session asks. An approval is **expired** when the plan's validity
has passed, and **mismatched** when anything above changed. Standing authorizations are not counted: what they could
cover is an owner decision that has not been made.

## One step at a time

1. Look at the destination (`--observed`): is it already there, from here or from another machine?
2. `authorize`. It checks everything again: the files on disk, the gates, the waivers' dates, the decision, the plan, the order. It records the start.
3. Do exactly that step, with the domain skill or the owner.
4. Look again: download what customers download and compare digests where possible. `outcome`.

A started destination is never started twice, even by two sessions at once: the start is recorded under a lock.

## When a step fails

`outcome --result failed`, or `unknown` (a timeout, a lost connection, a page that does not load). Everything else in the release is then refused:
no retry, no next destination, no rollback.

1. Look at what is really there, including half of it: a page without its files, files without the price.
2. `reconcile --found published|not-published|withdrawn`, with what was seen.
3. Tell the owner what is public, what is not, and the choices: continue, try again, withdraw, or leave it.
4. The code has changed, so the earlier words no longer match. Whatever the owner chooses is approved again.

A start without an outcome (an interrupted session) is treated as unknown.

## Changing something already published

A price, a text or an image at a published destination is a **new plan** with `"action": "update"`, its own code and its own approval. New artifact
bytes are a new candidate with its own label and product version: two different builds are never published as one version.

## Rollback and withdrawal

R3: confirmed every time, never by an earlier approval, and recorded as a confirmation that cannot be transferred.

```json
{"kind": "rollback-plan", "version": 1, "product": "synth-drive",
 "withdraws": {"path": "ops/releases/1.4.0-rc.2/release.json", "version_label": "1.4.0-rc.2", "candidate": "<sha256>"},
 "target": {"path": "ops/releases/1.3.2/release.json", "version_label": "1.3.2", "candidate": "<sha256>"},
 "destinations": [{"id": "store", "target": "https://store.example/l/synth-drive", "action": "restore"}],
 "reason": "Crash on load in one host", "compatibility": "Presets saved by 1.4.0 do not open in 1.3.2",
 "cannot_undo": ["Downloads already made", "License keys already issued"], "recovery": ["Tell the buyers of the last day"],
 "valid_until": "2030-01-12T12:00:00Z"}
```

`action` is `withdraw` (take it down; `target` may be null) or `restore` (put the target back). `review` refuses when:
- the withdrawn release is not the one named, or is not published at that destination, or at that address;
- the target is missing, is another candidate or product, is the withdrawn one, or **is ambiguous**: another record has its label, or was exposed under its version;
- the target is not qualified **now**: a changed or missing file, an expired waiver, a decision against it, an unreconciled destination;
- the target was never published at that destination;
- anything in the withdrawn release is unreconciled, the plan expired, or it does not say what cannot be undone and how to recover.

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
| `/prepare-release` | `manifest`, `open`, `result`, `issue`, `waive`, `decide`, the plan and `review`. It ends with a code, and stops |
| `/publish-release` | `authorize`, `outcome`, `reconcile`, and nothing that is not in the approved plan. Resuming: `check` shows every destination's state |

## Limitations

- **The journal is per checkout.** Another clone or machine does not see an uncommitted start. Commit and push records (privately) as they change.
- **Words are not verified,** nor is who `--by` is, and meaning is not understood: "publish 9c03f1e2b7d4 to store, unless..." matches. The agent must read them. A refusal of
  words containing "no" or "not" can be a false alarm: ask again.
- **Destinations are not fetched.** Outcomes are what the agent saw.
- **Evidence behind links** is not re-checked; keep a file where it matters.
- Platforms: macOS and Linux. Windows has no tested file lock here.
- Not covered: staged rollouts, several stores' taxes and regions, automatic update feeds. Each destination is one step.
