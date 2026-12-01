# Provenance: writing-skills

- **Upstream:** https://github.com/obra/superpowers, `skills/writing-skills/`.
- **Commit:** `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b` (2026-10-21, v7.0.1). This is the same pin as the
  other vendored Superpowers skills.
- **License:** MIT, Copyright (c) 2025 Jesse Vincent.
- **How it was obtained:** read-only fetch with `gh api` into a temporary folder on 2026-11-08, then a
  file-by-file review, then a manual copy. No plugin, marketplace, `npx skills add`, hook or script was used
  or run.

## Review

All 10 upstream files (109,209 bytes) were read before copying. None makes network calls, sends telemetry,
installs anything, or tells the agent to fetch content at run time.

| File | Bytes | Decision |
|---|---|---|
| `SKILL.md` | 16,738 | Copied, with edits |
| `references/anthropic-best-practices.md` | 46,197 | Copied, with edits |
| `references/testing-skills-with-subagents.md` | 12,557 | Copied, with edits |
| `references/discovery.md` | 7,616 | Copied, with edits |
| `references/persuasion-principles.md` | 5,901 | Copied, no edits |
| `references/graphviz-conventions.dot` | 5,970 | Copied, no edits |
| `references/CLAUDE_MD_TESTING.md` | 5,423 | Copied, no edits. Its `~/.claude/skills/` mentions are example text inside test variants. |
| `references/bulletproofing.md` | 2,577 | Copied, with edits |
| `references/flowcharts.md` | 1,262 | Copied, with edits |
| `render-graphs.js` | 4,968 | **Not copied.** Reviewed and safe: it runs only the local Graphviz `dot` binary with `execFileSync` and writes SVGs into `<skill>/diagrams/`, with no network calls. It's an optional visual helper and not needed. |

## Local edits

1. **`SKILL.md`:**
   - **Paths:** the "personal skills live in `~/.claude/skills/`" paragraph and its links to `../using-superpowers/references/*` (not vendored) became a note that skills here are per-repo in `.claude/skills/`.
   - **Skill names:** two `superpowers:test-driven-development` references became the local `test-driven-development`.
   - **Deployment checklist:** "Commit skill to git and push to your fork" and "Consider contributing back via PR" became two steps: record vendored content in the skill's own `PROVENANCE.md`, and commit only when asked, on a branch with a PR.
2. **`references/testing-skills-with-subagents.md`:** one `superpowers:test-driven-development` became `test-driven-development`.
3. **`references/discovery.md`, `flowcharts.md`, `bulletproofing.md`:** "Part of superpowers:writing-skills" became "Part of writing-skills".
4. **`references/discovery.md`:** in the two cross-reference examples, `superpowers:` names became the local skill names.
5. **`references/flowcharts.md`:** the `render-graphs.js` usage became a note that it wasn't vendored, with a manual `dot -Tsvg` alternative.
6. **`SKILL.md` (tidi-kit 1.0.1):** a one-paragraph "Scope (local note)" after the iron law's "Delete means delete", limiting deletion to untested skill text written in the current task. The examples of the same wording in `references/` are left as upstream wrote them.
7. **`references/anthropic-best-practices.md`:** three `<img src="https://mintcdn.com/…">` tags were removed, so viewing the file never loads remote images. Plain-text documentation links were kept; they are not fetched automatically.

To re-verify, fetch the same commit into a temporary folder and `diff -r` it against this folder. The
differences should be exactly the edits above, plus this file.
