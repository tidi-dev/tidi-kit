# Typography and colour

Type and colour are tokens first. Take the families, the scale and the palette from `DESIGN.md` and put each in a
custom property. These entries cover how to apply them so text stays readable at any size, theme or language.

- **TYPE-1** Set font sizes in `rem`, never in `px`, so the user's browser font-size setting still works. Keep the
  body at 1rem or more, and form controls at 16 px or more (below that, iOS Safari zooms the page on focus).

- **TYPE-2** Line height is a unitless number: about 1.5 for body text, 1.1 to 1.3 for headings. A length value
  (`24px`) does not follow the font size down the tree.

- **TYPE-3** Cap the line length of running text at about 60 to 75 characters: `max-inline-size: 65ch`. A
  full-width paragraph on a wide screen is hard to read.

- **TYPE-4** Balance short headings with `text-wrap: balance` (Widely available). Use `text-wrap: pretty` on body
  paragraphs only as an enhancement (Limited: no Firefox), and do not apply either to `*`, which costs layout time.
  Do not balance text inside a box with a background; the box keeps its width and shows a gap.

- **TYPE-5** Do not justify text. `text-align: justify` creates uneven gaps; if you must, add
  `hyphens: auto` and set `lang` on `<html>` so the browser knows the language. Use `overflow-wrap: anywhere` for
  URLs and identifiers.

- **TYPE-6** Use `font-variant-numeric: tabular-nums` in tables, prices and counters so digits line up, and
  right-align numeric columns.

- **TYPE-7** Load few fonts: one or two families and as few weights as the design uses. Self-host them, use
  `font-display: swap`, preload only the one or two files the first screen needs, and give the fallback font
  matching metrics (`size-adjust`, `ascent-override`; Newly available) so the swap does not shift the layout.
  Details in `performance.md`.

- **TYPE-8** Use `<em>` and `<strong>` only for meaning, and keep bold and italic rare: emphasis loses its value
  when it is everywhere. Do not set whole sentences in upper case; it is slower to read and a screen reader may
  spell it out.

- **TYPE-9** Define colours as role tokens (`--surface`, `--text`, `--text-muted`, `--border`, `--accent`,
  `--danger`), not as raw names (`--blue-500`). Components use the role. A theme is a second set of values for the
  same roles.

- **TYPE-10** Declare `color-scheme: light dark` on `:root` when the app supports both, so form controls, scrollbars
  and the default background follow the theme. Write the pair in one place with `light-dark()`. Both Widely
  available.

  Bad:

  ```css
  :root { --text: #111; }
  @media (prefers-color-scheme: dark) { :root { --text: #eee; } }
  ```

  Good:

  ```css
  :root { color-scheme: light dark; --text: light-dark(oklch(22% 0.01 85), oklch(92% 0.006 85)); }
  ```

  If the user can choose a theme, put the choice in a `data-theme` attribute or `color-scheme` on `:root` and keep
  following the system when they have not chosen.

- **TYPE-11** Derive hover, pressed and tinted states from the token with `color-mix()` instead of adding a new
  hex for each (`color-mix(in oklch, var(--accent) 88%, black)`). Widely available. Use `oklch()` when you pick
  colours by lightness, so a set of steps looks even.

- **TYPE-12** Contrast: body text 4.5:1 against its background, large text (about 24 px, or 19 px bold) and
  essential icons, borders of inputs and focus rings 3:1. Check each pair in both themes. Placeholder and disabled
  text still need to be readable where they carry meaning. Report the ratios you checked.

- **TYPE-13** Never carry meaning in colour alone: an error also has text and an icon, a required field also has
  a word or an asterisk with an explanation, a chart series also has a label or a pattern.

- **TYPE-14** Respect contrast and forced-colour settings. Do not remove borders that make a control visible; in
  `@media (forced-colors: active)` use system colours (`CanvasText`, `Highlight`) and keep an outline on focus.
  `@media (prefers-contrast: more)` can raise border and text contrast. Both Widely available.

- **TYPE-15** Dark mode is not an inversion. Lighten the surface to raise it, lower the accent's saturation, avoid
  pure white text on pure black, and re-check images and shadows (a dark shadow on a dark surface does nothing; use
  a border). Do not use a coloured glow to suggest depth.

- **TYPE-16** `theme-color` in `<meta>` and `color-scheme` in `<meta>` let the browser frame follow the app; set
  `theme-color` with a `media` attribute for each scheme.
