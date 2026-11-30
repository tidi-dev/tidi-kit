# Third-party skills vendored into this repository

Installed by manual copy from pinned commits after a read-only source review. No plugin, hook, marketplace entry, or `npx skills add` was used. The security review reports were written in the repository these skills were first vendored into and were not copied here.

To re-verify or update, diff a folder against the upstream commit listed below. Local edits are the only expected differences.

## Superpowers — https://github.com/obra/superpowers

License: MIT. Commit `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b` (2026-10-21, v7.0.1).

| Folder | Local edits |
|---|---|
| `test-driven-development/` | `writing-good-tests.md`: the `superpowers:writing-skills` cross-reference now points to the local `writing-skills` skill. `SKILL.md` (tidi-kit 1.0.1): a one-paragraph "Scope (local note)" after the iron law's "Delete means delete": deletion covers only production code written in the current task before its test, never the user's or existing code. |
| `verification-before-completion/` | none |
| `systematic-debugging/` | `SKILL.md`: two `superpowers:` skill references changed to the local skill names. `find-polluter.sh` reviewed: iterates test files and runs `npm test <file>`; run it only deliberately. |
| `brainstorm/` | Rebuilt 2026-11-30 (renamed; the old name is gone). Originally the Superpowers skill, imported as prose only: `scripts/` (local Node server with a browser telemetry beacon to primeradiant.com) and `visual-companion.md` were NOT copied. The current `SKILL.md` and `builder-check-prompt.md` are a shorter rewrite (265 to 71 lines), mostly in new wording; a few Superpowers sentences remain close to the original, mainly in `builder-check-prompt.md`. They keep the Superpowers method (look first, one question at a time, approaches in their own message, playback, builder check, hard gate), move the scope check up front, and add concrete trade-off dimensions and a simplest-option rule from the claudekit-engineer comparison (local-only analysis, not in the repo); no claudekit text was copied. tidi-kit: design doc at `plans/<YYMMDD-HHMM>-<topic>/design.md`, not committed; handoff names the local `writing-plans` skill; the UI choices step feeds `.claude/templates/DESIGN.template.md` §2; the project design doc starts from `writing-plans/templates/design.md`. |
| `writing-skills/` | Vendored 2026-11-08 at the same commit. `render-graphs.js` NOT copied (safe — runs only local Graphviz `dot`, no network — but optional). `SKILL.md`: personal-skills path paragraph and its `../using-superpowers/*` links replaced with a per-repo note; two `superpowers:test-driven-development` → `test-driven-development`; deployment checklist "commit and push to your fork / contribute back via PR" → record in this file + commit only when asked, via branch + PR. References: `superpowers:` names → local names (`testing-skills-with-subagents.md`, `discovery.md`, `flowcharts.md`, `bulletproofing.md`); `flowcharts.md` render-graphs usage → manual `dot -Tsvg` note; `anthropic-best-practices.md` three remote `<img>` (mintcdn.com) tags removed. tidi-kit 1.0.1: the same "Scope (local note)" after its iron law. Full file-by-file review in `writing-skills/PROVENANCE.md`. |
| `writing-plans/` | Plan location changed from `docs/superpowers/plans/<date>-<name>.md` to this repo's `plans/<YYMMDD-HHMM>-<name>/` folder convention. "Frequent commits" and the worktree note removed. The required-sub-skill header line and the whole "Execution Handoff" section (subagent-driven-development / executing-plans) replaced with: ask for explicit approval, then implement in-session with the project's implementer agent (`nextjs-fe-developer` for React/Next.js), with no review between phases (only the plan's guard-phase reviews). The `.claude/rules/primary-workflow.md` and `.claude/rules/documentation-management.md` references were dropped. tidi-kit: a **Templates** paragraph pointing at the new local `templates/` folder (`plan.md`, `design.md`, `implementation-phase-N.md`, `decisions-log.md`, `spike-results.md`); tidi-kit 1.0.1: the "Plan Document Header" and "Task Structure" example blocks (with their Python/pytest sample and per-file `git add`) were replaced by a "Plan Documents" section that points to `templates/` and keeps the guidance for each section in prose, and commit steps defer staging to the project's commit rules; approval is recorded in the plan's `**Status:**` line, and a calling command such as `/kickoff` takes over after approval instead of implementing. |

Deliberately not installed: `using-superpowers` and the SessionStart hook (injects a mandatory-skill preamble that conflicts with `.claude/rules`), `executing-plans` and `subagent-driven-development` ("do not pause to check in" posture), `diagnosing-superpowers` (reads session transcripts, creates GitHub issues), `requesting-code-review` and `receiving-code-review` (covered by the local `tailor` agent), `using-git-worktrees`, `finishing-a-development-branch`, `dispatching-parallel-agents`.

## Vercel Agent Skills — https://github.com/vercel-labs/agent-skills

License: MIT (per README and skill frontmatter). Commit `1a2c79d4e6c4a2283dc2c614b6538cbe1ed5ca62` (2026-10-27). Upstream folder names differ from the skill names; folders here use the frontmatter `name`.

| Folder | Upstream folder | Local edits |
|---|---|---|
| `vercel-react-best-practices/` | `skills/react-best-practices` | none |
| `vercel-composition-patterns/` | `skills/composition-patterns` | none |

### On Cloudflare Workers

Every rule in both skills applies. The Workers adjustments (module state, no cross-request cache, no runtime `fs`, bundle budget) are in `cloudflare/references/react-on-workers.md`. A project's `CLAUDE.md` or `.claude/rules/*` may add its own.

Deliberately not installed: `web-design-guidelines` and `writing-guidelines` (fetch their instructions from an unpinned GitHub URL at runtime), `deploy-to-vercel`, `vercel-cli-with-tokens`, `vercel-optimize`, `react-view-transitions`, `react-native-skills`.

## Ponytail — https://github.com/DietrichGebert/ponytail

License: MIT (Copyright (c) 2026 DietrichGebert). Commit `96608e078b2d5ea607c5c3b8b5a54d1c1fba6846` (`main`, 2026-11-08). Only `LICENSE` and `skills/` were fetched (read-only, `gh api`); hooks, plugin manifests, install scripts, benchmarks and assets were not fetched. Full file-by-file review in each folder's `PROVENANCE.md`.

| Folder | Local edits |
|---|---|
| `ponytail/` | Description trigger narrowed from "any coding task" to explicit requests + agent simplify phase; "active for the whole session / `/ponytail lite|full|ultra`" line (needs upstream hooks) → level comes from the argument, default `full`. |
| `ponytail-review/` | none |
| `ponytail-audit/` | none |
| `ponytail-debt/` | none |

Not vendored: `ponytail-gain` (benchmark scoreboard), `ponytail-help` (documents the plugin, hooks, band, config file, auto-update), `skills/plugin.json`.
