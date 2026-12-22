# Accessibility

The target is WCAG 2.2 AA unless `DESIGN.md` says stricter. A test and a keyboard pass find real defects; a tool
run finds only part of them, so never write "accessible" or "WCAG compliant" for something nobody tested.
The kit's baseline (16 px inputs, 44 px targets, AA contrast, labels, visible focus, reduced motion) still applies.

- **A11Y-1** Use the element that already means the thing: `<header>`, `<nav>`, `<main>`, `<footer>`, `<button>`,
  `<a>`, lists for lists, `<table>` for data. Give each page one `<main>`. Semantics first, ARIA second.

- **A11Y-2** One `<h1>` per page that names it, then headings in order without skipping a level. Pick the level for
  the outline, then style it for looks. Do not use a heading for a bigger font or a `<div>` for a heading.

- **A11Y-3** Every control has an accessible name. A visible `<label>` is first choice, then the visible text of the
  control, then `aria-label` (only when nothing is visible). If the name is `aria-label`, include the visible text
  in it ("Search" visible, `aria-label="Search products"`). Query by role and name in tests; a missing name fails
  the query.

- **A11Y-4** Never remove the focus outline without a replacement. Style `:focus-visible` with a 2 px or thicker
  outline and an offset, and 3:1 contrast against both the control and its surroundings. Widely available. The
  pointer does not show the ring on a click and the keyboard does, so the default behaviour is right.

- **A11Y-5** A focused element is not covered by something fixed. Give anchors `scroll-margin-top` and the scroller
  `scroll-padding-top` equal to a sticky header (CSS-11), and keep a non-modal panel from sitting on the controls
  beneath it (WCAG 2.2, 2.4.11).

- **A11Y-6** Manage focus when the view changes under the user. After a route change, move focus to the new page's
  `<h1>` (with `tabindex="-1"`) or announce the new title. After an error on submit, move to the first invalid field or
  the summary (FORM-10). After removing the focused item, move to a neighbour (CMP-9). A modal returns focus to its
  opener by itself (DLG-3).

- **A11Y-7** Everything works with the keyboard alone: reach it with `Tab`, use it with `Enter`, `Space` and arrows,
  leave it with `Esc` where it opens. `tabindex` is `0` or `-1`; a positive value breaks the order. Do not
  reorder visually with CSS in a way that contradicts the DOM order. No keyboard trap. Custom widgets follow the
  ARIA Authoring Practices pattern completely or are replaced with a native element.

- **A11Y-8** A message that appears without a focus change is announced through a live region that already exists in
  the page. `role="status"` (polite) for results and confirmations; `role="alert"` (assertive) for errors that need
  attention now. Insert text into the existing region; do not create the region and its text in one step, since it may
  not be announced. Do not announce every keystroke or a loading spinner's frames.

- **A11Y-9** Targets are at least 44 by 44 CSS px in this kit (WCAG 2.2 asks for 24 at the least). A small icon gets
  padding, not a larger icon. Keep neighbouring targets apart.

- **A11Y-10** Every `<img>` has `alt`: a short description of its purpose, or `alt=""` when it is decoration. Do not
  start with "image of". An inline SVG that means something has a `<title>` or `aria-label` and `role="img"`; a
  decorative one has `aria-hidden="true"` and `focusable="false"`. A chart has a text summary or a table with the
  same data, and never relies on colour alone (TYPE-13).

- **A11Y-11** The first rule of ARIA: use none when a native element will do. Do not add a `role` the element
  already has. Do not put `aria-hidden="true"` on anything focusable. An `aria-*` attribute that names a state
  (`aria-expanded`, `aria-pressed`, `aria-current`, `aria-invalid`) is updated whenever the state changes, in the same
  code path.

- **A11Y-12** Make the page behind a custom overlay unreachable with `inert` (Widely available), not by trapping
  focus in script. Hide something from everyone with `hidden` or `display: none`; hide it from assistive technology
  only with `aria-hidden`, and never both ways around.

- **A11Y-13** Set `<html lang>`, and `lang` on a passage in another language. Give each route a distinct `<title>`
  and update it on a client-side route change.

- **A11Y-14** Content works at 200 % text size and reflows without sideways scrolling at 320 CSS px wide (WCAG 1.4.4
  and 1.4.10). No `user-scalable=no` and no `maximum-scale` in the viewport meta. Keep layouts working when line
  height, letter spacing and word spacing are raised (CSS-7).

- **A11Y-15** Anything done by dragging also has a button or key way to do it (WCAG 2.5.7): a "Move up" and "Move
  down" for a sortable list, a text field next to a slider.

- **A11Y-16** Do not block paste in a password or code field, and do not require the user to retype a value the
  system already holds (WCAG 3.3.7, 3.3.8). Let a password manager work (FORM-12).

- **A11Y-17** Do not set a time limit the user cannot extend, flash content more than three times a second, or
  start sound or motion on load. Offer pause for anything that moves for more than five seconds.

- **A11Y-18** In the hand-off, list what you tested and how: roles and names asserted in the component test, a keyboard
  path asserted, contrast ratios computed. List separately what you did not: a screen-reader pass, a real
  browser, zoom, forced colours.
