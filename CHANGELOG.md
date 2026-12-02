# Changelog

## 2.2.1 (2026-12-02)

Removed
- The laptop dashboard (`dashboard/`, `docs/dashboard.md`) and its iTerm2 setup notes moved to their own project,
  `tidi-claude-watch`. Nothing in a project's copy of the kit depended on it. The `statusline` command stays in
  the kit; its short how-to is now in `docs/orc-guide.md`.

## 2.2.0 (2026-12-02)

Added
- Agents `be-developer` and `fe-developer`: backend and frontend specialists that work in any stack. They learn
  the framework from the project (new skill `stack-discovery`) instead of carrying framework rules.
  `be-developer` is Docker-first: dependencies, builds, migrations and tests run in containers, never on the
  host, with project-isolated compose naming and no destructive Docker cleanup without approval.
- `/orc` routing: the BA marks each task `backend`, `frontend` or `other`, and the lead starts only the
  developers needed. Direct contract messages between the two (`CT-n` ids) are described under "Specialist
  developers" in `team-protocol.md`.
- Config roles `be-developer` and `fe-developer` (Sonnet; Haiku for routine edits; Opus on escalation only).
- `docs/specialist-developers.md` and `.tidi/tests/test_agents.py`.

Changed
- The review gate and the Codex audit accept `be-developer` and `fe-developer` (and numbered copies) as
  developers. Nothing else about the gates changed.
- `developer` and `nextjs-fe-developer` keep working as before; `developer`'s description now points to the
  specialists, and `/orc` level 1 and 2 pick the developer that fits the task.

## 2.1.0 (2026-12-02)

Added
- `/orc`: one command that sizes a task (level 0 to 4) and runs the smallest safe workflow, from the lead
  fixing a typo alone to a team (PO, BA, developer, reviewer) that messages directly through Claude Code's
  Agent Teams, followed by an independent Codex audit. Control words: `status`, `messages`, `pause`,
  `resume`, `stop`.
- Agents `po`, `ba` and a stack-neutral `developer`. One shared message protocol
  (`.claude/skills/orc/references/team-protocol.md`).
- `.tidi/`: per-project config (`config.json`), the workflow ledger and quality gates (`tidi_local.py`), the
  hook that keeps messages inside the session's team and records them (`hook.py`), and the Codex audit
  runner (`codex_audit.py`). Python standard library only. Runtime state lives in `.tidi/runtime/` and is
  never copied or committed.
- Installer: `--update` (backs up, keeps files the project changed), `--rollback`, `--uninstall`, a per-project
  version record (`.tidi/KIT_VERSION`) and a fresh project identity.
- `dashboard/tidi`: an optional read-only terminal dashboard for the laptop, with an install script that
  refuses to overwrite another `tidi`.
- Docs: `docs/orc-guide.md`, `docs/dashboard.md`, `docs/orc-design-and-evidence.md`.

Changed
- `install.sh` now delegates to `install.py` and also copies `.tidi/`. An existing `.claude/settings.json` is
  **merged** (kit entries added, yours kept, previous file backed up, conflicts reported). Before, an existing
  settings file was left alone. `.tidi/` is added to the project's `.gitignore` next to `.claude/`.
- `.claude/settings.json`: adds `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, `crossSessionInbound: "refuse"`,
  a deny rule for `ListAgents`, and the kit's hooks. All earlier deny rules are unchanged.
- `tailor` and `nextjs-fe-developer`: a short section each on how to act as reviewer or developer on an `/orc`
  team. Their existing behaviour is unchanged.
- `codex-reviewer`: its Codex call now removes `OPENAI_API_KEY` and `CODEX_API_KEY` from the environment, so a
  review always runs on the ChatGPT login and never on a paid key.
- `/prompt`: one added line. A saved prompt file can be handed to `/orc <file>` instead of replying "yes".
  `/orc` reads the file as the request (`tidi wf start --request-file`), and the Codex audit checks the result
  against it. The two skills stay separate; `/orc` never runs `/prompt` by itself.

Unchanged
- `/kickoff`, `/make`, `/guard`, `/commit`, `/draft-commit`, every other existing skill and template.

## 2.0.0

- Business blueprint gate. See the git history for this and earlier versions.
