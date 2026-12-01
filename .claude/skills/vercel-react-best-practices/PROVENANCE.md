# Provenance: vercel-react-best-practices

- **Upstream:** https://github.com/vercel-labs/agent-skills, `skills/react-best-practices/` (upstream folder name; this folder uses the frontmatter `name`).
- **Commit:** `1a2c79d4e6c4a2283dc2c614b6538cbe1ed5ca62` (2026-10-27).
- **License:** MIT (per the upstream README and skill frontmatter).

## Local edits

None.

## On Cloudflare Workers

Every rule applies. The Workers adjustments (module state, no cross-request cache, no runtime `fs`, bundle budget) are in `cloudflare/references/react-on-workers.md`. A project's `CLAUDE.md` or `.claude/rules/*` may add its own.

## Upstream skills deliberately not installed

From the same commit: `web-design-guidelines` and `writing-guidelines` (fetch their instructions from an unpinned GitHub URL at runtime), `deploy-to-vercel`, `vercel-cli-with-tokens`, `vercel-optimize`, `react-view-transitions`, `react-native-skills`.
