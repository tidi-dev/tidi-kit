# Backend development rules

Read by `be-developer` (and `developer` on server work) at start, and by the reviewer for backend changes.
Format and status meanings: see `dev-rules.md`. Shared rules G1 to G9 apply as well.

- **B1 `candidate`** Every field has type, required, min and max, and trimming. Unknown properties are rejected.
  A type error is reported before a range error. *Why:* four validation-parity rounds in the demo.
- **B2 `candidate`** An id that is non-numeric or out of range returns 400 or 404, never 500.
  *Check:* a test with `abc` and a value past the integer range.
- **B3 `candidate`** A URL field accepts only what a browser can load (absolute http or https that parses), and the
  rule is written once. *Why:* `http://-bad.com` and `localhost` URLs went different ways on the two layers.
- **B4 `candidate`** Pin versions that are known to work, install them for real, allow no prerelease. Scaffold output
  is checked against the plan. *Why:* an ESM-only scaffold and a Prisma major version the plan could not use.
