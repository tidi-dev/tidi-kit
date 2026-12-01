# Provenance: systematic-debugging

- **Upstream:** https://github.com/obra/superpowers, `skills/systematic-debugging/`.
- **Commit:** `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b` (2026-10-21, v7.0.1).
- **License:** MIT, Copyright (c) 2025 Jesse Vincent.

## Local edits

- `SKILL.md`: two `superpowers:` skill references changed to the local skill names.

## Review notes

- `find-polluter.sh` was reviewed: it iterates test files and runs `npm test <file>`. Run it only deliberately.

To re-verify, fetch the same commit and `diff` it against this folder. The differences should be exactly the edits above.
