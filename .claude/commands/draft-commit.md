---
description: 📝 Commit all changes on a fresh branch and push it via the git-manager agent, without opening a PR
argument-hint: <type> <summary>  e.g. "feat add search page"
model: haiku
---

Use the `git-manager` subagent to commit the current changes and push the branch. **Do not open a pull request.**

**Arguments:** `$ARGUMENTS` — `<type> <summary…>`
- `<type>`: conventional commit type — one of `feat`, `fix`, `chore`, `refactor`, `test`, `docs`, `ci`
- `<summary>`: the rest of the arguments, a short lower-case summary (e.g. `add search page`)

If either is missing or malformed, stop and ask the user — do not guess.

**Work context:** the git root of the current working directory.

**Required steps:**

1. Run `git status` and `git diff` to see **all** changed/untracked files. Commit **ALL** of them — never cherry-pick only some files. Exception: build output and caches (the list in the `git-manager` agent, plus any `CLAUDE.md` adds) are never committed — `git checkout -- <path>` when tracked, leave alone when untracked.
2. **Create a fresh branch from the latest `main`:** `git fetch origin main && git checkout -b <type>/<slug> origin/main` (uncommitted working-tree changes carry over on checkout). Never commit to `main` and never reuse an existing branch. If the branch already exists locally or on origin, there is no `origin` remote, or checkout fails due to conflicts, stop and report instead of committing.
3. **Before committing, run the lint-fix pass** on every changed file, using the project's auto-fix command from `CLAUDE.md` (Commands), else from `package.json` scripts. For ESLint that is:
   ```bash
   <pm> exec eslint --fix $(git diff --name-only HEAD; git ls-files --others --exclude-standard) 2>/dev/null
   ```
   Use exactly this file list: `git status --short` prints an untracked folder as one entry and hides the files inside it, and zsh does not word-split an unquoted variable, so pass the list inline with `$(…)`. Then run `python3 .tidi/scripts/tidi_local.py check --verify`: exit 0 means the `covers:` line lists what passed on exactly this code, so cite its `tree:` line, skip the lint command only when the `covers:` line lists `Lint`, and skip the typecheck only when it lists `Type check`; otherwise (any other exit, a missing script, or a purpose not listed) run that command as usual. Fix errors that belong to the changed files. `<pm>` is the package manager the `packageManager` field or the lockfile names.
4. Stage everything and commit as `<type>: <summary>`. **No AI references** in messages. **No secrets** (`.env*`, `.dev.vars`, tokens, keys).
5. **Before pushing:** run the project's unit tests (and its integration tests, if it has them), with the commands from `CLAUDE.md`. Do **not** ignore genuinely new failures. If failures are **pre-existing on `main`** and unrelated, mention them in one line in the report.
6. Push the branch with `git push -u origin <type>/<slug>`. **Stop there.** Do not run `gh pr create` or open a PR in any other way. Return the branch name and the push output. (Pushing a branch runs CI; only `main` deploys.)

**IMPORTANT:** Do not start implementing or changing feature code — only stage, commit, and push. Ask for confirmation only if the working tree is unexpectedly empty or the branch state is ambiguous.
