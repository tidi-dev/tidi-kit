# Cloudflare project setup and deployment guide

A reusable guide for running any project on Cloudflare Workers. Follow it top to bottom for a new project,
and every project ends up with the same Cloudflare account setup, Wrangler configuration, CI/CD pipeline,
deploy flow and safety checks.

**This guide covers the Cloudflare side only.** The app stack can differ in every project: the framework,
language, ORM, test runner and linter. This guide doesn't prescribe any of them. Each project hides its stack
behind a small [script contract](#43-script-contract-packagejson): a few `package.json` scripts with fixed
names, which the CI/CD pipeline calls. That keeps the pipeline identical everywhere.

**This file is self-contained.** It doesn't depend on any repository or machine. Copy it into a new project
(or keep it anywhere) and follow it. Every Cloudflare-specific file is written out in full in
[Appendix A](#appendix-a-file-templates).

Dashboard menu names change from time to time. If a label doesn't match exactly, look for the nearest
equivalent. Items marked **(to verify)** haven't been tested in a real deployment; check them against the
official Cloudflare docs before relying on them.

**Using this file in a new project:**
1. Copy `SETUP.md` into the new repo's root.
2. Fill in the [placeholders](#2-placeholders).
3. Work through [the new-project checklist](#new-project).

## Who does each step

Every step is tagged:

| Tag | Meaning |
|---|---|
| **[Code]** | Files, config and local commands. Claude Code (or any developer) can do it with no dashboard or account access. |
| **[Me]** | Only the account owner can do it: dashboard clicks, logins, creating tokens, entering secrets, owning the domain, approving deploys. |
| **[Code, with my approval]** | A command that changes or reads something remote, such as creating a D1 database, any `wrangler … --remote`, setting a GitHub secret, pushing or merging. It can be scripted, but someone must say yes first. |

Rules that apply to every project:
- **Never push to `main`.** Every change goes on a branch, then a PR into `main`, and the merge deploys. The
  one exception is the first push to an empty repository ([section 10](#10-first-deploy)).
- **No AI attribution lines** in commits or PRs.
- **Never print or commit secrets:** API tokens, `.dev.vars` values, `wrangler secret` values.

---

## Contents

1. [Overview](#1-overview)
2. [Placeholders](#2-placeholders)
3. [Tools and Cloudflare packages](#3-tools-and-cloudflare-packages)
4. [Repository scaffolding](#4-repository-scaffolding-code)
5. [Cloudflare account and domain](#5-cloudflare-account-and-domain-me)
6. [Wrangler login and resource creation](#6-wrangler-login-and-resource-creation)
7. [API token for CI](#7-api-token-for-ci-me)
8. [GitHub repository setup](#8-github-repository-setup)
9. [CI/CD pipeline explained](#9-cicd-pipeline-explained)
10. [First deploy](#10-first-deploy)
11. [Cloudflare Access (optional)](#11-cloudflare-access-optional-module)
12. [Observability](#12-observability)
13. [Routine workflow](#13-routine-workflow)
14. [D1 migrations workflow](#14-d1-migrations-workflow)
15. [Verifying production](#15-verifying-production)
16. [Troubleshooting](#16-troubleshooting)
17. [Checklists](#17-checklists)
- [Appendix A: file templates](#appendix-a-file-templates)

---

## 1. Overview

### Architecture

```
Browser / phone
  → Cloudflare edge (TLS, your zone)
  → Cloudflare Access (optional: login wall, one-time PIN by email)
  → Worker (your app, built by its framework adapter or bundled by Wrangler)
      ├─ static assets (optional, served by the Workers assets layer)
      └─ server code
          → bindings: D1 (SQL), KV, R2, vars, secrets
```

### Deployment model

```
feature branch → pull request → GitHub Actions `ci` job
                                  (project tests → Cloudflare build → bundle-size check)
              → merge into main → `deploy` job:
                  config guard → build → remote D1 migrations (if D1) → deploy
```

Nothing is deployed from a laptop in routine work. The CI token in GitHub secrets is the only credential
that can deploy.

### Free-plan limits that shape decisions

| Limit (Workers Free) | What it means for a project |
|---|---|
| Worker size **3 MiB gzip** | Guarded in CI by `scripts/check-bundle-size.mjs`. Keep heavy libraries out of server code. |
| CPU time **about 10 ms per request** | No heavy per-request work and no polling. Error 1102 means the limit was hit. |
| **100,000 requests per day** | Plenty for personal and small-team apps. |
| D1: **5 GB** storage, **5 million rows read** and **100,000 rows written** per day | Index your queries; avoid full-table scans. |
| Zero Trust (Access): **50 seats** | One seat for each person who signs in, shared across every Access app on the account. |

For scale, a small Next.js app built with OpenNext came to about 1.5 MiB gzip and about 4 ms median CPU per
request. No paid service is needed.

---

## 2. Placeholders

Fill these in once for each project and use them everywhere below.

| Placeholder | Meaning | Example value |
|---|---|---|
| `<PROJECT_NAME>` | Repo and package name | `my-app` |
| `<WORKER_NAME>` | Worker name (`wrangler.jsonc` → `name`) | `my-app` |
| `<DOMAIN>` | Zone on Cloudflare | `example.com` |
| `<SUBDOMAIN>` | Host for this app | `app` |
| `<HOSTNAME>` | `<SUBDOMAIN>.<DOMAIN>` | `app.example.com` |
| `<D1_NAME>` | D1 database name (if D1) | `my-app` |
| `<D1_ID>` | D1 `database_id` (a UUID, not a secret) | from `wrangler d1 create` |
| `<D1_LOCATION>` | D1 location hint | `apac`, `weur`, `enam`, … |
| `<ACCOUNT_ID>` | Cloudflare Account ID (not a secret) | from `wrangler whoami` |
| `<TEAM_DOMAIN>` | Zero Trust team domain (if Access) | `https://<team>.cloudflareaccess.com` |
| `<ACCESS_APP_NAME>` | Access application name (if Access) | `My App` |
| `<ACCESS_AUD>` | Access application audience tag (if Access) | from the Access app's overview |
| `<GITHUB_REPO>` | `owner/repo` | `your-org/my-app` |

Also decide the optional modules: **D1**, **KV**, **R2**, **Access**, **runtime secrets**. Sections and
checklist items for modules the project doesn't use are skipped.

---

## 3. Tools and Cloudflare packages

### Tools on your machine **[Me]**

| Tool | Version | Why |
|---|---|---|
| Node.js | 22 or newer (`package.json` → `engines.node: ">=22"`) | Runtime for Wrangler, build tools and scripts |
| pnpm | **`pnpm@12.18.0`**, pinned in `package.json` → `packageManager` (latest as of 2026-11-08) | Package manager for every project. Run `corepack enable` once; pnpm then uses the pinned version, locally and in CI |
| GitHub CLI `gh` | latest | PRs, secrets, watching runs. Sign in with `gh auth login` |
| Git | any recent | |

When starting a new project, pin the newest pnpm (`npm view pnpm version`) and record the date.

### Cloudflare packages

| Package | Type | Known-good version (Nov 2026) | When |
|---|---|---|---|
| `wrangler` | devDependency | `^4.158.0` | **Always.** Cloudflare CLI: login, D1, deploy, types, the local `workerd` runtime |
| Framework adapter | dependency | depends on the framework | Only if the framework needs one to run on Workers ([section 4.2](#42-framework-adapter)). Next.js: `@opennextjs/cloudflare` `^1.20.16` |
| `@cloudflare/vitest-pool-workers` | devDependency | `^0.23.0` | Optional: tests that run inside `workerd` with real bindings such as an in-memory D1 ([Appendix A.4](#a4-optional-integration-tests-in-workerd)) |
| `jose` | dependency | `^6.2` | Only with Cloudflare Access: verifies the Access JWT ([Appendix A.5](#a5-access-jwt-check-only-with-access)) |

Install **[Code]**:

```sh
pnpm add -D wrangler
# then, only as needed:
pnpm add @opennextjs/cloudflare          # Next.js
pnpm add -D @cloudflare/vitest-pool-workers vitest
pnpm add jose                            # Access
```

Everything else (framework, ORM, test runner, linter) is the project's choice. Review every package before
adding it: every server-side dependency counts towards the 3 MiB limit.

**pnpm build-script approval (to verify for the pnpm version in use):** recent pnpm versions don't run
dependencies' install scripts until they are approved. If `pnpm install` warns about ignored build scripts
for `esbuild` or `workerd` (both needed by Wrangler), approve them with `pnpm approve-builds` and commit the
resulting config, so CI installs the same way.

---

## 4. Repository scaffolding **[Code]**

Create the app with its framework's normal tooling first, then add the Cloudflare files below.

If the scaffold (for example `create-hono` or `create-cloudflare`) writes its own `wrangler.jsonc` or
`wrangler.toml`, or its own `deploy` / `cf-typegen` / `dev` scripts, replace them with [section 4.1](#41-wranglerjsonc)
and the [script contract](#43-script-contract-packagejson). Keep a scaffold option such as `--minify` only by
adding it to the contract script itself.

### 4.1 `wrangler.jsonc`

```jsonc
{
  "$schema": "node_modules/wrangler/config-schema.json",
  "name": "<WORKER_NAME>",
  "main": "<ENTRY>",                          // see 4.2: the adapter's output, or your Worker's source file
  "compatibility_date": "YYYY-MM-DD",         // see 4.4
  "compatibility_flags": ["nodejs_compat"],   // required by OpenNext and by any code using Node built-ins
                                              // (node:crypto, Buffer, …); omit for pure Web-API Workers
  // Only if the app serves static files:
  "assets": {
    "directory": "<ASSETS_DIR>",
    "binding": "ASSETS"
  },
  // workers.dev and preview URLs would bypass Cloudflare Access and the custom domain.
  "workers_dev": false,
  "preview_urls": false,
  "routes": [{ "pattern": "<HOSTNAME>", "custom_domain": true }],
  // Non-secret config only. Secrets go in `wrangler secret put` (see 4.8).
  "vars": {
    "ACCESS_TEAM_DOMAIN": "<TEAM_DOMAIN>",    // only with Access
    "ACCESS_AUD": "<ACCESS_AUD>"              // only with Access
  },
  // Only with D1:
  "d1_databases": [
    {
      "binding": "DB",
      "database_name": "<D1_NAME>",
      "database_id": "<D1_ID>",               // the deploy guard fails until this is a real UUID
      "migrations_dir": "migrations"          // any path; keep it in git (see 14)
    }
  ],
  // Keep in sync with the dashboard (Workers → <WORKER_NAME> → Observability).
  "observability": {
    "logs": { "enabled": true, "invocation_logs": true },
    "traces": { "enabled": false }
  }
}
```

- **`workers_dev: false` and `preview_urls: false`:** every public URL then goes through your domain, and
  through Access when it's used. Leave them at `true` and the app is also reachable at
  `*.workers.dev`, which skips Access.
- **`custom_domain: true`:** Cloudflare creates the DNS record and certificate for `<HOSTNAME>` on the first
  deploy. Don't create the DNS record yourself.
- **KV and R2:** add `kv_namespaces` and `r2_buckets` the same way ([section 6.3](#63-other-resources-when-a-project-needs-them-code-with-my-approval-to-verify)).

### 4.2 Framework adapter

The adapter decides `main`, `assets.directory` and how server code reads bindings.

| Stack | `main` | `assets.directory` | Bindings in code | Extra files |
|---|---|---|---|---|
| **Plain Worker** (or Hono, itty-router, …) | your source entry, e.g. `src/index.ts` (Wrangler bundles it) | `public` if any | the `env` argument of `fetch(request, env, ctx)` | none |
| **Next.js** via `@opennextjs/cloudflare` | `.open-next/worker.js` | `.open-next/assets` | `getCloudflareContext().env` | `open-next.config.ts`, the dev hook in `next.config.ts` (below) |
| **Other frameworks** (Astro, React Router, SvelteKit, …) | per the framework's Cloudflare guide | per the guide | per the guide | **(to verify)** against the framework's current Cloudflare adapter docs |

**Next.js with OpenNext:**

`open-next.config.ts`:

```ts
import { defineCloudflareConfig } from "@opennextjs/cloudflare";

// No incremental cache binding: fine when every page is rendered per request. For ISR or a static cache,
// add the cache bindings OpenNext documents (KV or R2) (to verify for the version in use).
export default defineCloudflareConfig({});
```

At the end of `next.config.ts`, so `next dev` sees the `wrangler.jsonc` bindings and `.dev.vars`:

```ts
import { initOpenNextCloudflareForDev } from "@opennextjs/cloudflare";
// …nextConfig…
export default nextConfig;
void initOpenNextCloudflareForDev();
```

On Next 16 the build warns that `middleware` is deprecated in favour of `proxy`. Keep `middleware.ts` (edge
runtime): OpenNext's Node `proxy` support is experimental.

### 4.3 Script contract (`package.json`)

The CI/CD workflow calls only these script names. Each project maps them to its own stack.

| Script | Required | Plain Worker | Next.js + OpenNext |
|---|---|---|---|
| `test` | **always** | the project's tests (unit, lint, … whatever it runs in CI) | same |
| `build:cf` | **always** | `wrangler deploy --dry-run --outdir .wrangler/build` | `opennextjs-cloudflare build` |
| `deploy` | **always** | `wrangler deploy` | `opennextjs-cloudflare deploy` |
| `preview` | **always** | `wrangler dev` | `opennextjs-cloudflare preview` (after `build:cf`) |
| `cf-typegen` | **always** | `wrangler types` | `wrangler types --env-interface CloudflareEnv cloudflare-env.d.ts` |
| `db:migrate:local` | if D1 | `wrangler d1 migrations apply <D1_NAME> --local` | same |
| `db:migrate:remote` | if D1 | `wrangler d1 migrations apply <D1_NAME> --remote` | same |
| `test:int` | optional | `vitest run --config vitest.workers.config.ts` ([A.4](#a4-optional-integration-tests-in-workerd)) | same |

Also in `package.json`:

```json
{
  "private": true,
  "engines": { "node": ">=22" },
  "packageManager": "pnpm@12.18.0"
}
```

- Run the deploy script as `pnpm run deploy`. Plain `pnpm deploy` is a different, built-in pnpm command.
- `pnpm test` must exit 0 on a brand-new project too. If the test runner fails when it finds no tests, add one
  smoke test, or use the runner's "pass with no tests" option.

### 4.4 `compatibility_date`

Use the newest date the installed `workerd` supports. Wrangler bundles `workerd`, and its version contains the
date:

```sh
node -p "require('workerd/package.json').version"   # e.g. 1.20261103.1 → "2026-11-03"
# with pnpm's strict node_modules, if that fails:
ls node_modules/.pnpm | grep '^workerd@'
```

Bump it when you upgrade Wrangler. A date newer than the installed `workerd` gives "compatibility date … not
supported".

### 4.5 `.dev.vars.example` (committed) and `.dev.vars` (never committed)

`.dev.vars` holds local-only values that `wrangler dev`, `preview` and framework dev hooks read. Commit a
`.dev.vars.example` listing the names with placeholder values; never commit `.dev.vars`:

```sh
# Copy to .dev.vars (gitignored) for local dev only. Never set these in production.
SOME_LOCAL_FLAG=1
```

If the app has a dev-only switch (for example a fake identity that replaces Access on `localhost`), list its
names in `FORBIDDEN` in `scripts/assert-prod-config.mjs` ([A.1](#a1-scriptsassert-prod-configmjs)), so it can
never reach production config.

### 4.6 `.gitignore` entries

```gitignore
.env*
.dev.vars
.dev.vars.*
!.dev.vars.example
.wrangler/
.bundle-check/
.open-next/          # Next.js + OpenNext only
```

### 4.7 Generated binding types

`pnpm cf-typegen` writes the binding types from `wrangler.jsonc`:
- plain `wrangler types` (plain Worker column) writes **`worker-configuration.d.ts`** with an `Env` interface;
- the Next.js script writes **`cloudflare-env.d.ts`** with a `CloudflareEnv` interface.

"The generated types file" below means whichever one the project uses. **Commit the file**, because builds and type
checks in CI need it, and CI doesn't regenerate it. Run it again after every binding or var change. It holds
names and types only, never secret values. It also lists the variable *names* it finds in `.dev.vars`.

### 4.8 Static asset headers and runtime secrets

**`<ASSETS_DIR>/_headers`** sets headers for files the assets layer serves (Worker responses set their own
headers in code):

```
/<hashed-assets-path>/*
  Cache-Control: public, max-age=31536000, immutable
  X-Content-Type-Options: nosniff
```

For Next.js the hashed assets path is `/_next/static/*`. Only mark content-hashed files `immutable`.

**Runtime secrets.** Many projects have none: Access values, for example, are public and live in `vars`. If a
project needs one, for example a third-party API key:
- **Production [Me]:** run `pnpm wrangler secret put <NAME>`, which prompts for the value. Never put it in
  `wrangler.jsonc`.
- **Local:** add it to `.dev.vars`.
- **Code:** read it like a var, from the bindings (`env.<NAME>`).

### 4.9 Guard scripts

| File | What it does | Where it runs |
|---|---|---|
| `scripts/assert-prod-config.mjs` ([A.1](#a1-scriptsassert-prod-configmjs)) | Fails if any `FORBIDDEN` (dev-only) var is in `wrangler.jsonc` (top-level or any `env.*.vars`), or if a D1 `database_id` isn't a UUID. On success it prints `ok (no dev-only vars, D1 database_id set)`. | The deploy job, before the build |
| `scripts/check-bundle-size.mjs` ([A.2](#a2-scriptscheck-bundle-sizemjs)) | Runs `wrangler deploy --dry-run --outdir .bundle-check`, gzips what would be uploaded (source maps excluded) and fails above 3072 KiB. It prints `Worker bundle: N KiB gzip (limit 3072 KiB)`. Run it after `pnpm build:cf`. | The `ci` job, on every push and PR |

### 4.10 CI workflow

Create `.github/workflows/ci-cd.yml` from [Appendix A.3](#a3-githubworkflowsci-cdyml). It calls only the
script contract, so it doesn't change between stacks. Remove the `db:migrate:remote` step if the project has
no D1. It's explained in [section 9](#9-cicd-pipeline-explained).

**Verify [Code]:**

```sh
pnpm install
pnpm cf-typegen
pnpm test
pnpm build:cf
node scripts/check-bundle-size.mjs
node scripts/assert-prod-config.mjs   # fails until <D1_ID> is real (D1 projects); that's expected now
```

---

## 5. Cloudflare account and domain **[Me]**

1. **Sign up** at dash.cloudflare.com if you don't have an account. The Free plan is enough.
2. **Add the zone:** **Add a domain** → `<DOMAIN>` → Free plan. Change the domain's nameservers at your
   registrar to the two Cloudflare gives you. Wait until the zone shows **Active**.
3. **SSL/TLS settings:** select the zone → **SSL/TLS → Edge Certificates**:
   - **Always Use HTTPS:** On.
   - **Minimum TLS Version:** TLS 1.2.
   - **Automatic HTTPS Rewrites:** On.
   - The Universal SSL certificate for `<DOMAIN>` and `*.<DOMAIN>` is issued and renewed by Cloudflare
     automatically.
4. **Don't create a DNS record for `<SUBDOMAIN>`.** The Worker custom domain creates it on the first deploy.
   An existing record with that name makes the attach fail.

**Verify:** `dig NS <DOMAIN>` shows Cloudflare nameservers, and the zone overview says Active.

If the domain is already on Cloudflare (another project uses it), skip steps 1–2. Steps 3–4 still apply.

---

## 6. Wrangler login and resource creation

### 6.1 Sign in locally **[Me]**

```sh
pnpm wrangler login     # opens the browser; approve the OAuth request
pnpm wrangler whoami    # shows the account name and Account ID
```

- This OAuth session is only for one-off commands from your machine, such as creating resources or seeding
  data. CI never uses it: CI uses the API token from [section 7](#7-api-token-for-ci-me).
- The session expires. If a remote command fails with an authorization error (for example
  `code: 7403`), run `pnpm wrangler login` again.

### 6.2 Create the D1 database **[Code, with my approval]** (if D1)

```sh
pnpm wrangler d1 create <D1_NAME> --location <D1_LOCATION>
```

Copy the printed `database_id` into `wrangler.jsonc` → `d1_databases[0].database_id` **[Code]**. It isn't a
secret. If Wrangler offers to add the binding to the config itself, check that the result matches
[section 4.1](#41-wranglerjsonc).

Don't create tables by hand. The deploy job applies the migrations ([section 14](#14-d1-migrations-workflow)).

**Verify:** `node scripts/assert-prod-config.mjs` now prints `ok`. The D1 database also appears under
**Storage & Databases → D1**.

### 6.3 Other resources, when a project needs them **[Code, with my approval]** (to verify)

The pattern is the same as D1: create the resource with Wrangler, put its id or name in `wrangler.jsonc`, run
`pnpm cf-typegen`, and add the matching permission to the CI token.

```sh
pnpm wrangler kv namespace create <NAME>     # → add to "kv_namespaces": [{ "binding", "id" }]
pnpm wrangler r2 bucket create <NAME>        # → add to "r2_buckets": [{ "binding", "bucket_name" }]
```

- R2 must be enabled once in the dashboard first (**R2 → Purchase/Enable**; the free tier needs a payment
  method on file) **[Me]**.
- Matching token permissions: **Account → Workers KV Storage → Edit** and **Account → Workers R2 Storage →
  Edit**.

---

## 7. API token for CI **[Me]**

The only credential CI needs. Create **one token for each project**, so a token can be rolled or revoked
without affecting other projects.

**My Profile → API Tokens → Create Token → Create Custom Token.** Name it `<PROJECT_NAME> CI`.

| Scope | Permission | Level | Required | Why |
|---|---|---|---|---|
| Account | Workers Scripts | Edit | **Always** | Upload and deploy the Worker |
| Account | Account Settings | Read | **Always** | Wrangler reads account details |
| Account | Workers Observability | Edit | **Always** | Applies the `observability` settings in `wrangler.jsonc` on deploy |
| User | Memberships | Read | **Always** | Wrangler resolves the account |
| Zone (`<DOMAIN>` only) | Workers Routes | Edit | **Always** | Attach the custom domain |
| Zone (`<DOMAIN>` only) | Zone | Read | **Always** | Look up the zone |
| Zone (`<DOMAIN>` only) | DNS | Edit | **Always** | The custom-domain attach creates the `<SUBDOMAIN>` DNS record |
| Account | D1 | Edit | If D1 | `wrangler d1 migrations apply --remote` |
| Account | Workers KV Storage | Edit | If KV (to verify) | KV namespaces |
| Account | Workers R2 Storage | Edit | If R2 (to verify) | R2 buckets |
| Account | Workers Tail | Read | Optional | `wrangler tail` from CI or with this token |

Settings:
- **Account Resources:** include only your account.
- **Zone Resources:** **Specific zone → `<DOMAIN>`**.
- **Client IP Address Filtering:** leave it empty. GitHub-hosted runners have no fixed IPs.
- **TTL:** optional. If you set an end date, add a calendar reminder a week before it.
- **No Access or Zero Trust permissions.** Access is configured by hand in the dashboard.

The token is **shown once**. Copy it straight into the GitHub secret ([section 8](#8-github-repository-setup)).
There's no way to view it again; if you lose it, use **Roll** to get a new value.

**Verify:** the token page shows a test `curl` command. Run it in your own terminal (the token stays on your
machine); it should return `"status": "active"`.

### Changing permissions vs. rotating the value **[Me]**

| Situation | Do this | GitHub secret |
|---|---|---|
| A permission or the scope is wrong or missing | **Edit** the token and fix the permissions or resources. The value stays the same. | No change |
| The value is lost, expired, or might have leaked | **Roll** the token. The old value stops working at once. | Update it (below) |
| The token was deleted | Create a new one exactly per the table above | Update it (below) |

### Token rotation **[Me]**

Rotate at least every 6 months, before the TTL ends, or immediately if the token might have leaked (for
example, it was pasted into a chat or a log):
1. **My Profile → API Tokens → `<PROJECT_NAME> CI` → Roll.** If the token has a TTL, check its end date and
   extend or clear it.
2. `gh secret set CLOUDFLARE_API_TOKEN` and paste the new value at the prompt.
3. **[Code, with my approval]** Re-run the last workflow run on `main` (`gh run rerun <run-id> --failed`, or
   without `--failed` to re-run everything). This deploys, so it needs approval. Check that `deploy` passes.
4. Set the next calendar reminder.

---

## 8. GitHub repository setup

1. **Create the repository [Me]:** private, empty (no README, so the first push creates `main`).
2. **Add the secrets [Me]**, or **[Code, with my approval]** with `gh`, which prompts for the value so it
   stays out of shell history and never appears in output:

   ```sh
   gh secret set CLOUDFLARE_API_TOKEN  --repo <GITHUB_REPO>    # the token from section 7
   gh secret set CLOUDFLARE_ACCOUNT_ID --repo <GITHUB_REPO>    # the Account ID from `pnpm wrangler whoami`
   ```

   | Secret | Source | Used by |
   |---|---|---|
   | `CLOUDFLARE_API_TOKEN` | [Section 7](#7-api-token-for-ci-me) | `deploy` job: remote migrations and deploy |
   | `CLOUDFLARE_ACCOUNT_ID` | `wrangler whoami`, or the dashboard sidebar | Same steps |

   Keep each secret at **one level only**, the repository. An environment secret with the same name (under
   **Settings → Environments → production**) takes priority over the repository secret, so a rotated
   repository secret would have no effect.
3. **Production environment:** the `deploy` job uses `environment: production`. GitHub creates it on the
   first run, and repository secrets are visible to it. Optionally add protection rules there **[Me]**.
4. **Auto-delete merged branches [Code, with my approval]:**

   ```sh
   gh repo edit <GITHUB_REPO> --delete-branch-on-merge
   ```

5. **Branch protection:** not available for private repos on GitHub Free. "Never push to `main`" is then a
   team rule.
   - **Back it up with Claude Code deny rules [Me]:** add these to `.claude/settings.local.json` (this
     machine) or `~/.claude/settings.json` (all projects), **after** the first push (they would block it):

     ```
     Bash(git push origin main*)
     Bash(git push -u origin main*)
     Bash(git push origin HEAD:main*)
     Bash(git push * main)
     Bash(git push --force*)
     Bash(git push -f*)
     ```

   - **If the repo is on GitHub Pro or Team, or public [Me]:** go to **Settings → Rules → Rulesets → New
     branch ruleset** and target `main`. Turn on:
     - **Require a pull request before merging**;
     - **Require status checks to pass**, with the check `ci`;
     - **Block force pushes**.

**Verify:** `gh secret list --repo <GITHUB_REPO>` shows both names (not the values), and
`gh repo view <GITHUB_REPO> --json deleteBranchOnMerge` returns `true`.

---

## 9. CI/CD pipeline explained

File: `.github/workflows/ci-cd.yml` ([Appendix A.3](#a3-githubworkflowsci-cdyml)).

```yaml
on:
  push:
  pull_request:

concurrency:
  group: ci-cd-${{ github.ref }}
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}

permissions:
  contents: read

env:
  WRANGLER_SEND_METRICS: "false"
```

| Setting | Why |
|---|---|
| `on: push` and `pull_request` | `ci` runs for every branch push and every PR. |
| `concurrency` | A newer push to a feature branch cancels the older run. Runs on `main` are **never cancelled**: a newer push waits, so a remote migration or deploy is never cut off halfway. |
| `permissions: contents: read` | The workflow token can only read the repo. |
| `WRANGLER_SEND_METRICS: false` | No Wrangler telemetry from CI. |

### Job `ci` (every push and PR)

| Step | Why |
|---|---|
| `actions/checkout` with `persist-credentials: false` | Later steps can't push with the workflow token. |
| `pnpm/action-setup`, then `actions/setup-node` (Node 22, pnpm cache) | Same toolchain as local. pnpm's version comes from `packageManager`. |
| `pnpm install --frozen-lockfile` | Fails if `pnpm-lock.yaml` is out of date: CI installs exactly what was reviewed. |
| `pnpm test` | The project's own checks, whatever its stack ([script contract](#43-script-contract-packagejson)). |
| `pnpm test:int` (optional) | Tests inside `workerd` with an in-memory D1. No Cloudflare credentials. Add the step only if the project has them. |
| `pnpm build:cf` | Proves the Worker builds. |
| `node scripts/check-bundle-size.mjs` | Free-plan guard: catches a Worker over 3 MiB gzip **before** merge, not as a failed deploy afterwards. |

Anything slow or flaky (browser tests, for example) runs locally before the PR ([section 13](#13-routine-workflow))
rather than blocking every merge.

### Job `deploy` (push to `main` only, after `ci` passes)

```yaml
deploy:
  needs: [ci]
  if: github.event_name == 'push' && github.ref == 'refs/heads/main'
  environment: production
```

| Step | Why |
|---|---|
| Fresh checkout and install | A clean build from the merged commit. It has no `.dev.vars`, so dev-only values can't reach production. |
| `node scripts/assert-prod-config.mjs` | Stops the deploy if dev-only vars are in `wrangler.jsonc`, or if the D1 id is a placeholder. |
| `pnpm build:cf` | Builds the Worker. With OpenNext, this output is what ships; a plain Worker is re-bundled from source by `wrangler deploy`, so here it's a final check. |
| `pnpm db:migrate:remote` (with the secrets; only with D1) | Applies new migrations **before** the new code goes live, so new code never runs against an old schema. Migrations must be additive ([section 14](#14-d1-migrations-workflow)). |
| `pnpm run deploy` (with the secrets) | Uploads the Worker and assets, and attaches routes and the custom domain. |

The secrets are passed **only to the steps that talk to Cloudflare**, never to install or build, so a
compromised dependency's install script can't read them.

**Timing (measured on a real deployment):** about 3m45s from merge to live.

---

## 10. First deploy

Before it, check:
- `wrangler.jsonc` has the real `<D1_ID>` (D1 projects);
- the Access vars are set (Access projects);
- `node scripts/assert-prod-config.mjs` prints `ok`;
- both GitHub secrets exist;
- the generated types file ([section 4.7](#47-generated-binding-types)) and `pnpm-lock.yaml` are committed.

The first push is the **only** push to `main`, because there's nothing to open a PR against yet.
**[Code, with my approval]**:

```sh
git push -u origin main     # once, on an empty repository only
gh run watch
```

What happens:
1. `ci` runs, then `deploy`.
2. `deploy` → `assert-prod-config` → build → `db:migrate:remote` (creates the tables) → deploy.
3. On the first deploy, Wrangler attaches `<HOSTNAME>` as a custom domain. This creates the DNS record and
   the edge certificate.

Expected log lines in the `deploy` job:
- migrations: a table of the applied `….sql` files with ✅, or `✅ No migrations to apply!`;
- `Deployed <WORKER_NAME> triggers`, with `<HOSTNAME> (custom domain)` as the only trigger;
- `Current Version ID: <uuid>`. Keep it: it's the version to roll back to later.

From now on, every change goes through a branch and a PR. Add the Claude Code deny rules now
([section 8](#8-github-repository-setup), step 5).

**Seeding data:** if the app needs a first record, such as an admin account, run a one-off script from your
machine against `--remote` **[Code, with my approval]**. It uses your `wrangler login` session, not the CI
token. Run it with `pnpm -s`, which stops pnpm echoing the command line, and so any email or name in it.

---

## 11. Cloudflare Access (optional module)

Use Access when an app should only be reachable by known people. It gives one-time PIN email login with no
passwords to store. Everything here is **[Me]** in the **Zero Trust** dashboard, except the
`wrangler.jsonc` edit and the JWT code **[Code]**.

### 11.1 Team and login method **[Me]**

1. Open **Zero Trust** from the dashboard sidebar. On first use, choose a team name and the Free plan. The
   team domain becomes `https://<team>.cloudflareaccess.com` = `<TEAM_DOMAIN>`, shared by every project on
   the account.
2. **Settings → Authentication → Login methods → Add new → One-time PIN.** No configuration is needed.

### 11.2 The application **[Me]**

1. **Access → Applications → Add an application → Self-hosted.**
2. Name: `<ACCESS_APP_NAME>`. Public hostname: subdomain `<SUBDOMAIN>`, domain `<DOMAIN>`, no path.
3. **Session duration:** **1 month** is a good default, so installed home-screen apps don't keep asking for
   codes.
4. **Login methods:** One-time PIN. Turn on **Instant Auth** if it's the only method.
5. **Policy:** Action **Allow**, Include → Selector **Emails**, then list each allowed address. Only these
   emails can get a code.
6. Save, then copy the **Application Audience (AUD) Tag** from the application's overview.

### 11.3 Wire it into the Worker **[Code]**

`wrangler.jsonc` → `vars`:

```jsonc
"ACCESS_TEAM_DOMAIN": "<TEAM_DOMAIN>",
"ACCESS_AUD": "<ACCESS_AUD>"
```

Neither value is secret, because the JWT is verified with Cloudflare's public keys. Verify the JWT on
**every** request in the Worker; don't just trust that Access is in front. The full helper is in
[Appendix A.5](#a5-access-jwt-check-only-with-access):
- **Token:** read it from the `cf-access-jwt-assertion` request header.
- **Keys:** `createRemoteJWKSet(new URL(`${teamDomain}/cdn-cgi/access/certs`))` (from `jose`).
- **Checks:** `jwtVerify(token, keys, { issuer: teamDomain, audience: aud, algorithms: ["RS256"] })`.
- **Email:** take it from the verified payload.

If the Access application is deleted and recreated, **the AUD tag changes**. Update `ACCESS_AUD`, or every
request is rejected.

### 11.4 Access Bypass for public files **[Me]**

Browsers fetch some files **without cookies**. The web app manifest is the main case, and iOS also fetches
icons. Access answers those requests with a redirect to its login page, so a home-screen install loses its
name and icon. Add a second, more specific application for these files:

1. **Access → Applications → Add an application → Self-hosted.** Name: `<ACCESS_APP_NAME> public files`.
2. Add one public hostname per path, all on `<SUBDOMAIN>.<DOMAIN>`. For a typical web app:
   - `manifest.webmanifest`
   - `icons/*`
   - `apple-touch-icon.png`
   - `favicon.ico`
3. **Policy:** Action **Bypass**, Include → **Everyone**.

Access applies the most specific path, so only these paths skip login. Never bypass anything that returns
user data.

### 11.5 Seats **[Me]**

50 free seats are shared across all Access apps on the account. A seat is used by anyone who signs in. To free
one: **My Team → Users → select the user → Update status → Remove users**.

**Verify:** run the `curl` checks in [section 15](#15-verifying-production). `/` should return 302 to
`<TEAM_DOMAIN>`, and the bypass paths should return 200.

---

## 12. Observability

1. **Dashboard [Me]:** **Workers & Pages → `<WORKER_NAME>` → Observability.** Turn on Workers Logs and
   invocation logs; leave traces off unless needed.
2. **Mirror it in `wrangler.jsonc` [Code]**, so a deploy doesn't flip the dashboard setting back:

   ```jsonc
   "observability": {
     "logs": { "enabled": true, "invocation_logs": true },
     "traces": { "enabled": false }
   }
   ```

   The CI token's **Workers Observability Edit** permission ([section 7](#7-api-token-for-ci-me)) lets the
   deploy apply this block.
3. **Log hygiene [Code]:** log ids and error names, never emails, tokens or request bodies. Cloudflare
   already redacts the `cf-access-jwt-assertion`, `cf-access-authenticated-user-email` and `cookie` headers
   in invocation logs.
4. **Live tail, optional [Me]:** `pnpm wrangler tail <WORKER_NAME>`.

---

## 13. Routine workflow

1. **Branch from the latest `main` [Code]:**

   ```sh
   git fetch origin
   git switch -c <type>/<short-name> --no-track origin/main   # e.g. feat/…, fix/…, docs/…, chore/…
   ```

   `--no-track` stops a plain `git push` from targeting `main`.
2. **Run the local checks [Code]:**
   - the project's own checks that CI doesn't run (lint, type check, browser tests, …);
   - `pnpm test`;
   - `pnpm build:cf && node scripts/check-bundle-size.mjs` when adding dependencies;
   - `pnpm cf-typegen` after any `wrangler.jsonc` change, and commit the result.
3. **Commit [Code]:** a conventional, lowercase subject (`feat: …`, `fix: …`), with no AI attribution lines.
4. **Push the branch and open a PR [Code, with my approval]:**

   ```sh
   git push -u origin <type>/<short-name>
   gh pr create --base main --title "…" --body "…"
   ```

5. **Wait for green CI [Code]:** `gh pr checks <n> --watch`.
6. **Merge [Me]**, or **[Code, with my approval]** with `gh pr merge <n> --merge`. **The merge deploys.**
7. **Watch the deploy [Code]:** `gh run watch`, then the checks in [section 15](#15-verifying-production).

**Rolling back [Me]:** **Workers & Pages → `<WORKER_NAME>` → Deployments**, pick the previous version, then
**Rollback** (or `pnpm wrangler rollback`). This **doesn't undo D1 migrations**. For data, D1 Time Travel can
restore a point in time within the last 7 days on the Free plan:

```sh
pnpm wrangler d1 time-travel restore <D1_NAME> --timestamp <ISO time>
```

Restoring overwrites everything written since that time.

---

## 14. D1 migrations workflow

Migrations are plain `.sql` files in the `migrations_dir` from `wrangler.jsonc`, applied in filename order.
Wrangler records which ones have run, so each runs once.

1. **Write the migration [Code]**, either way:
   - by hand: `pnpm wrangler d1 migrations create <D1_NAME> <short_name>` creates the next numbered file;
   - from an ORM's schema (Drizzle, Prisma, …): generate SQL into the same `migrations_dir` with that tool.
2. **Review the SQL [Code]:** it must be **additive**, for example `ALTER TABLE … ADD column` or
   `CREATE TABLE` / `INDEX`. If a tool proposes a table rebuild (copy, drop, rename), stop and plan it with me.
3. **Apply locally [Code]:** `pnpm db:migrate:local` (uses `.wrangler/state`).
4. **Merge the PR [Me].** The deploy job applies the migration remotely **before** deploying the code.
5. **Verify [Code, with my approval]:** run `pnpm wrangler d1 migrations list <D1_NAME> --remote`; it
   should show nothing pending. The deploy log also lists the applied file with ✅.

Rules:
- **Keep the folder in git**, even when empty (add a `.gitkeep`). Tested: an empty folder gives
  `✅ No migrations to apply!`; a missing folder fails with "No migrations present".
- Never edit a migration that's already applied; add a new one.
- Never run destructive SQL (drop, rename, rebuild) without a written plan and a Time Travel restore point.
- New columns must be nullable or have a default, so code that's running while the deploy happens keeps
  working.
- Production migrations are applied only by CI, never from a laptop.

---

## 15. Verifying production

**[Code]**, except where marked:

```sh
gh run list --limit 1                                        # ci and deploy: success
curl -sI https://<HOSTNAME>/                                 # with Access: 302 → <TEAM_DOMAIN>/cdn-cgi/access/login/…
                                                             # without Access: the app's normal response (e.g. 200)
curl -sI http://<HOSTNAME>/                                  # 301 → https://<HOSTNAME>/
curl -sI https://<HOSTNAME>/manifest.webmanifest             # web app only: 200 (with Access, needs the bypass)
curl -sI https://<HOSTNAME>/<a hashed asset>                 # static assets only: Cache-Control: … immutable
openssl s_client -connect <HOSTNAME>:443 -tls1_1 </dev/null  # fails (minimum TLS 1.2)
openssl s_client -connect <HOSTNAME>:443 -tls1_2 </dev/null  # connects
pnpm wrangler d1 migrations list <D1_NAME> --remote          # [Code, with my approval] nothing pending
```

Also check the security headers the app is meant to send (for example `Strict-Transport-Security`,
`X-Content-Type-Options`). Behind Access, check them on a signed-in request.

In the browser **[Me]**: sign in (with Access), use the main flow once, and check a health route if the app
has one (for example `/api/health` returning `{"ok":true}` after a `SELECT 1` on D1).

In the dashboard **[Me]**, under **Workers & Pages → `<WORKER_NAME>`**:
- **Metrics:** no errors (in particular no 1102), and median CPU time well under 10 ms. A cold start of a
  few hundred ms wall time is normal.
- **Settings → Domains & Routes:** only `<HOSTNAME>`; workers.dev and preview URLs are disabled.
- **Logs:** no unexpected errors.

---

## 16. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| **`Authentication error [code: 10000]`** in CI | Cloudflare rejected the token. Check, in order: **(1)** the token's status and expiry (**My Profile → API Tokens**); **(2)** its permissions and resources against the [section 7 table](#7-api-token-for-ci-me); **(3)** that **Account Resources** includes the account in `CLOUDFLARE_ACCOUNT_ID`; **(4)** that IP filtering is empty; **(5)** that no `production` environment secret overrides the repository secret. Fix a permission or scope with **Edit** (the value doesn't change). Fix an expired, lost or leaked value with **Roll**, then update the secret ([Token rotation](#token-rotation-me)). |
| **"In a non-interactive environment, it's necessary to set a CLOUDFLARE_API_TOKEN"** in CI | The secret didn't reach the step: a wrong secret name, or the `env:` block is missing on that step. Compare with [A.3](#a3-githubworkflowsci-cdyml). |
| **`code: 7403`** "account is not valid or is not authorized" on a local remote command | The local `wrangler login` session expired or lacks the scope. Run `pnpm wrangler login` again. CI is unaffected. |
| **The custom domain fails to attach** on deploy | The token lacks Zone DNS Edit or Workers Routes Edit for `<DOMAIN>`, or a manual `<SUBDOMAIN>` DNS record already exists. Fix the token (Edit) or delete the record, then re-run the job. |
| **The bundle check fails (> 3072 KiB)**, or Wrangler says the script is too large | A new dependency or a large server import. See what `pnpm build:cf` pulled in, and keep heavy libraries out of server code. |
| **Error 1102** (Worker exceeded resource limits) | CPU time went over the Free limit. Find the path in Metrics and remove heavy per-request work. A single cold start is fine. |
| **"No migrations present"** in the deploy | The `migrations_dir` folder isn't in git. Commit it with a `.gitkeep`. |
| **The manifest or icons redirect to the Access login** (302), so the home-screen icon or name is wrong | The Access Bypass app ([section 11.4](#114-access-bypass-for-public-files-me)) is missing or a path has a typo. After fixing it, re-add the app to the home screen; iOS caches it. |
| **Every request is rejected** after changing Access | The Access app was recreated, so its AUD tag changed. Update `ACCESS_AUD` and deploy. |
| **No login code arrives** | The email isn't on the Access Allow policy, or the code went to spam. |
| **`assert-prod-config` fails** | Dev-only vars got into `wrangler.jsonc`, or `database_id` isn't a UUID. |
| **`compatibility date … not supported`** | The installed workerd is older than `compatibility_date`. See [section 4.4](#44-compatibility_date). |
| **Type errors in CI about bindings** (`D1Database`, `Env`, `CloudflareEnv`, …) | The generated types file ([section 4.7](#47-generated-binding-types)) is missing or stale. Run `pnpm cf-typegen` and commit it. |
| **`pnpm deploy` does something odd** | That's pnpm's built-in command. Use `pnpm run deploy`. |
| **A deploy was skipped** after a merge | `ci` failed on the merge commit, and `deploy` needs it. Fix it on a new branch and PR. Production keeps the previous version. |

---

## 17. Checklists

### New project

Skip items for modules the project doesn't use.

| # | Step | Who |
|---|---|---|
| 1 | Fill in the [placeholders](#2-placeholders) and choose the modules (D1, KV, R2, Access, runtime secrets) | Me |
| 2 | Node 22+, `corepack enable`, `gh auth login` | Me |
| 3 | Create the app with its framework's tooling; `git init` | Code |
| 4 | `packageManager: pnpm@<latest>`; install `wrangler` and the adapter ([section 3](#3-tools-and-cloudflare-packages)) | Code |
| 5 | Add `wrangler.jsonc`, adapter files, the script contract, `compatibility_date`, `.dev.vars.example`, `.gitignore`, `_headers` (static assets only), guard scripts, the CI workflow; a `migrations/.gitkeep` (D1) ([section 4](#4-repository-scaffolding-code)) | Code |
| 6 | `pnpm cf-typegen`, `pnpm test`, `pnpm build:cf` and the bundle check pass locally | Code |
| 7 | Zone active; SSL/TLS: Always HTTPS, TLS 1.2, HTTPS Rewrites; no manual `<SUBDOMAIN>` record | Me |
| 8 | `pnpm wrangler login`, then `whoami` | Me |
| 9 | `wrangler d1 create` (D1) / KV / R2, and the ids copied into `wrangler.jsonc` | Code, with my approval |
| 10 | Access: team, One-time PIN, app, Allow policy (Emails), AUD tag into `vars`, Bypass app for public files | Me (vars: Code) |
| 11 | CI API token per the [permissions table](#7-api-token-for-ci-me), scoped to one account and one zone | Me |
| 12 | Private GitHub repo; `git remote add origin …`; secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` (repository level only) | Me (or Code, with my approval, via `gh`) |
| 13 | `gh repo edit --delete-branch-on-merge` | Code, with my approval |
| 14 | `node scripts/assert-prod-config.mjs` prints `ok`; the generated types file and `pnpm-lock.yaml` committed | Code |
| 15 | First push to `main` (the only one ever), then `gh run watch` | Code, with my approval |
| 16 | Claude Code deny rules for pushing to `main` | Me |
| 17 | Seed the first data, if needed (`--remote` script) | Code, with my approval |
| 18 | Observability on in the dashboard, mirrored in `wrangler.jsonc` | Me + Code |
| 19 | Production checks ([section 15](#15-verifying-production)) | Code + Me |
| 20 | Calendar reminder for token rotation | Me |

### Before every deploy (every PR)

| # | Step | Who |
|---|---|---|
| 1 | Branch from the latest `origin/main` with `--no-track` | Code |
| 2 | The project's local checks pass, plus `pnpm test` | Code |
| 3 | Bundle check after adding dependencies | Code |
| 4 | `pnpm cf-typegen` after `wrangler.jsonc` changes, committed | Code |
| 5 | Migrations are additive and reviewed; `pnpm db:migrate:local` works (D1) | Code |
| 6 | No secrets or dev-only vars in committed files; no AI attribution in commits | Code |
| 7 | Push the branch and open a PR | Code, with my approval |
| 8 | CI green on the PR | Code |
| 9 | Merge (this deploys) | Me, or Code with my approval |
| 10 | Deploy job green; check the migrations ✅ and the `Current Version ID` in the log | Code |
| 11 | Quick production check (`curl`, a sign-in, Metrics) | Code + Me |

---

## Appendix A: file templates

Complete files, ready to paste into a new project. None of them contain project-specific names; adjust the
marked lines only.

### A.1 `scripts/assert-prod-config.mjs`

Deploy guard: fails if dev-only vars or a placeholder D1 id would reach production. Set `FORBIDDEN` to the
project's own dev-only var names (an empty list is fine).

```js
#!/usr/bin/env node
// Fails the deploy if dev-only vars or a placeholder D1 id reach production wrangler config.
// Usage: node scripts/assert-prod-config.mjs [path/to/wrangler.jsonc]
import { readFileSync, realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";

// Adapt: the project's dev-only var names (they belong in .dev.vars only).
const FORBIDDEN = ["DEV_AUTH", "DEV_AUTH_EMAIL"];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Removes // and block comments plus trailing commas, leaving string contents intact.
 * @param {string} text
 * @returns {string}
 */
function stripJsonc(text) {
  let out = "";
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    const next = text[i + 1];
    if (ch === '"') {
      let j = i + 1;
      while (j < text.length && text[j] !== '"') j += text[j] === "\\" ? 2 : 1;
      out += text.slice(i, j + 1);
      i = j + 1;
    } else if (ch === "/" && next === "/") {
      while (i < text.length && text[i] !== "\n") i++;
    } else if (ch === "/" && next === "*") {
      const end = text.indexOf("*/", i + 2);
      if (end === -1) throw new SyntaxError("Unterminated block comment");
      out += " ";
      i = end + 2;
    } else {
      out += ch;
      i++;
    }
  }
  return removeTrailingCommas(out);
}

/**
 * @param {string} text comment-free JSONC
 * @returns {string}
 */
function removeTrailingCommas(text) {
  let out = "";
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === '"') {
      let j = i + 1;
      while (j < text.length && text[j] !== '"') j += text[j] === "\\" ? 2 : 1;
      out += text.slice(i, j + 1);
      i = j + 1;
      continue;
    }
    if (ch === ",") {
      let j = i + 1;
      while (j < text.length && /\s/.test(text[j] ?? "")) j++;
      if (text[j] === "}" || text[j] === "]") {
        i++;
        continue;
      }
    }
    out += ch;
    i++;
  }
  return out;
}

/**
 * @param {unknown} vars
 * @returns {string[]}
 */
function forbiddenIn(vars) {
  if (!vars || typeof vars !== "object") return [];
  return Object.keys(vars).filter((name) => FORBIDDEN.includes(name));
}

/**
 * Names of dev-only vars present in top-level `vars` or any `env.*.vars`.
 * @param {string} wranglerJsoncText
 * @returns {string[]}
 */
export function findForbiddenProdVars(wranglerJsoncText) {
  const config = JSON.parse(stripJsonc(wranglerJsoncText));
  const found = new Set(forbiddenIn(config?.vars));
  const envs = config?.env && typeof config.env === "object" ? Object.values(config.env) : [];
  for (const env of envs) {
    for (const name of forbiddenIn(env?.vars)) found.add(name);
  }
  return FORBIDDEN.filter((name) => found.has(name));
}

/**
 * D1 bindings whose database_id is missing or not a UUID (e.g. a `<…>` placeholder).
 * @param {unknown} config parsed wrangler config
 * @returns {string[]}
 */
function badDatabaseIds(config) {
  const dbs = Array.isArray(config?.d1_databases) ? config.d1_databases : [];
  return dbs
    .map((db, i) => ({ db, i }))
    .filter(({ db }) => typeof db?.database_id !== "string" || !UUID.test(db.database_id))
    .map(({ db, i }) => `d1_databases[${i}] (${db?.binding ?? "no binding"}): database_id is missing or not a UUID`);
}

/**
 * Every production-config problem, one message each; empty when deployable.
 * @param {string} wranglerJsoncText
 * @returns {string[]}
 */
export function findConfigProblems(wranglerJsoncText) {
  const problems = [];
  const forbidden = findForbiddenProdVars(wranglerJsoncText);
  if (forbidden.length > 0) problems.push(`contains dev-only vars: ${forbidden.join(", ")}`);
  problems.push(...badDatabaseIds(JSON.parse(stripJsonc(wranglerJsoncText))));
  return problems;
}

// Compare real paths: Node realpaths import.meta.url but not argv[1], so symlinked paths must not skip the guard.
const isCli =
  process.argv[1] !== undefined &&
  realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));

if (isCli) {
  const path = process.argv[2] ?? fileURLToPath(new URL("../wrangler.jsonc", import.meta.url));
  const problems = findConfigProblems(readFileSync(path, "utf8"));
  if (problems.length > 0) {
    for (const problem of problems) console.error(`${path}: ${problem}`);
    process.exit(1);
  }
  console.log(`${path}: ok (no dev-only vars, D1 database_id set)`);
}
```

### A.2 `scripts/check-bundle-size.mjs`

Free-plan guard: fails if the gzipped Worker is over 3 MiB. Run it after `pnpm build:cf`. It works for any
stack, because it measures what `wrangler deploy` would upload.

```js
#!/usr/bin/env node
// Free-plan guard: the gzipped Worker bundle must stay within 3 MiB. Run after `pnpm build:cf`.
import { spawnSync } from "node:child_process";
import { readFileSync, readdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const LIMIT_KIB = 3072;
const root = fileURLToPath(new URL("..", import.meta.url));
const outdir = join(root, ".bundle-check");

rmSync(outdir, { recursive: true, force: true });
const result = spawnSync(
  "pnpm",
  ["exec", "wrangler", "deploy", "--dry-run", "--outdir", ".bundle-check"],
  { cwd: root, stdio: "inherit", env: { ...process.env, WRANGLER_SEND_METRICS: "false" } },
);
if (result.error) throw result.error;
if (result.status !== 0) {
  console.error(`wrangler deploy --dry-run failed (exit ${result.status})`);
  process.exit(1);
}

let totalBytes = 0;
for (const entry of readdirSync(outdir, { recursive: true, withFileTypes: true })) {
  // Source maps and wrangler's README are written by --outdir but not uploaded (upload_source_maps is off).
  if (!entry.isFile() || entry.name.endsWith(".map") || entry.name === "README.md") continue;
  totalBytes += gzipSync(readFileSync(join(entry.parentPath, entry.name))).length;
}

const kib = Math.ceil(totalBytes / 1024);
console.log(`Worker bundle: ${kib} KiB gzip (limit ${LIMIT_KIB} KiB)`);
if (kib > LIMIT_KIB) process.exit(1);
```

### A.3 `.github/workflows/ci-cd.yml`

Calls only the [script contract](#43-script-contract-packagejson). Delete the `db:migrate:remote` step if
the project has no D1; uncomment `test:int` if it has workerd integration tests.

```yaml
name: ci-cd

on:
  push:
  pull_request:

concurrency:
  group: ci-cd-${{ github.ref }}
  # Never cancel a running production migration/deploy on main.
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}

permissions:
  contents: read

env:
  WRANGLER_SEND_METRICS: "false"

jobs:
  ci:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: pnpm/action-setup@v6
      - uses: actions/setup-node@v7
        with:
          node-version: 22
          cache: pnpm
      - run: pnpm install --frozen-lockfile
      # The project's own checks; slow or flaky ones (browser tests) run locally before the PR.
      - run: pnpm test
      # - run: pnpm test:int   # workerd integration tests (Appendix A.4), if the project has them
      # Free-plan guard: the gzipped Worker must stay within 3 MiB, caught here rather than at deploy.
      - run: pnpm build:cf
      - run: node scripts/check-bundle-size.mjs

  deploy:
    needs: [ci]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    environment: production
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: pnpm/action-setup@v6
      - uses: actions/setup-node@v7
        with:
          node-version: 22
          cache: pnpm
      - run: pnpm install --frozen-lockfile
      - run: node scripts/assert-prod-config.mjs
      - run: pnpm build:cf
      # Cloudflare credentials only on the steps that need them, not install/build.
      # D1 only: applies migrations before the new code goes live.
      - run: pnpm db:migrate:remote
        env:
          CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
      - run: pnpm run deploy
        env:
          CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
```

### A.4 Optional: integration tests in `workerd`

For projects that want tests running inside the real Workers runtime with their bindings (here: D1, in
memory, with every migration applied per test file). Needs `vitest` and `@cloudflare/vitest-pool-workers`.
No Cloudflare account or token is involved, so it can run in CI.

`vitest.workers.config.ts`:

```ts
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const path = (p: string) => fileURLToPath(new URL(p, import.meta.url));

// D1 integration tests inside workerd. Storage is in-memory and per test file (one Miniflare per file).
export default defineConfig(async () => {
  // ESM-only package; this config is bundled as CJS, so it must be a dynamic import.
  const { cloudflareTest, readD1Migrations } = await import("@cloudflare/vitest-pool-workers");
  const migrations = await readD1Migrations(path("./migrations"));   // adapt: your migrations_dir
  return {
    plugins: [
      cloudflareTest({
        wrangler: { configPath: "./wrangler.jsonc" },
        main: "./tests/integration/worker.ts",
        // Never proxy a binding to Cloudflare, even if one is later marked `remote`.
        remoteBindings: false,
        miniflare: {
          // Only needed when wrangler.jsonc's compatibility_date is newer than the date the pool's bundled
          // workerd supports (the test run says so). Example: pool-workers 0.23 → "2026-08-22".
          // compatibilityDate: "YYYY-MM-DD",
          bindings: { TEST_MIGRATIONS: migrations },
        },
      }),
    ],
    test: {
      include: ["tests/integration/**/*.test.ts"],
      setupFiles: ["./tests/integration/setup.ts"],
    },
  };
});
```

`tests/integration/setup.ts`:

```ts
import { applyD1Migrations, env } from "cloudflare:test";

// Runs once per test file; each file gets its own in-memory D1 (see vitest.workers.config.ts).
await applyD1Migrations(env.DB, env.TEST_MIGRATIONS);
```

`tests/integration/worker.ts`:

```ts
// Test-only entry, so the pool doesn't need the built Worker; tests call app code directly.
export default {
  fetch: () => new Response(null, { status: 404 }),
} satisfies ExportedHandler;
```

`tests/integration/env.d.ts`:

```ts
/// <reference types="@cloudflare/vitest-pool-workers/types" />

declare namespace Cloudflare {
  interface Env {
    TEST_MIGRATIONS: import("@cloudflare/vitest-pool-workers").D1Migration[];
  }
}
```

Keep these tests out of the project's normal `pnpm test` run (they import `cloudflare:test`, which only
exists inside the pool).

### A.5 Access JWT check (only with Access)

Uses `jose`. Call it with the `cf-access-jwt-assertion` request header and the `ACCESS_TEAM_DOMAIN` /
`ACCESS_AUD` vars, then look up the returned email in the app's own user list. Shown in TypeScript; port it
to the project's language if different.

```ts
import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from "jose";

export type VerifyAccessJwtOptions = {
  teamDomain: string;
  aud: string;
  keys?: JWTVerifyGetKey;
};

// Only the team's remote JWKS set lives at module level: config-derived, no request data.
const remoteKeySets = new Map<string, JWTVerifyGetKey>();

function remoteKeySet(teamDomain: string): JWTVerifyGetKey {
  let keys = remoteKeySets.get(teamDomain);
  if (!keys) {
    keys = createRemoteJWKSet(new URL(`${teamDomain}/cdn-cgi/access/certs`));
    remoteKeySets.set(teamDomain, keys);
  }
  return keys;
}

/** Verifies a Cloudflare Access JWT; throws on any failure. */
export async function verifyAccessJwt(
  token: string,
  opts: VerifyAccessJwtOptions,
): Promise<{ email: string }> {
  const keys = opts.keys ?? remoteKeySet(opts.teamDomain);
  const { payload } = await jwtVerify(token, keys, {
    issuer: opts.teamDomain,
    audience: opts.aud,
    algorithms: ["RS256"],
    requiredClaims: ["exp"],
  });
  if (typeof payload.email !== "string" || payload.email === "") {
    throw new Error("Access JWT has no email claim");
  }
  return { email: payload.email.toLowerCase() };
}
```
