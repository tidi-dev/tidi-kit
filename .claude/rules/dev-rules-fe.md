# Frontend development rules

Read by `fe-developer` (and `nextjs-fe-developer`, and `developer` on browser work) at start, and by the reviewer
for frontend changes. Format and status meanings: see `dev-rules.md`. Shared rules G1 to G9 apply as well.

- **F1 `candidate`** Whatever the API accepts must display and save back unchanged in the edit form (line breaks need
  a textarea, or a server rule that forbids them). *Check:* create with the awkward value, open edit, save, compare.
- **F2 `candidate`** No native `maxLength` or input type that applies a stricter rule than the API. Count characters
  the way the API does (UTF-16 units or code points, whichever the server uses).
- **F3 `candidate`** Long unbroken text wraps at 375 px. Test with maximum-length values. *Why:* a 100-character name
  overflowed the card.
- **F4 `candidate`** Where a requirement says "every field", show every field, and a test asserts each one.
- **F5 `candidate`** Layout and navigation tests render through the real layout, not a bare component.
- **F6 `candidate`** Do not render stored data blindly (for example an `<img src>`); check it on display, because
  another client may have written it.
