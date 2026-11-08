---
description: 📋 Investigate a task and write an approval-gated implementation plan in ./plans (no code changes)
argument-hint: <task description>
---

Create an implementation plan for the task below. Planning only: do not edit application code, install packages, or change configuration.

<task>
$ARGUMENTS
</task>

**Work context:** the git root of the current working directory. Plans go to `plans/<YYMMDD-HHMM>-<short-kebab-name>/`: `plan.md` overview plus one `implementation-phase-N.md` per phase, from the templates in `.claude/skills/writing-plans/templates/`.

**Steps**

1. **Existing intent.** Read `CLAUDE.md`, `DESIGN.md` (when the task touches the UI), and the project's main plan (`plans/*/plan.md` Global Constraints and its `design.md`) — they are this repo's rules. Note anything in the task that conflicts with them; a conflict is an open question, not a silent override.
2. **Codebase investigation.** Read-only. Find the modules, patterns, components, services, queries, schemas and tests the change will touch or should reuse. Follow the conventions in `CLAUDE.md` and the project's implementer agent (`.claude/agents/nextjs-fe-developer.md`, Project profile). Prefer the `Explore` agent for broad sweeps.
3. **Clarify if needed.** If the intent, scope or a business rule is still ambiguous after steps 1 and 2, invoke the `brainstorming` skill and resolve it with the user before planning. Skip this when requirements are already clear.
4. **Write the plan** with the `writing-plans` skill: `plan.md` overview (under 80 lines, phases with status and links) plus one `implementation-phase-N.md` per phase, each with files to create or modify, exact names and signatures, the test that proves it, and a checkbox todo list. Mark every step that needs a remote command (deploy, cloud CLI, remote database, GitHub write) as `→ ask` or `→ user`. Separate confirmed facts from assumptions and end with the open questions.
5. **Stop for approval.** Present the plan path, the key findings, and the unresolved questions. Wait for the user's explicit approval before any implementation.

**Rules**

- YAGNI, KISS, DRY. Smallest plan that satisfies the request; no speculative phases.
- Never decide unresolved business behaviour silently; list it as an open question.
- Never read `.env*`, `.dev.vars`, keys, tokens or credential stores while investigating.
- Do not commit the plan unless asked.
