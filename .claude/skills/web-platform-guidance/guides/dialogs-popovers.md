# Dialogs, popovers and other overlays

The browser has an element for each kind of overlay, and each gives focus handling, `Esc`, top-layer stacking and
semantics for free. A hand-built overlay has to rebuild all of that and usually misses one part. Tiers: `dialog`
is Widely available; `popover` and `command`/`commandfor` are Newly available; `closedby` and anchor positioning
are Newly available and used as enhancements (`support.md`).

- **DLG-1** Choose by what the overlay does. It interrupts and blocks the page (a confirmation, a form, a
  sign-in): a modal `<dialog>`. It sits beside the page and the user keeps working (an inspector, a find bar): a
  `<dialog popover>` or a plain `popover`. It is a menu, a tooltip, a hover card or a toast: an element with the
  `popover` attribute, not a `<dialog>`. When unsure, take the modal.

- **DLG-2** Open a modal with `showModal()`, or declaratively with `command="show-modal"` and `commandfor` on a
  button. Do not open it with the `open` attribute or with `show()`; that gives a non-modal box with no inert page.
  Do not add `role="dialog"`, `aria-modal`, a focus trap, `inert` toggling or an `Esc` handler to a native modal:
  the browser already does each. Close with `<form method="dialog">` buttons or `command="close"`.

  ```html
  <button type="button" command="show-modal" commandfor="confirm">Delete</button>
  <dialog id="confirm" aria-labelledby="confirm-title">
    <h2 id="confirm-title">Delete “Q3 plan”?</h2>
    <p>This also removes its 12 comments.</p>
    <form method="dialog">
      <button value="cancel" autofocus>Keep</button>
      <button value="delete">Delete</button>
    </form>
  </dialog>
  ```

  `command`/`commandfor` is Newly available. Where it is missing, add one click handler that calls `showModal()`
  on `document.getElementById(button.getAttribute("commandfor"))`; test with
  `"commandForElement" in HTMLButtonElement.prototype`.

- **DLG-3** Name every dialog (`aria-labelledby` pointing at its heading) and put `autofocus` on the control the user
  should reach first: the first field in a form, and the safe action ("Keep", "Cancel") in a destructive
  confirmation. Do not write code to return focus on close; the browser returns it to the opener.

- **DLG-4** Read which button closed the dialog from `dialog.returnValue` in the `close` event, then set it back to
  `''` (an `Esc` close sets no value and a stale one would leak). Treat `''` as "dismissed". Use the `cancel` event
  to intercept `Esc` when there are unsaved changes, and tell the user why it stayed open.

- **DLG-5** `closedby="any"` adds click-outside to close, and `closedby="none"` leaves closing to the developer. It
  is Newly available; without it `Esc` and the phone back gesture still close a modal, so losing it only drops
  click-outside. Keep an unsaved-changes guard in the `cancel` handler, not in `closedby` alone.

- **DLG-6** A confirmation for a destructive action is a modal that names the thing and the effect (COPY-9), has
  the destructive button as a plain verb ("Delete"), and puts focus on the safe action. Do not move the buttons
  under the pointer after it opens, so a second click cannot confirm by accident. Use a modal only for a
  consequential action; for anything small, use an inline message or an undo toast.

- **DLG-7** Stop the page scrolling behind a modal with `overscroll-behavior: contain` on the dialog and on
  `::backdrop` (Limited: no Safari, so it is an enhancement), not with `position: fixed` on `body`, which resets
  the scroll position. Do not set `display` on `dialog` without scoping it to `dialog[open]`, or it stays visible
  closed.

- **DLG-8** A `popover` opens from a button with `popovertarget`. The default (`auto`) closes on `Esc` and on a
  click outside and closes other auto popovers; `manual` stays until closed. It renders in the top layer, so it
  needs no `z-index` and is not clipped by `overflow: hidden`. Give a non-modal panel a visible close button.

  ```html
  <button type="button" popovertarget="more">More</button>
  <nav id="more" popover aria-label="More links"><a href="/about">About</a></nav>
  ```

- **DLG-9** Position a popover under its trigger with anchor positioning where available (`position-anchor`,
  `position-area`), behind `@supports` (CSS-17). The fallback is a popover placed by plain CSS in a sensible spot,
  not a script that measures rectangles.

- **DLG-10** A navigation menu is a button with `aria-expanded` that shows a list of links, not `role="menu"`. Use
  `role="menu"` and arrow-key handling only for an application-style menu of commands, and then follow the ARIA
  Authoring Practices pattern exactly. A menu item that navigates is an `<a>`.

- **DLG-11** A tooltip adds a name or a hint; it never holds information the user needs to finish a task, because
  a touch user cannot hover. Show it on focus as well as on hover, keep it visible while the pointer is on it, let
  `Esc` dismiss it, and link it with `aria-describedby`. WCAG 1.4.13.

- **DLG-12** A toast or status message lives in a live region that is already in the page before the text arrives:
  `role="status"` for a normal message, `role="alert"` only for an error. Do not auto-dismiss an error or a
  message that holds an action; give a timed one at least five seconds and pause it on hover and focus. Do not
  stack toasts over the controls the user is using.

- **DLG-13** Do not use `alert()`, `confirm()` or `prompt()`. They block the thread, cannot be styled or tested
  well, and some browsers suppress them.

- **DLG-14** In a component framework, render the `<dialog>` element always and open it from a ref with
  `showModal()` when the state says so. Do not mount it with `open` set, which makes it non-modal. Mirror the
  state back from the `close` event so `Esc` and the form buttons keep the state right. An `id` that links the
  opener to the dialog comes from the framework's id generator (SKILL.md, "Adapting a guide").
