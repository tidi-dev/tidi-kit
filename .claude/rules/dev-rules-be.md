# Backend development rules

Read by `be-developer` (and `developer` on server work) at start, and by the reviewer for backend changes.
Format and status meanings: see `dev-rules.md`. Every rule in `dev-rules.md` applies as well.

- **R15 `active`** Every field (enums too) has type, required, min and max, and trimming. Unknown properties are
  rejected. A type error is reported before a range error, in an order written once (`contract.md`). *Why:* four
  validation-parity rounds in Game Cards; HRMS BA-4, BA-12 (two texts, two orders), AUD-7 (padded `status`).
- **R16 `active`** Input the client controls (an id, a bad percent-escape in a path, an oversized, empty or zero-byte
  body, a lone surrogate, an unsupported encoding) returns 4xx, never 500. *Why:* v0 rule (Game Cards ids); HRMS BA-2,
  AUD-5, AUD-6, BA note after T1.2 (a Prisma 500). *Check:* a test with `abc`, a value past the integer range,
  `/x/%FF`, a body over the limit and `"a\ud800b"`.
- **R17 `candidate`** A URL field accepts only what a browser can load (absolute http or https that parses), and the
  rule is written once. *Why:* `http://-bad.com` and `localhost` URLs went different ways on the two layers.
- **R18 `candidate`** Pin versions that are known to work, install them for real, allow no prerelease among direct pins
  (list transitive ones in the plan). Scaffold output is checked against the plan. *Why:* an ESM-only scaffold and a
  Prisma major version the plan could not use; HRMS review T2.1 item 3 (three transitive prereleases in the lockfile).
- **R19 `candidate`** Every stage that can answer before a controller (CORS, id check, body parser, error filter) is in
  the order `contract.md` CO-n states, keeps the one error shape and the CORS header when it fails, and only accepted
  content types are parsed. *Why:* HRMS REV-1, REV-2, AUD-4, AUD-5, AUD-6. *Check:* per stage, a failing input from the
  allowed origin asserts status, body and allow-origin header together; swapping two stages turns one red.
- **R20 `candidate`** A list returns its rows and its total from one snapshot (one transaction), in every list service.
  *Why:* HRMS AUD-8 (the same two reads in three services). *Check:* a test inserts a row between the two reads.
- **R21 `candidate`** Server logs carry the route template, error class and database code, never raw error text or a
  stack with call arguments (a database client error can embed personal data). *Why:* HRMS REV T1.2 item 4, AUD-12
  (still open a round later). *Check:* a test causes a 500 and asserts the log holds none of the request values.
