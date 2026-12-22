# Provenance: web-platform-guidance

This skill is the kit's own writing. It was designed after reading Google Chrome's `modern-web-guidance` skill and
copies none of its text, code or guide files.

- **Studied, not copied:** https://github.com/GoogleChrome/modern-web-guidance, `skills/modern-web-guidance/`, at
  commit `f86bda736bdb4cf7391e097b74adb0c2c8b700d0` (2026-12-14). License Apache-2.0.
- **What was taken as an idea:** a router `SKILL.md` over short topic guides; Do and Don't lines with a code example;
  three support tiers with a fallback for anything not widely available; a framework-adaptation section; a final
  check against the guides that were used.
- **What differs:** the upstream skill is a search tool that downloads a package with `npx` and returns guides from a
  corpus of about 200. This one is an offline index of 12 guides, so there is no network call and nothing to install.
  The guides are written for this kit's agents: they cite the kit's rules (`R1`, `R22`, `R23`, `R28` and others), defer
  to `DESIGN.md`, and add two guides the upstream skill has no counterpart for: `human-made-ui.md` (how to avoid a
  generated-looking interface, with a search command) and `ui-copy.md`.
- **Support data:** `guides/support.md` is generated from the Baseline data in the `web-features` npm package, version
  3.51.0 (published 2026-12-18), Apache-2.0. No tier in a guide comes from memory; each is a row in that table.

## Local edits

None: nothing here is a copy of upstream, so there is nothing to diff. To refresh the support table, follow
"Refreshing it" in `guides/support.md`.
