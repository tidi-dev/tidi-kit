# Backend and frontend developers

Two specialist agents sit next to the original `developer`:

| Agent | Owns | Never touches |
|---|---|---|
| `be-developer` | APIs, business logic, database and migrations, backend tests, backend containers | UI |
| `fe-developer` | components, pages, client state, forms, client API calls, styling, accessibility | server code, schemas |
| `developer` (unchanged) | anything that is neither: scripts, CI, config; also the fallback when no specialist fits | |

`nextjs-fe-developer` is unchanged too. A project that ran `/kickoff` keeps using it for UI, because it already
carries that project's design rules. Do not run it and `fe-developer` on the same task.

## Why two, and why not one per framework

Backend and frontend work need different habits (security and data on one side; state, rendering and
accessibility on the other), and the Docker rule applies to only one of them. But the *framework* is not in the
agent. The agent file holds the method; the project supplies the stack. So the same two files work in a NestJS,
FastAPI, Go, Next.js or Vue project, and you never create an agent per technology.

## How an agent learns your stack

The skill `.claude/skills/stack-discovery/SKILL.md` is read first. In order of authority:

1. your requirement, and security or correctness;
2. the approved plan and the project's `CLAUDE.md`, `AGENTS.md`, `DESIGN.md`, `.claude/rules/*`;
3. what the existing code already does;
4. the documented idioms of the framework version installed;
5. the agent's generic defaults.

The agent reads the manifest and lockfile, one finished feature like the task, and the Docker/CI files for the
real commands. It loads guidance only for what it found. It does not apply Go rules to Python or React habits to
Vue. When a convention is a real security problem, it reports it rather than copying or silently rewriting it.

**Project memory.** If discovery was expensive, the agent writes a short note to `.claude/rules/stack-backend.md`
or `stack-frontend.md` **in that project's copy of the kit**. It is never written back to the master kit, and
other projects never see it.

**Adding technology-specific guidance** for one project: put it in that project's `.claude/rules/` (short,
facts only) or add a skill under `.claude/skills/`. Only do that for something the agents repeatedly get
wrong; most stacks need nothing.

**Web platform guidance.** For UI work the frontend agents also read `.claude/skills/web-platform-guidance/`: a
short index and 12 guides on using the current web platform (native `dialog` and `popover`, forms, CSS layout,
motion, accessibility, performance, security) and on keeping an interface from looking machine-generated. It is
offline and framework-neutral, ranks below `DESIGN.md` and the project's own components, and marks each feature
Widely available, Newly available or Limited from a dated snapshot (`guides/support.md`).

## Backend Docker-first

`be-developer` installs, builds, migrates, tests and lints **inside containers**, not on the laptop. It will not
run `npm install`, `pip install`, `uv sync`, `go install` or `brew install <runtime or database>` on the host;
it runs the same command through `docker compose run --rm <service>`. It reuses your Dockerfile and compose file,
creates the minimum when there is none, prefers native `arm64` images, names the compose project, avoids fixed
container names, binds ports to `127.0.0.1` through environment variables, and touches only its own project's
containers and volumes. It reuses running containers and cached layers after a source edit.

It will not run `docker system prune`, `volume prune`, `builder prune`, `compose down -v` or delete data without
your explicit yes; for disk questions it reads `docker system df` and recommends a targeted cleanup. A backend
task counts as delivered only when the image builds, the app starts, the tests pass in the container and a
health or smoke check answered, with the real commands shown.

`fe-developer` does **not** inherit this rule. It uses the project's existing commands, joins an existing
containerised stack if there is one, and does not add Docker to a frontend-only project.

## How `/orc` chooses

The BA marks each task `backend`, `frontend` or `other`; the lead starts only the developers those tasks need.

```
/orc Implement CRUD APIs for products         → be-developer
/orc Implement a responsive product page       → fe-developer
/orc Implement product APIs and UI             → be-developer + fe-developer (contract first)
/orc Fix database transaction handling         → be-developer
/orc Fix needless component re-rendering       → fe-developer
/orc Fix a typo in the docs                    → the lead alone, no developer
```

At level 1 it is one unnamed subagent of the right kind. At level 2 and up they are named teammates. Both run on
Sonnet by default (`haiku` for routine edits, `opus` only through `tidi escalate` after repeated failure or for
hard concurrency, security-critical design or risky migrations). Change this per project in `.tidi/config.json`
(`roles.be-developer`, `roles.fe-developer`).

## How they talk

For a full-stack task the BA writes the contract, `plans/<folder>/contract.md`, before it approves the plan:
every endpoint with its API constant (`GET_USER_DETAIL`), the error shape, the check order, the concurrent-edit
policy and the list of shared files. Developers read it and never edit it. A change goes to the BA
(`CLARIFICATION_REQUIRED | CT-n`), who edits the file, approves the plan again and tells every developer whose
task cites that id. Missing behaviour ("what does the user see when delete fails?") also goes to the BA. Review
findings go to whoever owns the file. The lead does not relay. The exact rules are in
`.claude/skills/orc/references/team-protocol.md`, "Specialist developers".

**Foundation first, then modules.** The BA splits the plan into foundation tasks and module tasks.
`be-developer-1` and `fe-developer-1` start together and build the shared files (the API constants file with every
name and path, shared types, error helper, database setup, test helpers, each side's own Docker files). As the
foundation pieces finish, the lead starts a clone for each module (`be-developer-2` for `departments/`,
`be-developer-3` for `employees/`, `fe-developer-2`, ...), each in its own worktree, each writing only inside its own
folder. A module that needs a shared file changed asks the BA. The frontend uses the constant names only.

The kit limits active workers in `.tidi/config.json`: `limits.max_active_workers` for all (default 10, `0` = no limit)
and `limits.max_active_per_role` for clones of one role (default 5 each). Idle teammates do not count. Each clone costs
tokens and memory, so the lead starts only as many as the plan has independent modules.

## Examples

- **NestJS project:** `be-developer` reads `package.json`, finds NestJS and its version, follows the project's
  module and DTO style, runs `docker compose run --rm api npm test`.
- **Python project:** it finds `pyproject.toml` and FastAPI, keeps functions and Pydantic models the project's
  way, runs `uv`/`pytest` only inside the container.
- **Go project:** it finds `go.mod`, keeps small packages, explicit errors and `context`, adds no dependency
  injection framework.
- **Next.js project:** `fe-developer` (or the tailored `nextjs-fe-developer`) respects server/client component
  boundaries of the installed version; `be-developer` owns route handlers and data access.
- **Vue project:** `fe-developer` uses the project's composables and store, not React patterns.

## Maintaining the master kit

Change `be-developer.md`, `fe-developer.md` and `stack-discovery/SKILL.md` here, in the master kit, only for
rules that hold in every project. Anything specific to one project goes in that project's copy. Run
`python3 -m unittest discover -s .tidi/tests` after a change; `test_agents.py` checks the agent files, their
config wiring, the Docker rules and the model defaults.

## What has and has not been verified

See [orc-design-and-evidence.md](orc-design-and-evidence.md), section "Specialist developers", for the tests that
were run and the capabilities that are written but not exercised.
