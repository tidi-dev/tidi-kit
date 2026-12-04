# Frontend development rules

Read by `fe-developer` (and `nextjs-fe-developer`, and `developer` on browser work) at start, and by the reviewer
for frontend changes. Format and status meanings: see `dev-rules.md`. Every rule in `dev-rules.md` applies as well.

- **R22 `candidate`** Whatever the API accepts must display and save back unchanged in the edit form (line breaks need
  a textarea, or a server rule that forbids them). *Check:* create it, open edit, change one other field, save, compare.
- **R23 `candidate`** No native `maxLength` or input type that applies a stricter rule than the API. Count characters
  the way the API does (UTF-16 units or code points, whichever the server uses).
- **R24 `candidate`** Long unbroken text wraps at 375 px. Test with maximum-length values, and pick a mutation that
  really breaks viewport containment (`white-space: nowrap` alone did not move the document width). *Why:* a
  100-character name overflowed the card; HRMS AUD-13, AUD-16.
- **R25 `candidate`** Where a requirement says "every field", show every field, and a test asserts each one.
- **R26 `candidate`** Layout and navigation tests render through the real layout, not a bare component. *Why:* HRMS
  AUD-13 (removing `AppShell` from the root layout left the test green). *Check:* that removal turns a test red.
- **R27 `candidate`** Do not render stored data blindly (for example an `<img src>`); check it on display, because
  another client may have written it.
- **R28 `candidate`** An edit form sends only the fields the user changed, and nothing when none changed; a requirement
  that says "save sends the whole record" is changed first. *Why:* HRMS AUD-1 (all three forms; the same-field case was
  still `not_fixed` in audit 2), BA note "AUD-1 versus AC-11.5". *Check:* open the form, change the record through the
  API, save a different field, read back: the API's value stays.
- **R29 `candidate`** The result of an async action (delete, load, save) is applied only to the view that started it.
  *Why:* HRMS review T2.1 item 1 (alert stays after a page change), then AUD-11 (the same gap after the fix).
  *Check:* a test resolves and rejects the pending call after navigating and asserts the new view is untouched.
