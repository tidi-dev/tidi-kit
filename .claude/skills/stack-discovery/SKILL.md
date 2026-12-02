---
name: stack-discovery
description: Use at the start of any backend or frontend implementation task, before writing code, to find out from the project itself which language, framework, tools and conventions apply, and to load only the guidance that matches. Used by be-developer and fe-developer. Never assumes a stack.
---

# Stack discovery

The kit's agents carry method, not framework rules. This skill is how they learn the framework from the
project in front of them, so one agent definition works in a NestJS, FastAPI, Go, Next.js or Vue project alike.

## Precedence (highest first)

1. The user's requirement, and security or correctness that cannot be traded away.
2. The approved plan and the project's own instructions (`CLAUDE.md`, `AGENTS.md`, `DESIGN.md`, `.claude/rules/*`).
3. Conventions the existing code already follows.
4. The framework's documented idioms, for the version installed.
5. The agent's generic defaults.

A lower level never overrides a higher one. If a project convention is a real security or correctness problem
(level 3 against level 1), do not silently follow it and do not silently rewrite it: report it with the
`path:line`, and propose a fix as its own task.

## Procedure

Spend a few minutes, not an audit. Open only the files that answer a question you actually have.

1. **Project memory first.** If `.claude/rules/stack-<backend|frontend>.md` exists, read it: an earlier task
   already did this work. Trust it unless a manifest changed since (new dependency, version bump).
2. **Read the manifest and lockfile** the project has: `package.json` (and the `packageManager` field),
   `pyproject.toml`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle`, `*.csproj`. Take the framework, its
   **version**, the test runner, the linter and the scripts from there. Never assume a file exists.
3. **Read the entry points and one finished feature** that resembles the task: how a route, handler, component
   or module is built here, where tests sit, how errors and validation are done. That is the convention.
4. **Read the run configuration:** `Dockerfile`, `compose.y*ml`, CI workflow, `Makefile`, task runner. These
   give the real build, test and lint commands.
5. **Empty or new project:** take the stack from the plan or the user's request. If neither names it, ask one
   question. Propose the smallest structure that works; add no framework or service the task does not need.

## Load guidance for what you found, and nothing else

- Use the guidance the project already has: its rules, its skills in `.claude/skills/`, its docs. In a React or
  Next.js project, `vercel-react-best-practices` and `vercel-composition-patterns` are already in the kit.
- If you are unsure how the installed version of a framework wants something done, read the official
  documentation for that version (use the `research` skill for anything bigger than a lookup). Do not rely on
  memory for APIs that change between major versions.
- Do not apply rules from a stack the project does not use. No NestJS modules in a Go service, no React hooks
  in a Vue project.

## Keep what you learned, inside this project only

When discovery cost real effort, write the result to `.claude/rules/stack-backend.md` or
`.claude/rules/stack-frontend.md` in **this project's** copy of the kit: stack and versions, the exact
commands, where things live, and conventions that are not obvious from the code. Keep it under about 40
lines, facts only, no business rules. Update it when a manifest changes; delete lines that went stale.

Never edit the master agent or skill files for a project's sake, and never copy these notes into another
project. Each project's copy of the kit stays independent.
