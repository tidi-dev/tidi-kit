# tidi-kit

**Version:** 2.13.0 (see `VERSION` and `CHANGELOG.md`) · **Author:** Dai Ho <contact@daiho.tech>

A Claude Code starter kit: the `.claude/` folder (agents, commands, skills and templates) and the `.tidi/` folder
(the `/orc` team workflow's config and scripts) every new project starts from, so nothing is copied by hand.
Each project gets its own independent copy. Projects never share agents, state or messages. Each third-party skill is a reviewed local copy pinned to a commit.
Nothing is installed from the internet; each vendored skill's `PROVENANCE.md` records its upstream pin and local edits.

![tidi-kit AI agent architecture: orchestration, PO, BA, BE and FE developers, reviewer, writer and an independent Codex auditor, with feedback loops](assets/tidi-kit-architecture-native-4k.png)

*The architecture at a glance. A [scalable SVG version](assets/tidi-kit-architecture-vector.svg) is also available.*

## Fetch the kit into a new project

```bash
# Once per machine. The kit is your own repo:
git clone <your tidi-kit remote> ~/tidi/tidi-kit

# In each new project:
~/tidi/tidi-kit/install.sh --dry-run ~/path/to/new-repo   # preview
~/tidi/tidi-kit/install.sh ~/path/to/new-repo
```

`install.sh` has these safety rules:
- **No overwrites:** it copies `.claude/` and `.tidi/` file by file. A file that already exists is skipped and
  listed.
- **Settings are merged, not replaced:** if the project already has `.claude/settings.json`, the kit adds its
  own entries (deny rules, the Agent Teams flag, its hooks), keeps everything that is there, saves the previous
  file in `.tidi/backups/`, and reports a `CONFLICT` instead of changing a value you set differently.
  (Until 2.0.0 an existing settings file was left alone; `/orc` needs these entries.)
- **Never touched:** `.env*`, `.dev.vars`, `settings.local.json`, your source, `CLAUDE.md`, `AGENTS.md`, `plans/`.
- **Not copied:** `settings.local.json`, `.prompt/`, `worktrees/`, runtime state, backups and the kit's tests
  never leave the kit.
- **Repeatable:** a second run copies nothing and adds nothing.

It also:
- copies the kit's skeletons only; `BLUEPRINT.md` is written at the repo root by the `blueprint-gate` skill;
- gives the project its own identity in `.tidi/runtime/` and records the kit version in `.tidi/KIT_VERSION`;
- adds `.claude/` and `.tidi/` to the project's `.gitignore`.

Projects **don't commit** `.claude/` or `.tidi/`: they stay on your machine. Only this kit repo commits it. `BLUEPRINT.md`,
`CLAUDE.md`, `DESIGN.md` and `plans/` are at the repo root and are committed. If a project's `.claude/` is lost
(a fresh clone), run `install.sh` again, then `/kickoff`; it resumes at step 6 and rebuilds the agent's Project
profile from the committed `CLAUDE.md` and plan.

**Updating one project later** is explicit and per project, never automatic:

```bash
~/tidi/tidi-kit/install.sh --update --dry-run ~/path/to/repo   # what would change
~/tidi/tidi-kit/install.sh --update ~/path/to/repo             # replaces kit files you have not changed; backs them up first
~/tidi/tidi-kit/install.sh --rollback ~/path/to/repo           # undo the last update
~/tidi/tidi-kit/install.sh --uninstall ~/path/to/repo          # remove unchanged kit files and the kit's settings entries
```

A kit file you customised in the project is kept and listed with a `diff` command to compare by hand.

## /orc: one command, the smallest team that is safe

```
/orc Fix the typo in the README            → the lead fixes it alone, in seconds
/orc Fix the login validation bug          → one developer helper, targeted tests
/orc Implement CRUD APIs for products      → a team: PO and BA agree a plan, be-developer and reviewer
                                             fix bugs between themselves, Codex audits the whole chain
/orc Implement product APIs and UI         → be-developer and fe-developer agree the API contract directly
/orc status | messages | pause | resume | stop
```

`/orc` sizes the task (level 0 to 4), starts only the agents that level needs, and lets them message each other
directly with Claude Code's Agent Teams. A step counts as done only on evidence the kit recorded: a test that
ran, or an approval the independent role really sent. Start with [docs/orc-guide.md](docs/orc-guide.md); it is
written for someone new to all of this. The optional laptop dashboard and the iTerm2 layout live in their own project, `tidi-claude-watch`
(a sibling folder of this repo); what was built, tested and left untested is in
[docs/orc-design-and-evidence.md](docs/orc-design-and-evidence.md).

`/orc` sits beside the existing flow below. `/prompt`, `/make`, `/guard`, `/commit` and `/kickoff` work as
before.

## How to use it

The short version: describe the work, say yes, approve the plan, then let Claude build. You approve before
anything changes in your project, and again before anything is committed.

**Step 1: Write the prompt.** If `BLUEPRINT.md` is missing, `/prompt` first asks you a set of business questions (the same gate `/kickoff` and `/make` use). Then run `/prompt` with your rough idea, or with the path to a TXT file of notes:
`/prompt add a usage dashboard to the tenant settings page` or `/prompt notes.txt`. Claude rewrites it into a
clear, complete prompt and saves it as `.claude/.prompt/<name>.txt`. Read it, and edit the file if something is
wrong.

**Step 2: Settle what is unclear (only if something is).** If the requirements or direction are not settled, say
"brainstorm this". Claude asks one question at a time, compares two or three approaches, and writes a design doc
(`plans/<YYMMDD-HHMM>-<topic>/design.md`) for you to approve. If the prompt already says everything that matters,
skip this step.

**Step 3: Say `yes` to start writing the plan.** Claude reads the saved prompt and writes a plan in
`plans/<YYMMDD-HHMM>-<name>/` (`plan.md`, plus one file per phase). It writes no code yet.

**Step 4: Approve the plan.** Read `plan.md`. Ask for changes, or approve it. Nothing is built until you do.

**Step 5: Pick a layout (UI, UX and layout work only).** Before any component or page code, Claude builds about
three throwaway demo layouts (static HTML). Open them, pick one, or ask for edits.

**Step 6: Let Claude build, phase by phase.** Each phase is built test first, independent tasks in parallel, and
`tailor` reviews it. No e2e or Playwright runs during this, not even after a phase.

**Step 7: Final checks.** The plan's last two phases are named, not numbered:
- `test-phase` (UI work only) runs only the e2e specs the plan names, once.
- `guard-phase` (always): `tailor` simplifies the code; then `tailor` and `codex-reviewer` review it at the same
  time, independently. Claude compares the two reports, fixes once, and shows you both verdicts. Codex also
  checks that nothing was misunderstood between your prompt, the design, the plan and the code, and anything about
  what you meant comes to you, not to Claude.

**Step 8: Commit.** `/commit` picks the commit type and summary from the changes (you can pass your own, `/commit feat add search page`), commits and opens a PR; `/draft-commit` commits on a new branch
and pushes it, with no PR. Nothing is committed before you ask.

**Other entry points and helpers**
- `/make <task>`: plan a task without `/prompt` (it calls the `brainstorm` skill if the task is unclear).
- `/kickoff`: start a new project from `BLUEPRINT.md` (see "The flow for a new project").
- `/guard`: run the same final checks on whatever you have changed, at any time.
- `researcher` (web research during brainstorm), `planner` (write a long plan in its own context, from an
  approved design or prompt) and `docs-manager` (bring the docs in line with the code after a change). Ask for
  them by name.

### Example: add a usage dashboard

1. You run `/prompt add a usage dashboard to the tenant settings page: monthly API calls as a chart, last 30
   days, admins only`. Claude saves `.claude/.prompt/add-tenant-usage-dashboard.txt` and asks for a **yes**.
2. You are not sure who counts as an admin, so you say "brainstorm this". Claude asks who counts as an admin and
   where the numbers come from, compares two approaches, and you approve `design.md`.
3. You reply **yes**. Claude writes the plan: a `Layout choice` phase, a usage API phase, a dashboard UI phase,
   then `test-phase` and `guard-phase`.
4. You read `plan.md` and approve it.
5. Claude shows three demo layouts: a chart on top, cards with a table, a side summary. You answer "second one,
   with a bigger chart".
6. Claude builds the API and the UI side by side against an agreed contract. `tailor` reviews each phase. No
   Playwright runs.
7. `test-phase` runs only `dashboard.spec.ts`. In `guard-phase`, both reviewers flag a missing tenant check, and
   Claude fixes it. Codex's requirement check says "last 30 days" was built as "this calendar month"; Claude asks
   you which you meant instead of guessing.
8. You run `/commit`. It picks `feat` and a summary like `add tenant usage dashboard`, and opens the PR.

## The flow for a new project

| # | Step | Who | Output |
|---|---|---|---|
| 1 | Fetch the kit | you: `install.sh` | `.claude/` |
| 2 | Answer the blueprint questions | you, through `/prompt`, `/kickoff` or `/make` | `BLUEPRINT.md` |
| 3 | Clarify anything unclear, including the UI choices | `/kickoff` → `brainstorm` | `plans/<YYMMDD-HHMM>-<slug>/design.md` |
| 4 | Plan | `/kickoff` → `writing-plans` | `plan.md`, `implementation-phase-N.md` |
| 5 | Project rules and design system | `/kickoff` | `CLAUDE.md`, `DESIGN.md` |
| 6 | Tailor the implementer | `/kickoff` | the Project profile in `.claude/agents/nextjs-fe-developer.md` |

**How `/kickoff` runs:**
- each step waits for your approval before the next;
- it resumes where it stopped;
- it never writes app code, installs packages, commits or pushes.

**After `/kickoff`:**
- for UI work, pick one of the three demo layouts first;
- implement Phase 1 with `nextjs-fe-developer`, one task per agent, with independent tasks in parallel;
- run `tailor` in review mode after each phase, and no e2e;
- run the plan's `test-phase` (UI work only), then its `guard-phase`: `tailor` simplifies, `tailor` and
  `codex-reviewer` review in parallel, then one reconciled fix pass;
- commit with `/commit`.

**Codex:** `codex-reviewer`, the plans' `guard-phase` and `/guard` use the OpenAI Codex CLI (`codex`, logged in)
and the `codex@openai-codex` plugin. Check with `/codex:setup`. Without Codex, `/guard` still runs `tailor`
alone.

## What is in the kit

| Path | What it is |
|---|---|
| `.claude/agents/nextjs-fe-developer.md` | Generic React/Next.js implementer. Holds the mandatory UI rules, builds demo layouts before any UI code, and never runs e2e while coding; its Project profile is filled in at step 6. |
| `.claude/agents/tailor.md` | Simplify-then-review agent. Reads the project's `CLAUDE.md` and `.claude/rules/*`. |
| `.claude/agents/codex-reviewer.md` | Read-only review by OpenAI Codex. Checks the whole chain (your prompt, the design, the plan, the code) for misunderstandings, which is more than `tailor` does. Runs in every plan's `guard-phase` and as the second reviewer in `/guard`. |
| `.claude/agents/be-developer.md`, `fe-developer.md` | Backend and frontend specialists for `/orc`: stack-agnostic (they discover the project's framework), and `be-developer` runs everything in Docker, never on the host. `developer` stays as the fallback. See [docs/specialist-developers.md](docs/specialist-developers.md). |
| `.claude/agents/po.md`, `ba.md`, `developer.md` | The `/orc` team's Product Owner (requirements and plan), Business Analyst (checks the plan against the code, answers developers) and stack-neutral developer. `tailor` is the team's reviewer; `nextjs-fe-developer` is its developer in React projects. |
| `.claude/agents/git-manager.md` | Branch + PR commits. Never pushes to `main`; no AI attribution. |
| `.claude/agents/planner.md` | Turns an approved design into a plan by following `writing-plans`, in its own context. Never implements. |
| `.claude/agents/researcher.md` | Sourced, ranked research with a report, following the `research` skill. Read-only except the report. |
| `.claude/rules/dev-rules*.md`, `.claude/agents/scribe.md` | Short development rules (validation parity, tests that can fail, fix the class not the instance, no destructive commands on shared resources) that developers read at start and the reviewer uses as a checklist; the `scribe` agent proposes new rules from review and audit findings, naming the tool that can enforce each where one exists, and the user approves them. See [docs/dev-rules.md](docs/dev-rules.md). |
| `.claude/agents/docs-manager.md` | Keeps `README.md`, `CLAUDE.md`, `DESIGN.md` and `docs/` in line with the code. Edits documentation only. |
| `.claude/commands/` | `/kickoff`, `/make` (plan a task), `/guard` (quality gate: `tailor` simplifies, then `tailor` and Codex review in parallel, reconciled), `/commit`, `/draft-commit`. |
| `.claude/skills/orc/` | The `/orc` skill, its step-by-step workflow for larger tasks, and the one-page message protocol the team follows. |
| `.claude/skills/` | `stack-discovery` (how the specialists learn a project's stack), `brainstorm`, `research`, `writing-plans` (with `templates/`), `test-driven-development`, `verification-before-completion`, `systematic-debugging`, `writing-skills`, the `ponytail` set, the two `vercel-*` skills, `web-platform-guidance` (offline UI guidance for the frontend agents: native platform features, browser-support tiers, and how to avoid a machine-generated look), `cloudflare`, `prompt`. |
| `.claude/templates/` | `CLAUDE.template.md` and `DESIGN.template.md`: the skeletons `/kickoff` fills in and writes to the repo root as `CLAUDE.md` and `DESIGN.md`. `install.sh` does not create a root file; the `blueprint-gate` skill creates `BLUEPRINT.md` on first use. The `.template` names stop Claude Code from loading a skeleton as project instructions. |
| `.tidi/scripts/tidi_meter.py`, `plans/<folder>/analysis.md` | Time and tokens per agent, read from Claude Code's own transcripts: written at `wf done`, printed by `tidi analysis`, shown live in the terminal dashboard, with a "Guardable findings: M of N" line from the reviewer's `Prevent by:` lines. See [docs/orc-guide.md](docs/orc-guide.md). |
| `.claude/handbook/` | The coding handbook: general coding standards for any language (names, function size, parameters, branching, errors, design), read by developers and the reviewer, collected a little at a time, each entry approved by the user. See [docs/handbook.md](docs/handbook.md). |
| `.claude/settings.json` | Deny rules for `.env`, key files, `~/.ssh` and `~/.aws`; the Agent Teams flag; refusal of messages from other sessions; the hooks that guard and record team messages, and the `Write` hook that asks before a new `.md` file. |
| `.tidi/config.json` | Per-project policy: which agent and model does each role, which gates each level needs, the limits (active workers, correction rounds). The `guards.new_markdown` key sets the new-markdown guard (`mode`: `ask`, `off` or `block`; `allow`: extra globs). Edit it in a project to customise that project only. |
| `.tidi/scripts/` | `tidi_local.py` (the workflow ledger and gates, and `check`, which runs the project's checks once and writes a receipt), `tidi_check.py` (reads the checks from `CLAUDE.md` and keeps the receipts), `hook.py` (keeps messages inside the team, records them), `md_guard.py` (asks before an agent writes a new `.md` file), `ratchet.py` (a count of lint-disable, type-ignore and skipped-test lines that may fall but never rise), `codex_audit.py` (the independent Codex audit), `tidi_meter.py` (time and tokens). Python standard library only. |
| `.tidi/tests/` | Tests for those scripts and for the installer (`python3 -m unittest discover -s .tidi/tests`). Not copied into projects. |
| `install.sh`, `install.py` | The installer: add-only install, settings merge, `--update`, `--rollback`, `--uninstall`, `--dry-run`. |

## What each project document holds

| File | Holds | Doesn't hold |
|---|---|---|
| `BLUEPRINT.md` | Your business context: domain, users, rules, data and expected outputs, answered through the gate's questions. | Decisions; the design wins over it. |
| `plans/<folder>/design.md` | The technical design: intent, goals, constraints, approaches, what you decided. | UI tokens. |
| `plans/<folder>/plan.md` + phases | Global Constraints, Review Focus, tasks, tests. | Rationale (that's the design). |
| `CLAUDE.md` | Stack, commands, architecture, review rules, workflow, secrets. | Requirements; it links to the plan. |
| `DESIGN.md` | The visual identity (fixed by the kit), the project's UI choices, the chosen layout, tokens, patterns, copy rules. | Business logic. |

## Changing the kit

- **Skills and agents:** edit them with the `writing-skills` method (test first, with subagents, in a
  throwaway repo).
- **Third-party skills:** vendor them only by a reviewed copy, recorded in that skill's own `PROVENANCE.md`
  (upstream, pinned commit, license, local edits).
- **Scripts and the installer:** run `python3 -m unittest discover -s .tidi/tests` before and after a change (the dashboard in `tidi-claude-watch`
  has its own tests and reads this kit's `.tidi/` files, so run those too after changing a file format). Bump `VERSION` and add a
  `CHANGELOG.md` entry; then update projects one at a time with `install.sh --update`.
- **Keep project text out:** no project names, domains or business rules in kit files. They belong in each
  project's `CLAUDE.md`, plan and `DESIGN.md`.
