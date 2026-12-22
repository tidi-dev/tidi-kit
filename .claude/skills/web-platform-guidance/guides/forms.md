# Forms

A form is a promise that the user can finish a task. Native controls already supply the keyboard behaviour,
autofill, validation hooks and mobile keyboards; replace one only with a reason. The server decides what is valid
(R11); the client shows its messages and adds only trivial checks. Rules R1, R22, R23 and R28 in
`.claude/rules/dev-rules*.md` apply to every form.

- **FORM-1** Use a real `<form>` with `<button type="submit">`. Enter submits it, and the browser handles it. Give
  every other button in the form `type="button"`, or it submits too. A control is a `<button>`, `<input>`,
  `<select>` or `<textarea>`, never a clickable `div`. Name the submit button for the action ("Save changes").

- **FORM-2** Every field has a visible `<label>` joined by `for` and `id`, placed above the control. A placeholder
  is not a label: it disappears when the user types. Put a format rule or a limit in persistent helper text,
  linked with `aria-describedby`. Mark required fields with the word "required" or an explained asterisk, and use
  the `required` attribute.

  ```html
  <label for="email">Email</label>
  <input id="email" name="email" type="email" autocomplete="email" required aria-describedby="email-hint">
  <p id="email-hint">We send the receipt here.</p>
  ```

- **FORM-3** Choose the control by the number of options. One yes-or-no is a checkbox. Two to five exclusive
  choices are radio buttons in a `<fieldset>` with a `<legend>`, so all are visible. Six or more are a `<select>`.
  A long or searchable list is `<input list>` with a `<datalist>`, or the project's combobox. Use `type="date"` and
  its relatives for dates (Widely available).

- **FORM-4** Set the input type and hints for the data: `type="email"`, `type="tel"`, `type="url"`, plus
  `autocomplete` tokens (`email`, `given-name`, `current-password`, `new-password`, `one-time-code`),
  `inputmode` (`numeric`, `decimal`) and `enterkeyhint` (`next`, `done`, `search`). Widely available. Turn off
  `autocapitalize`, `autocorrect` and `spellcheck` on identifiers (usernames, codes, URLs), not on free text.

- **FORM-5** Do not use `type="number"` for things that are not quantities: card numbers, postcodes, phone
  numbers, one-time codes. It strips leading zeros and adds a spinner. Use `type="text"` with
  `inputmode="numeric"`. Keep a one-time code in one field with `autocomplete="one-time-code"`; do not split it
  into six boxes that move focus.

- **FORM-6** Do not apply a stricter rule on the client than the API applies (R23). No native `maxLength`, `min`,
  `max` or `pattern`, and no input type that rewrites the value, unless the API enforces exactly that. If the
  server counts UTF-16 units and you count characters, a pasted emoji disagrees. Put the limits in the one spec
  table (R1) and test the boundary on both sides.

- **FORM-7** Whatever the API accepts must display and save back unchanged (R22). Use a `<textarea>` for any field
  where line breaks are allowed. Do not trim, collapse or re-case a value on display. Open the edit form, change
  a different field, save, and compare the record.

- **FORM-8** An edit form sends only the fields the user changed, and sends nothing when none changed (R28).
  Compare each field with the value the form was loaded with, not with a fresh read.

- **FORM-9** Validate after the user has interacted, not while they are still typing in a pristine field. `:user-invalid`
  matches a field only after the user has left it or tried to submit, so you style the error without script. Widely
  available.

  ```css
  input:user-invalid { border-color: var(--danger); }
  input:user-invalid + .error { display: block; }
  ```

- **FORM-10** Show an error next to its field, in text, joined with `aria-describedby`, and set `aria-invalid="true"`
  on the field. Remove both once the value is valid. On submit with errors, put a short summary at the top that
  links to each field, and move focus to the first invalid field or to the summary. Do not rely on colour (TYPE-13).
  Announce a message that appears later through a live region (A11Y-8).

- **FORM-11** Do not disable the submit button because the form is incomplete: the user cannot learn why. Leave it
  active and show what is missing on submit. While a request is in flight, ignore a second submit (a pending flag,
  or `aria-disabled`), keep focus where it is, and say what is happening. Keep what the user typed after a failed
  submit.

- **FORM-12** Never block paste, and never turn off `autocomplete` on a login, password or code field. Password
  managers and one-time-code autofill depend on them. A show-password control is a `<button type="button">` with
  `aria-pressed`, not a changing icon alone.

- **FORM-13** Do not submit on `Enter` while the user is composing text with an input method (Chinese, Japanese,
  Korean). Check `event.isComposing` in a custom key handler; a native form already handles this.

- **FORM-14** Do not submit or navigate when a `<select>`, radio or checkbox changes unless the control is a filter
  whose result the user expects at once, and then say so in the label. Group related controls with `<fieldset>`;
  do not use `<fieldset>` for decoration.

- **FORM-15** A textarea that grows with its content can use `field-sizing: content` (Newly available; falls back to
  a fixed size with scrolling, which still works). Do not disable resizing without another way to see all the text.

- **FORM-16** A destructive submit asks first (`dialogs-popovers.md`, DLG-6). A submit that changes data the user
  cannot get back says so on the button.

- **FORM-17** After a successful save, land the user somewhere that shows the result (R4), and move focus to the new
  heading or to a status message. Read the data back in the test and compare.
