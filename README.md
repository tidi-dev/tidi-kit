# tidi-kit

**Version:** 1.0.1 (see `VERSION`) · **Author:** Dai Ho <contact@daiho.tech>

A Claude Code starter kit: the `.claude/` folder (agents, commands, skills and templates) every new project
starts from, so nothing is copied by hand. Each third-party skill is a reviewed local copy pinned to a commit.
Nothing is installed from the internet; see `.claude/skills/THIRD-PARTY-SKILLS.md`.

## Fetch the kit into a new project

```bash
# Once per machine. The kit is your own repo:
git clone <your tidi-kit remote> ~/tidi/tidi-kit

# In each new project:
~/tidi/tidi-kit/install.sh --dry-run ~/path/to/new-repo   # preview
~/tidi/tidi-kit/install.sh ~/path/to/new-repo
```

`install.sh` has these safety rules:
- **No overwrites:** it copies `.claude/` file by file. A file that already exists is skipped and listed.
- **Never touched:** it never touches `.env*`, `.dev.vars` or any existing settings file.
- **Not copied:** `settings.local.json`, `.prompt/` and `worktrees/` never leave the kit.

It also:
- puts the `prompt.txt` skeleton at the repo root, unless a `prompt.txt` already exists;
- adds `.claude/` to the project's `.gitignore`.

Projects **don't commit** `.claude/`: it stays on your machine. Only this kit repo commits it. `prompt.txt`,
`CLAUDE.md`, `DESIGN.md` and `plans/` are at the repo root and are committed. If a project's `.claude/` is lost
(a fresh clone), run `install.sh` again, then `/kickoff`; it resumes at step 6 and rebuilds the agent's Project
profile from the committed `CLAUDE.md` and plan.

**Known limit:** the script only adds files. To pull later kit changes into an existing project, diff it
against the kit for now (`diff -r ~/tidi/tidi-kit/.claude .claude`). An `--update` mode can come later.

## The flow for a new project

| # | Step | Who | Output |
|---|---|---|---|
| 1 | Fetch the kit | you: `install.sh` | `.claude/`, `prompt.txt` skeleton |
| 2 | Write the brief | you | `prompt.txt` |
| 3 | Clarify anything unclear, including the UI choices | `/kickoff` → `brainstorming` | `plans/<YYMMDD-HHMM>-<slug>/design.md` |
| 4 | Plan | `/kickoff` → `writing-plans` | `plan.md`, `implementation-phase-N.md` |
| 5 | Project rules and design system | `/kickoff` | `CLAUDE.md`, `DESIGN.md` |
| 6 | Tailor the implementer | `/kickoff` | the Project profile in `.claude/agents/nextjs-fe-developer.md` |

**How `/kickoff` runs:**
- each step waits for your approval before the next;
- it resumes where it stopped;
- it never writes app code, installs packages, commits or pushes.

**After `/kickoff`:**
- implement Phase 1 with `nextjs-fe-developer`, one task per agent, with independent tasks in parallel;
- run `tailor` in review mode (or `/guard`) after each phase;
- finish with the plan's last phase, always the Codex review (`codex-reviewer`);
- commit with `/commit`.

**Codex:** `codex-reviewer`, the plans' last phase and `/guard` use the OpenAI Codex CLI (`codex`, logged in)
and the `codex@openai-codex` plugin. Check with `/codex:setup`. Without Codex, `/guard` still runs `tailor`
alone.

## What is in the kit

| Path | What it is |
|---|---|
| `.claude/agents/nextjs-fe-developer.md` | Generic React/Next.js implementer. Holds the mandatory UI rules; its Project profile is filled in at step 6. |
| `.claude/agents/tailor.md` | Simplify-then-review agent. Reads the project's `CLAUDE.md` and `.claude/rules/*`. |
| `.claude/agents/codex-reviewer.md` | Read-only second-opinion review by OpenAI Codex. The last phase of every plan and the second reviewer in `/guard`. |
| `.claude/agents/git-manager.md` | Branch + PR commits. Never pushes to `main`; no AI attribution. |
| `.claude/commands/` | `/kickoff`, `/make` (plan a task), `/guard` (quality gate: `tailor`, then Codex), `/commit`, `/draft-commit`. |
| `.claude/skills/` | `brainstorming`, `writing-plans` (with `templates/`), `test-driven-development`, `verification-before-completion`, `systematic-debugging`, `writing-skills`, the `ponytail` set, the two `vercel-*` skills, `cloudflare`, `prompt`. |
| `.claude/templates/` | `CLAUDE.template.md` and `DESIGN.template.md`: the skeletons `/kickoff` fills in and writes to the repo root as `CLAUDE.md` and `DESIGN.md`. `install.sh` copies `prompt.template.txt` to the root as `prompt.txt` instead. The `.template` names stop Claude Code from loading a skeleton as project instructions. |
| `.claude/settings.json` | Deny rules for `.env`, key files, `~/.ssh` and `~/.aws`. |

## What each project document holds

| File | Holds | Doesn't hold |
|---|---|---|
| `prompt.txt` | Your brief: the starting idea, in your words. | Decisions; the design wins over it. |
| `plans/<folder>/design.md` | The technical design: intent, goals, constraints, approaches, what you decided. | UI tokens. |
| `plans/<folder>/plan.md` + phases | Global Constraints, Review Focus, tasks, tests. | Rationale (that's the design). |
| `CLAUDE.md` | Stack, commands, architecture, review rules, workflow, secrets. | Requirements; it links to the plan. |
| `DESIGN.md` | The visual identity (fixed by the kit), the project's UI choices, tokens, patterns, copy rules. | Business logic. |

## Changing the kit

- **Skills and agents:** edit them with the `writing-skills` method (test first, with subagents, in a
  throwaway repo).
- **Third-party skills:** vendor them only by a reviewed copy, recorded in `THIRD-PARTY-SKILLS.md` and a
  `PROVENANCE.md`.
- **Keep project text out:** no project names, domains or business rules in kit files. They belong in each
  project's `CLAUDE.md`, plan and `DESIGN.md`.
