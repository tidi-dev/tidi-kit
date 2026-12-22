---
description: 🚀 Commit all changes and open a PR against main via the git-manager agent
argument-hint: [type summary]  optional, e.g. "feat add search page"; picked from the changes when omitted
model: haiku
---

Use the `git-manager` subagent to commit the current changes and open a pull request against `main`.

**Arguments:** `$ARGUMENTS` is optional: `<type> <summary…>`. **Never ask the user for them.**
- **Given and valid** (`<type>` is one of `feat`, `fix`, `chore`, `refactor`, `test`, `docs`, `ci`, followed by a
  summary): use them as they are.
- **Missing or malformed:** pick them yourself from the changes (step 0), then pass both to `git-manager` in
  its prompt.

**Step 0: pick the type and summary.** Run `git status --short` and `git diff HEAD --stat`, and read the diff as
needed. The type is the one that fits the **most significant** change in the whole set; when the changes are mixed,
the first rule that applies wins:

1. A new capability: new agents, skills, commands, pages, endpoints or user-visible behaviour → `feat`.
2. A bug fixed → `fix`.
3. Code or files restructured with the same behaviour → `refactor`.
4. Only documentation (`README.md`, `docs/`, other `*.md` not read by a tool) → `docs`.
5. Only tests → `test`.
6. Only CI or workflow files → `ci`.
7. Everything else (dependencies, config, tooling, formatting, version bumps) → `chore`.

The summary is lower case, at most about 60 characters, imperative, and says what the whole change does (for
example `add planner, researcher and docs-manager agents`), not which files changed. No AI references.

**Work context:** the git root of the current working directory.

**Required steps:**

1. Run `git status` and `git diff` to see **all** changed/untracked files. Commit **ALL** of them — never cherry-pick only some files. Exception: build output and caches (the list in the `git-manager` agent, plus any `CLAUDE.md` adds) are never committed — `git checkout -- <path>` when tracked, leave alone when untracked.
2. **Create a fresh branch from the latest `main`:** `git fetch origin main && git checkout -b <type>/<slug> origin/main` (uncommitted working-tree changes carry over on checkout). Never commit to `main` and never reuse an existing branch or PR. If the branch already exists locally or on origin, there is no `origin` remote, or checkout fails due to conflicts, stop and report instead of committing.
3. **Before committing, run the lint-fix pass** on every changed file, using the project's auto-fix command from `CLAUDE.md` (Commands), else from `package.json` scripts. For ESLint that is:
   ```bash
   <pm> exec eslint --fix $(git diff --name-only HEAD; git ls-files --others --exclude-standard) 2>/dev/null
   ```
   Use exactly this file list: `git status --short` prints an untracked folder as one entry and hides the files inside it, and zsh does not word-split an unquoted variable, so pass the list inline with `$(…)`. Then run `python3 .tidi/scripts/tidi_local.py check --verify`: exit 0 means the `covers:` line lists what passed on exactly this code, so cite its `tree:` line, skip the lint command only when the `covers:` line lists `Lint`, and skip the typecheck only when it lists `Type check`; otherwise (any other exit, a missing script, or a purpose not listed) run that command as usual. Fix errors that belong to the changed files. `<pm>` is the package manager the `packageManager` field or the lockfile names.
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

**IMPORTANT:** Do not start implementing or changing feature code — only stage, commit, push, and open the PR. Never ask the user anything. If the working tree is empty, or the branch state is ambiguous (the branch exists, no `origin`, a checkout conflict), stop, say what you found in one line, and commit nothing.
