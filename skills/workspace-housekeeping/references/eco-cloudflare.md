# Cloudflare: Wrangler, Workers and Pages

Local data, build output, secrets and what reaches the network. A fact carries its source ([C1] to [C17], [below](#sources)); **[U]** is not verified, so nothing is prescribed from it. A documented default is not
this machine's setting. Creation and reuse: [lifecycle](lifecycle.md). Classes, approval and deletion: [policy](policy.md#6-deletion). **Nothing on this page authorizes a command,** and no account,
project or remote service is accessed for housekeeping.

## Discover

| What | Configured by | Documented default |
|---|---|---|
| Local binding data: KV, R2, D1, Durable Objects and others | `wrangler dev --persist-to DIR` (on **every** run and on every other command that touches it, with `--local`); Vite plugin `persistState`, where `false` means not kept [C1][C2] | `.wrangler/state` in the project, for both tools [C1] |
| Wrangler's and Miniflare's caches | `WRANGLER_CACHE_DIR`, `MINIFLARE_CACHE_DIR` [C3] | `node_modules/.cache/wrangler`, `node_modules/.mf` [C3] |
| Debug logs, command output | `WRANGLER_LOG_PATH`; `WRANGLER_OUTPUT_FILE_PATH`, `..._DIRECTORY` [C3] | Not read [U] |
| Redirected configuration | `.wrangler/deploy/config.json`, looked for **up the folder tree**; made by build tools [C4] | — |
| Build step | `[build]` `command`, `cwd`, `watch_dir`: runs in `wrangler dev` and `deploy` [C5] | None; Wrangler bundles with esbuild itself [C5] |
| Bundle written to disk | `--outdir` [C6] | Where Wrangler bundles otherwise: not read [U] |
| Pages build output | The project's build output directory [C7] | Often `dist` or `public` [C7] |
| Rust Workers | The documented example's `main` is `build/index.js` [C8] | See [eco-rust](eco-rust.md) |
| Secrets for local use | `.dev.vars`, `.env`, and one per environment (`.dev.vars.NAME`, `.env.NAME`) [C9] | Beside the Wrangler configuration [C9] |
| Login | `wrangler login`; `--use-keyring` [C10] | Plain text, typically `~/.config/.wrangler/config/default.toml`; `default.enc` with the key in the system keychain [C10] |

- The inventory reads **none** of Wrangler's configuration and no Cloudflare variable. It reports a first-level `.wrangler` by its name only, and `.dev.vars` and `.env` by existence. A custom persistence folder is unknown to it: look for
  `--persist-to` in the project's scripts and documents, and for `persistState` in the Vite configuration, **by reading**.
- **Do not run `wrangler` or `npx wrangler` to find out.** It may be fetched by `npx`, run the project's build command [C5], or use a login.

## What it is

| Found | Usually, by evidence |
|---|---|
| `.wrangler/state`, or the custom folder | **Persistent development data.** Databases, objects and Durable Object state of every local binding; may be shared by a team or moved between machines on purpose [C1][C11]. Nobody can regenerate what was entered by hand |
| `.wrangler/deploy/config.json` | A redirect a build made: `deploy`, `dev`, `versions upload`, `pages deploy` follow it [C4]. Not data, but it decides what is deployed |
| Anything else in `.wrangler` | Not documented on the pages read: **unknown** |
| `.dev.vars*`, `.env*`, `default.toml`, `default.enc` | **Secrets.** Never opened, copied, printed or listed beyond existence; documented as not to be committed [C9] |
| `dist`, `build`, a `--outdir` folder, Pages output | Build output; **a release artifact** once deployed or cited |
| Caches in `node_modules/.cache/wrangler`, `node_modules/.mf` | Caches, by their names and the page [C3] |

**`.wrangler` is never one entry.** Each subfolder is classified alone; the whole folder is never disposable.

## Reuse and isolation

- Wrangler and the Vite plugin use the same local data by default [C1]: two dev servers of one project share a database. Isolate with a persistence folder of its own, named in every command, and recorded.
- Local data belongs to the project that wrote it. It is not reused for another, and it is not a backup of remote data, or the reverse.
- **Local is not always local.** Bindings are simulated by default, and can be set to the **real remote resource** [C12]; the Vite plugin allows remote bindings unless told not to [C2]; `wrangler dev --remote` and `d1 execute` without `--local` use the remote service [C11]. Read the configuration before
  starting a server: a write may reach production data.
- `wrangler dev` creates local resources that persist; `wrangler deploy` can **create remote resources** for bindings without an ID, and writes the IDs back into the configuration file [C4].
- Node packages, Nuxt and Vite outputs: [eco-node](eco-node.md). Rust and WASM: [eco-rust](eco-rust.md).

## Who depends on it

- Local state: every developer or agent of the checkout, seeded tests, a running `wrangler dev` or Vite server (`development-coordination` before stopping one; `path_in_use.py` before anything else).
- The login: every project of the user. Never logged out for housekeeping: `wrangler logout` **invalidates the token** and deletes the stored credentials [C10].
- A deployed version: its users, and rollback. **Three different things:** *retention:* versions are kept for 30 days, and the 100 most recent and any deployed one beyond that [C13]; *eligibility:* a kept version cannot always be rolled back to, for example after a
  Durable Object class change, or when a resource it binds was deleted or modified [C16]; *data:* **a rollback changes no connected resource** [C16], so KV, R2, D1 and Durable Object data are neither kept nor restored by it. Keep the bytes, the source and the data separately
  (`release-governance`).

## Growth

- Local state grows with use and is not cleaned by a documented mechanism (pages read).
- Remote builds: 3,000 minutes a month on the free plan; 6,000 on paid ones, then charged; one concurrent build on free, six on paid; 20 minutes each; builds and logs kept 90 days [C14]. The build cache is purged 7 days after its last read, and limited to 10 GB per project [C15].
  Prices and limits change: `resource-budgeting` re-reads them before a run.
- Usage metrics are sent by default (`WRANGLER_SEND_METRICS`); error reports are asked about [C3]. The owner's settings.

## What removes it

| Command or action | Documented scope | Dry run | Also affects |
|---|---|---|---|
| Deleting `.wrangler/state` or a subfolder | Resets local data; recreated at the next run [C1]. "At any time" is a statement about the tool, not about the owner's data | — | Everyone's local data in that checkout |
| `DROP TABLE` and similar, as the D1 page suggests for an empty start [C11] | Data | — | **Without `--local`, `wrangler d1 execute` runs against the remote database** [C11]. The command reference lists `--local` and `--remote` and states no default [C17]: always name the target, never rely on one across versions |
| `wrangler deploy --dry-run --outdir DIR` | Writes the bundle, to review it [C6] | It **is** the dry run of `deploy`; not of any cleanup | `deploy` runs the project's build command [C5]; whether the dry run does: [U], assume so |
| `wrangler logout` | Credentials [C10] | None documented | Every project |
| Clearing the remote build cache | A dashboard action [C15]. Any other remote deletion: not read, not housekeeping | — | Owner only |
| `nuxt cleanup`, `vite build`, `cargo clean` | See [eco-node](eco-node.md#what-removes-it), [eco-rust](eco-rust.md#what-removes-it) | | Deployable output |

Local state is exported or copied, and the copy checked, before the owner decides. `wrangler d1 export NAME --local --output FILE` is documented for a local D1 database [C17]; for KV, R2 and Durable Objects nothing was read [U]: a copy of the folder while no server runs is the owner's call.

## Pitfalls

| Mistake | Correction |
|---|---|
| "`.wrangler` is in `.gitignore`, so it can go" | Ignored is not disposable; `state` is data |
| Reporting local data as gone | It may be in a `--persist-to` folder |
| Opening `.dev.vars` or `.env` to see which bindings exist | Never; names of required secrets can be in the Wrangler configuration (`secrets.required`) [C9] |
| Running a dev server "only locally" | Remote bindings [C12] |
| Deploying to see whether it builds | It can create resources [C4] and replaces what runs |
| A clean checkout that deploys something else | `.wrangler/deploy/config.json` redirects, from a parent folder too [C4] |
| Installing build tools because the build command does | Documented Rust commands install toolchains [C8] |

## Sources

All read 2026-11-29 from the published pages (developers.cloudflare.com, as Markdown or HTML). They state no Wrangler version, unless noted.

| Key | Page | Version |
|---|---|---|
| C1 | [Local data](https://developers.cloudflare.com/workers/local-development/local-data/) | not stated |
| C2 | [Vite plugin API](https://developers.cloudflare.com/workers/vite-plugin/reference/api/) | not stated |
| C3 | [System environment variables](https://developers.cloudflare.com/workers/wrangler/system-environment-variables/) | not stated |
| C4 | [Wrangler configuration](https://developers.cloudflare.com/workers/wrangler/configuration/) | not stated |
| C5, C6 | [Custom builds](https://developers.cloudflare.com/workers/wrangler/custom-builds/), [bundling](https://developers.cloudflare.com/workers/wrangler/bundling/) | not stated |
| C7 | [Pages build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/) | not stated |
| C8 | [workers-rs README](https://github.com/cloudflare/workers-rs/blob/main/README.md) | `main`; latest release 0.9.0 |
| C9 | [Secrets](https://developers.cloudflare.com/workers/configuration/secrets/), [environment variables](https://developers.cloudflare.com/workers/local-development/environment-variables/) | not stated |
| C10 | [General commands](https://developers.cloudflare.com/workers/wrangler/commands/general/) | not stated |
| C11 | [D1 local development](https://developers.cloudflare.com/d1/best-practices/local-development/) | persistence by default since Wrangler 3 |
| C12 | [Local development](https://developers.cloudflare.com/workers/local-development/) | not stated |
| C13 | [Versions and deployments](https://developers.cloudflare.com/workers/versions-and-deployments/) | not stated |
| C16, C17 | [Rollbacks](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/), [D1 commands](https://developers.cloudflare.com/workers/wrangler/commands/d1/) | not stated |
| C14, C15 | [Builds: limits and pricing](https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/), [build caching](https://developers.cloudflare.com/workers/ci-cd/builds/build-caching/) | not stated |

**Not verified, so no guidance:** other contents of `.wrangler` (temporary bundles, registries); default log locations; exporting local KV, R2 and Durable Object state; Pages limits and deployment retention; the Cloudflare Rust page; commands that delete remote
resources; which Wrangler release introduced each behaviour.
