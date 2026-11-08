---
name: cloudflare
description: Use when starting a new project on Cloudflare, setting up or changing how a Cloudflare Workers app is deployed (any framework, e.g. Next.js via OpenNext; D1, Access, KV, R2, custom domain), writing its GitHub Actions CI/CD, creating its Cloudflare API token or GitHub secrets, or when a Cloudflare deploy fails (Authentication error 10000, 7403, error 1102, bundle over 3 MiB, custom domain attach failure).
---

# Cloudflare project setup

## Overview

Every Cloudflare project follows one standard: [references/SETUP.md](references/SETUP.md). It is the source
of truth for the tools, file templates, CI/CD workflow, API token permissions, dashboard steps and their
order. Projects stay consistent only if you take each of these from that file, not from memory or from a
scaffold's defaults.

## New project: the recipe

1. **Read the standard first.** Read `references/SETUP.md` sections 1–3 and the "New project" checklist in
   section 17.
2. **Fill in the placeholders** (section 2).
   - Ask the user for every value you can't see: project name, domain, hostname, D1 name and location,
     GitHub repo.
   - Ask which optional modules the project needs: D1, Access, KV or R2, runtime secrets.
3. **Work through the section 17 checklist in order.** For each item, open the section it points to and do
   exactly that step.
4. **Create files from the templates** in section 4 and Appendix A. Change only the placeholders and the
   lines marked to adapt.
   - Use pnpm with the `packageManager` pin, and the versions from the section 3 table.
   - **The app stack is the project's choice:** framework, language, ORM, test runner, linter. Create the app
     with its own tooling, then add the `SETUP.md` files on top. Map the stack onto the §4.3 script contract
     and pick the §4.2 adapter row. List files that didn't come from `SETUP.md` separately in your report.
5. **Each step's tag decides who acts:**
   - **[Code]:** do it, then run that step's **Verify**.
   - **[Me]:** stop. Give the user the exact menu path and values from `SETUP.md`, then wait for them to
     report back.
   - **[Code, with my approval]:** show the exact command, ask, and run it only after a yes.
6. **Report progress as the checklist,** ticking the items that are done.

## Other tasks

| Task | Go to `SETUP.md` |
|---|---|
| A deploy failed (error code or message) | §16 Troubleshooting, then the step it names (for example §7 Token rotation) |
| A routine change and deploy | §13 Routine workflow |
| A D1 schema change | §14 D1 migrations workflow |
| Adding Access, KV or R2 | §11, §6.3 |
| Checking production | §15 Verifying production |
| Explaining the pipeline | §9 CI/CD pipeline explained |

Writing React or Next.js code for Workers: read [references/react-on-workers.md](references/react-on-workers.md)
alongside the `vercel-react-best-practices` skill.

## Where the standard differs from common defaults

- **Package manager:** pnpm through Corepack, pinned with `packageManager`.
- **`ci` job:** calls only the §4.3 script contract: `pnpm test`, optionally `pnpm test:int`, then
  `pnpm build:cf` and `scripts/check-bundle-size.mjs`. Slow or flaky checks (browser tests) run locally
  before the PR.
- **`deploy` job:** `assert-prod-config` → `pnpm build:cf` → `pnpm db:migrate:remote` → `pnpm run deploy`.
  Cloudflare secrets go only on the last two steps.
  - **Migrations are applied to production only by CI.** From a laptop, the remote commands are the ones
    `SETUP.md` lists, each with approval:
    - `wrangler d1 create`;
    - read-only checks such as `d1 migrations list --remote`;
    - a one-off seed script;
    - Time Travel restore, in an emergency.
- **CI API token:** the §7 table. Every row marked **Always** is required, including Workers Observability
  Edit, User → Memberships Read, and Zone Read and DNS Edit on the one zone. Add the "If D1 / KV / R2" rows
  for the modules the project uses, and Optional rows only when needed. No IP filtering.
  - Fix a wrong permission with **Edit** (the value doesn't change). Replace a lost, expired or leaked value
    with **Roll**, then `gh secret set`, plus a calendar reminder.
- **Private repo on GitHub Free:** no branch protection is available. "Branch + PR, never push to `main`" is
  the rule, and `--delete-branch-on-merge` is on.
- **Also part of every setup:**
  - the zone's SSL/TLS settings (§5);
  - `workers_dev: false` and `preview_urls: false`;
  - observability set in the dashboard and mirrored in `wrangler.jsonc` (§12).

## Safety rules

- **Secrets:** never print, echo or commit them (API tokens, `.dev.vars` values, `wrangler secret`
  values). The user enters secret values themselves, at prompts.
  - If a secret is pasted into the chat, don't use it. Treat it as leaked and ask the user to Roll it
    (§7 Token rotation).
- **Remote commands need explicit approval each time:**
  - every `wrangler … --remote` command, read-only ones included, and `wrangler d1 create`;
  - any deploy, including `gh run rerun` of a run on `main`;
  - `gh secret set`, `gh repo create` / `edit`;
  - `git push`, PR merge.
- **Read-only `gh` calls need no approval:** for example `gh run list`/`view`, `gh pr checks`,
  `gh secret list`.
- **Claude Code permission or deny rules:** propose the rules and let the user add them. Don't create or
  edit `.claude/settings*.json` yourself.
- **`main`:** never push to it. The one exception is the documented first push to an empty repository, and
  only with approval.
- **Commits and PRs:** no AI attribution lines.
- **"(to verify)" items:** check them against the official docs before using them, and tell the user you did.
- **If `SETUP.md` and your own knowledge disagree:** follow `SETUP.md` and mention the difference to the
  user.
- **If these safety rules are stricter than a step in `SETUP.md`:** these rules win.
