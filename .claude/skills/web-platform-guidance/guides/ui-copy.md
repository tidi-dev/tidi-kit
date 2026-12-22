# UI copy

The words in an interface are part of its look. Generated text has a recognisable voice: upbeat, vague, full of
big verbs. Write the way a careful colleague would explain the product to someone who is busy. Terms the project
fixes (the "Domain terms" in the agent profile, `DESIGN.md` section 6) override this guide.

- **COPY-1** A button says what will happen, as a verb and its object: "Save changes", "Delete project", "Invite
  teammate". Not "Submit", "OK", "Yes", "Click here" or "Get started" when the next step is specific.

  Bad:

  ```tsx
  <Button>Submit</Button>
  ```

  Good:

  ```tsx
  <Button>Save changes</Button>
  ```

- **COPY-2** An error says what happened and what the user can do, in plain words, next to the field or action it
  belongs to. No "Oops!", no bare "Something went wrong", no blame ("You entered an invalid value"), no raw server
  text or codes. Show the server's own message when the API supplies one for the field (R11).

  Bad: "Oops! Something went wrong. Please try again later."
  Good: "Could not save. The name is already used by another project. Choose a different name."

- **COPY-3** An empty state says what belongs here and offers the one action that fills it. One or two short
  sentences. No illustration or cheerful paragraph by habit.

  Bad: "Nothing to see here yet! Start your journey by adding your first item."
  Good: "No invoices yet. Create an invoice to see it here." (with a "Create invoice" button)

- **COPY-4** Use sentence case for headings, buttons and menu items ("Account settings"), not Title Case On Every
  Heading. Pick one and keep it across the app.

- **COPY-5** Leave out words that sell instead of tell: seamless, effortless, unlock, elevate, supercharge,
  empower, leverage, streamline, revolutionize, cutting-edge, robust, game-changing, delve, "all-in-one". Say the
  concrete thing the feature does. "AI-powered" is a label only when it tells the user something they act on.

- **COPY-6** No exclamation marks in product text, except where the user did something that deserves one. No emoji
  in labels, headings, toasts or errors. No "Welcome back, Sam 👋" banner on an app screen.

- **COPY-7** Do not use the em dash as everyday punctuation in UI text. A full stop, a comma or a colon does the
  same job and reads as written by a person. Do not write taglines as a triplet ("Fast, secure, and reliable").

- **COPY-8** Do not repeat the heading as the first sentence under it, and do not explain a control that is
  already clear. Helper text is for a format, a limit or a consequence the label cannot carry.

- **COPY-9** A confirmation names the thing and the effect, and its button repeats the action. "Delete 'Q3 plan'?
  This also removes its 12 comments." with "Delete" and "Keep". Not "Are you sure?" with "Yes" and "No".

- **COPY-10** Loading text names what is loading: "Loading invoices". No "Please wait while we fetch your amazing
  data". Show it only if the wait is long enough to notice (see `motion.md`).

- **COPY-11** Numbers and dates are specific and formatted for the user's locale with `Intl` (see `js-platform.md`).
  "3 of 10 tasks done", not "Making great progress". Relative times ("2 hours ago") carry the full date in a
  `title` or `<time datetime>`.

- **COPY-12** Use one word for one thing across the whole app. Do not alternate between "project", "workspace" and
  "space" for the same object, or between "delete", "remove" and "discard" for the same action.

- **COPY-13** Write for the smallest width. A label that only fits on a desktop screen is too long; keep button
  text to two or three words and let a longer one wrap instead of truncating a word the user needs. Truncate with
  an ellipsis only where the full text is available on focus or hover, and never truncate an error.

- **COPY-14** Placeholder text is a hint at an example, never the label (`forms.md`). Do not fill inputs with
  "John Doe" or "name@example.com" unless the example teaches the format.

## Tells to search for

Run on the files you changed. A hit is a prompt to rewrite the string, not proof of a defect.

```sh
git grep --untracked -niE "seamless|effortless|unlock|elevate|supercharge|empower|leverage|streamline|revolutioni[sz]e|cutting-edge|game-chang|oops|something went wrong|welcome back|get started|lorem ipsum" -- "*.tsx" "*.jsx" "*.vue" "*.svelte" "*.html" "*.json" "*.md"
```

Skip a hit that is a code identifier, a test name or a quoted requirement.
