# Common components

For the usual parts of an interface, the native element or the simplest correct pattern first. If the project
already has a component for the job, use it (SKILL.md, Precedence) and apply these entries only to check it.
Overlays are in `dialogs-popovers.md`; forms in `forms.md`.

- **CMP-1** A link goes somewhere (`<a href>`); a button does something (`<button>`). Do not use `<a href="#"
  onClick>` for an action or `<button onClick={navigate}>` for a page change. A link opened in a new tab keeps
  working, shows its address on hover and is announced as a link.

- **CMP-2** An accordion is `<details>` and `<summary>`, with the same `name` on several to make them exclusive
  (Newly available; without `name` they open independently, which is a correct fallback). No ARIA and no script
  are needed. Keep the summary text short and do not put interactive controls inside it.

  ```html
  <details name="faq" open><summary>Can I export my data?</summary><p>Yes, from Settings.</p></details>
  <details name="faq"><summary>How do I cancel?</summary><p>Open Billing and choose Cancel.</p></details>
  ```

- **CMP-3** Navigation is a `<nav aria-label="Main">` holding a list of links. Mark the current page with
  `aria-current="page"` and style `[aria-current="page"]`. Provide a "Skip to content" link as the first focusable
  item when there is a repeated header. Keep top-level items to five or fewer on a bottom bar. Put the current
  location in the URL, so back, reload and a shared link work.

- **CMP-4** Tabs are for switching views of one object, and when each tab has its own address the tabs are links
  (CMP-3), not a `role="tablist"`. A real tablist needs `role="tab"`, `aria-selected`, `aria-controls`, roving
  `tabindex` and arrow, `Home` and `End` keys, exactly as the ARIA Authoring Practices describe; build it only when
  the panels share one URL. Never use `role="tablist"` for navigation.

- **CMP-5** A data table is a real `<table>` with `<caption>` or an `aria-label`, `<th scope="col">` and row
  headers where they exist. Right-align numbers and use `tabular-nums` (TYPE-6). On a narrow screen either let
  the table scroll sideways inside a wrapper that is focusable (`tabindex="0"`, `role="region"`, `aria-label`) or
  restack rows as blocks with the header text repeated; do not shrink the font to fit. A sortable column header
  holds a `<button>` and sets `aria-sort` on the `<th>`.

- **CMP-6** A card has one main action. Make the heading link the target and extend its hit area with
  `a::after { content: ""; position: absolute; inset: 0 }` on a `position: relative` card, so the whole card is
  clickable and still one link. Do not wrap the card in a link that holds other links or buttons, and do not make
  a `<div>` with an `onClick` the card's action.

- **CMP-7** Every view that loads data shows four states, each designed: loading, loaded, empty, error. The error
  state names the problem and offers a retry. A request that arrives after the user left the view changes nothing
  in the new one (R29). Cover the four in tests.

- **CMP-8** A skeleton stands in for content whose shape you know and has the same size, so the page does not
  shift when data arrives. A spinner stands in for an unknown wait and appears only after about 300 ms (MOTION-8).
  For a long task use `<progress>` with a value, and show what is happening in words.

- **CMP-9** After an action that removes or adds an item, say what happened (a status message, DLG-12) and move
  focus somewhere sensible: the next item, the list heading, or the new item. A deleted item that held focus
  leaves the keyboard user at the top of the page otherwise.

- **CMP-10** An icon-only button has an accessible name (`aria-label`, or visually hidden text) and a hit area of
  at least 44 px. The icon itself is `aria-hidden="true"`. A toggle button sets `aria-pressed`; a switch is
  `<input type="checkbox" role="switch">` with a label.

- **CMP-11** A copy button calls `navigator.clipboard.writeText()` from a click (it needs a secure context and a user
  action), handles the rejection, and confirms in a live region ("Copied") that goes away by itself. Do not change
  only an icon.

- **CMP-12** Breadcrumbs are `<nav aria-label="Breadcrumb">` with an ordered list; the last item is the current page
  with `aria-current="page"`. Show them only when the hierarchy is more than two levels deep.

- **CMP-13** Pagination or a "Load more" button for a list whose size the user cares about; infinite scroll only
  when position does not matter. Whatever you choose, the total and the rows come from one snapshot (R20), the
  focus stays where it was when more rows load, and the footer stays reachable.

- **CMP-14** Show a date or a time in a `<time datetime="...">` element, so the machine value and the human text
  both exist. Format with `Intl` (JS-3).

- **CMP-15** A badge or tag is text, not an icon: it holds a word. Use it to mark a state the user must scan for, not
  as decoration (LOOK-11).
