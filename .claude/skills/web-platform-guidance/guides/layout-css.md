# Layout and CSS

Use the layout engine instead of measuring in script. Tiers: see `support.md`. Everything marked "Widely" below is
safe without a fallback. Long text and narrow screens are the usual failure, so test at 375 px with the longest
value the API accepts (R24).

- **CSS-1** Build layouts that adapt to their content before you add breakpoints. A grid that fills the width with
  as many columns as fit needs no media query.

  Bad:

  ```css
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); }
  @media (max-width: 900px) { .grid { grid-template-columns: repeat(2, 1fr); } }
  @media (max-width: 600px) { .grid { grid-template-columns: 1fr; } }
  ```

  Good:

  ```css
  .grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fill, minmax(min(100%, 16rem), 1fr)); }
  ```

  The `min(100%, 16rem)` stops a column from being wider than the screen at 320 px.

- **CSS-2** Size a component by the space it is given, not by the screen. Put `container-type: inline-size` on its
  wrapper and use `@container (min-width: 30rem)` inside. Keep media queries for page-level choices (the
  navigation pattern, the number of page columns). A container cannot query itself: the queried element is the
  wrapper, the styled elements are inside it. Widely available.

- **CSS-3** Text that comes from a user or an API can be any length. Give a flex or grid child that holds text
  `min-width: 0`, and give the text `overflow-wrap: anywhere` (or `break-word` where a word may not break inside a
  table cell). Without them a 100-character name pushes the page wider than the screen. Check with a real long
  value, not `white-space: nowrap`, which did not move the document width in an earlier audit.

  ```css
  .row { display: flex; gap: .75rem; }
  .row > .name { min-width: 0; overflow-wrap: anywhere; }
  ```

- **CSS-4** Use `dvh` or `svh` for full-height areas on phones, not `vh`, which ignores the browser toolbar:
  `min-height: 100dvh`. Use `min-height`, so content that is taller still grows the page. Widely available.

- **CSS-5** Write direction-neutral properties: `margin-inline`, `padding-block`, `inset-inline-start`,
  `text-align: start`, `border-inline-end`, `inline-size`. They cost nothing and make a right-to-left language work
  later. Widely available.

- **CSS-6** Use `gap` for space between siblings, not margins on children. Use `aspect-ratio` for a fixed shape, with
  `object-fit: cover` on the image. Do not use the padding-top hack.

- **CSS-7** Do not set a fixed `height` on anything that holds text (a button, a badge, a card, a tab). Set
  `min-block-size`. A fixed height clips the text when the user enlarges the font or the label gets longer.

- **CSS-8** Style a parent from its child's state with `:has()` (for example a field wrapper when its input is
  invalid) instead of toggling a class from script. Keep the selector short and anchored (`.field:has(:user-invalid)`),
  not `:has()` on `body`. Widely available.

- **CSS-9** Use `@layer` to put the order of the cascade in one place (`reset, tokens, base, components,
  utilities`), and native nesting for readability, no more than three levels deep. Do not use `!important` to win a
  specificity fight; move the rule to a later layer. Both Widely available.

- **CSS-10** Align the insides of cards in a row with subgrid (`grid-template-rows: subgrid; grid-row: span 3`) so
  titles, bodies and actions line up, instead of fixed heights. Widely available.

- **CSS-11** Prefer `position: sticky` to a scroll listener. When a sticky header exists, set `scroll-margin-top`
  on anchor targets and `scroll-padding-top` on the scroller, so a focused or linked element is not hidden behind
  it (WCAG 2.2 "Focus Not Obscured"). Reserve scrollbar space with `scrollbar-gutter: stable` where content
  appears and disappears (Newly available; harmless where unsupported).

- **CSS-12** On notched phones, pad fixed bars with `env(safe-area-inset-bottom)` and set `viewport-fit=cover` in the
  viewport meta tag. Widely available.

- **CSS-13** Colours, spacing, radius and type sizes are custom properties named after their role in `DESIGN.md`
  (`--surface`, `--space-4`), defined once on `:root`. A hex value or a pixel size typed inside a component is a
  defect unless it is a one-off with a reason in a comment. Use `@property` only where a token must animate
  (Newly available).

- **CSS-14** Do not fight `z-index`. A `<dialog>`, a `popover` and the top layer sit above everything with no
  value. For the rest keep a short named scale (`--z-sticky`, `--z-toast`) in the tokens, and never write
  `z-index: 9999`.

- **CSS-15** Media must not break the layout: `img, video { max-inline-size: 100%; block-size: auto; }`, and give
  every image `width` and `height` attributes (or `aspect-ratio`) so the browser reserves its space.

- **CSS-16** Use `individual transform properties` (`translate`, `rotate`, `scale`) when one animation must change
  only one of them. Widely available.

- **CSS-17** Put a Newly or Limited feature behind `@supports`, and make the unsupported case a complete layout,
  not a broken one.

  ```css
  .tooltip { position: absolute; inset-block-start: 100%; }
  @supports (anchor-name: --a) {
    .tooltip { position-anchor: --trigger; position-area: block-end; inset: auto; }
  }
  ```
