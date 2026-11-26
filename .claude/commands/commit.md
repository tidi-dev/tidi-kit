---
description: 🚀 Commit all changes and open a PR against main via the git-manager agent
argument-hint: <type> <summary>  e.g. "feat add search page"
model: haiku
---

Use the `git-manager` subagent to commit the current changes and open a pull request against `main`.

**Arguments:** `$ARGUMENTS` — `<type> <summary…>`
- `<type>`: conventional commit type — one of `feat`, `fix`, `chore`, `refactor`, `test`, `docs`, `ci`
- `<summary>`: the rest of the arguments, a short lower-case summary (e.g. `add search page`)

If either is missing or malformed, stop and ask the user — do not guess.

**Work context:** the git root of the current working directory.

**Required steps:**

1. Run `git status` and `git diff` to see **all** changed/untracked files. Commit **ALL** of them — never cherry-pick only some files. Exception: build output and caches (the list in the `git-manager` agent, plus any `CLAUDE.md` adds) are never committed — `git checkout -- <path>` when tracked, leave alone when untracked.
2. **Create a fresh branch from the latest `main`:** `git fetch origin main && git checkout -b <type>/<slug> origin/main` (uncommitted working-tree changes carry over on checkout). Never commit to `main` and never reuse an existing branch or PR. If the branch already exists locally or on origin, there is no `origin` remote, or checkout fails due to conflicts, stop and report instead of committing.
3. **Before committing, run the lint-fix pass** on every changed file, using the project's auto-fix command from `CLAUDE.md` (Commands), else from `package.json` scripts. For ESLint that is:
   ```bash
   <pm> exec eslint --fix $(git diff --name-only HEAD; git ls-files --others --exclude-standard) 2>/dev/null
   ```
   Use exactly this file list: `git status --short` prints an untracked folder as one entry and hides the files inside it, and zsh does not word-split an unquoted variable, so pass the list inline with `$(…)`. Then run the project's lint and typecheck commands. Fix errors that belong to the changed files. `<pm>` is the package manager the `packageManager` field or the lockfile names.
4. Stage everything and commit as `<type>: <summary>`. **No AI references** in messages. **No secrets** (`.env*`, `.dev.vars`, tokens, keys).
5. **Before pushing:** run the project's unit tests (and its integration tests, if it has them), with the commands from `CLAUDE.md`. Do **not** ignore genuinely new failures. If failures are **pre-existing on `main`** and unrelated, mention them in one line in the PR body.
6. Push the branch and open a **NEW** PR against `main` with `gh pr create`, title `<type>: <summary>`, body per the template below. Return the PR URL. CI runs on the PR; merging to `main` may deploy production.

**PR description template (keep it brief):**

```
## Summary
- <3–6 bullets, one line each, one fact per bullet; never a paragraph>

## Migrations
<only if the project's database migrations changed — one line per migration; otherwise omit the section>
```

**IMPORTANT:** Do not start implementing or changing feature code — only stage, commit, push, and open the PR. Ask for confirmation only if the working tree is unexpectedly empty or the branch state is ambiguous.
