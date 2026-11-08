# Provenance: ponytail

- **Upstream:** https://github.com/DietrichGebert/ponytail, `skills/ponytail/SKILL.md`.
- **Commit:** `96608e078b2d5ea607c5c3b8b5a54d1c1fba6846` (`main` on 2026-11-08).
- **License:** MIT, Copyright (c) 2026 DietrichGebert.
- **How it was obtained:** read-only fetch with `gh api` into a temporary folder on 2026-11-08 (only
  `LICENSE` and `skills/`), then a file-by-file review, then a manual copy. No plugin, marketplace,
  hook, command, `npx` or install script was used or run.

## Review of the upstream `skills/` folder

None of these files contains a script or a network call, and none sends telemetry. Only prose.

| File | Bytes | Decision |
|---|---|---|
| `ponytail/SKILL.md` | 3,496 | Copied, with edits |
| `ponytail-review/SKILL.md` | 5,143 | Copied, no edits. Read-only; lists findings and changes no code |
| `ponytail-audit/SKILL.md` | 5,417 | Copied, no edits (vendored 2026-11-08 at the user's request). Read-only report |
| `ponytail-debt/SKILL.md` | 1,769 | Copied, no edits (vendored 2026-11-08 at the user's request). Read-only report; writes a ledger file only if asked |
| `ponytail-gain/SKILL.md` | 2,164 | **Left out:** a benchmark scoreboard for marketing, no working value |
| `ponytail-help/SKILL.md` | 3,188 | **Left out:** documents the plugin, hooks, the "band", a config file, auto-update and `npm install -g`, none of which exist in a vendored copy |
| `plugin.json` | 167 | **Left out:** plugin manifest |

The rest of the repo was **not fetched**: the hooks (`hooks/*.js`, a session mode tracker, a statusline and a
"band"), the plugin manifests for about 10 tools, install and uninstall scripts, benchmarks and images.

## Local edits (`ponytail/SKILL.md`)

1. **Description:** "Use on any coding task (writing, fixing, refactoring, reviewing, choosing dependencies)
   and when the user says …" became "Use when the user says … or when an agent's simplify phase invokes it".
   **Why:** the upstream trigger would switch every coding task in the repo into this mode.
2. **Body line:** "Active for the whole session until the user says "stop ponytail" or "normal mode".
   Switch level: `/ponytail lite|full|ultra`." became "Applies to the current task. The level comes from
   the argument (`lite`, `full` or `ultra`); default `full`." **Why:** the session-wide mode and level
   switching depend on upstream hooks and commands that weren't vendored.

To re-verify, fetch the same commit and `diff` it against this folder. The differences should be exactly
these two edits, plus this file.
