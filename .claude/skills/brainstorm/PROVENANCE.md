# Provenance: brainstorm

- **Upstream:** https://github.com/obra/superpowers, `skills/brainstorm/` (the upstream skill was imported as prose only).
- **Commit:** `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b` (2026-10-21, v7.0.1).
- **License:** MIT, Copyright (c) 2025 Jesse Vincent.
- **Rebuilt:** 2026-11-30 (renamed; the old folder name is gone).

## Not copied

- `scripts/`: a local Node server with a browser telemetry beacon to primeradiant.com.
- `visual-companion.md`.

## Local rewrite

The current `SKILL.md` and `builder-check-prompt.md` are a shorter rewrite (265 to 71 lines), mostly in new wording.
A few Superpowers sentences remain close to the original, mainly in `builder-check-prompt.md`. They keep the
Superpowers method (look first, one question at a time, approaches in their own message, playback, builder check,
hard gate), move the scope check up front, and add concrete trade-off dimensions and a simplest-option rule. Those
come from a local comparison that is not in the repo. No text from other projects was copied.

## tidi-kit edits

- Design doc at `plans/<YYMMDD-HHMM>-<topic>/design.md`, not committed. The handoff names the local `writing-plans` skill.
- The UI choices step feeds `.claude/templates/DESIGN.template.md` §2.
- The project design doc starts from `writing-plans/templates/design.md`.
- Added a "Read first" section: if `BLUEPRINT.md` exists at the git root, read it before anything else.
- Added one line: when `blueprint-gate` calls in question-only mode, ask only its batch and skip the design doc.
