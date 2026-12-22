# Human-made UI: avoid the generated look

A generated interface is not ugly. It is generic: every choice is the default, so it could belong to any product.
The tells below all come from one habit, taking the first common answer without a reason. The cure is the same
every time: each visual choice traces to a `DESIGN.md` token or to something the content needs. A choice with no
trace is a default, and a default is the tell.

`DESIGN.md` wins over this guide. Where it names a font, radius, shadow or motion, use it, even if it is on the
list below. Where it is silent, follow the entries.

- **LOOK-1** One accent colour, used for actions, links and focus only; neutrals do the rest. No violet, indigo or
  blue-to-purple scheme because it is the common one. Tint the neutrals a few degrees toward the accent's hue
  instead of using flat grey, and use near-black text on a near-white surface rather than `#000` on `#fff`.

  Bad:

  ```css
  .hero { background: linear-gradient(135deg, #6366f1, #a855f7); color: #fff; }
  ```

  Good:

  ```css
  :root { --surface: oklch(98.5% 0.004 85); --text: oklch(22% 0.01 85); --accent: var(--brand); }
  .hero { background: var(--surface); color: var(--text); }
  ```

- **LOOK-2** No gradient on text, buttons or page backgrounds, no blurred colour blobs behind content, no
  glassmorphism (`backdrop-filter: blur`) on cards. The one allowed blur is a sticky bar over content that scrolls
  beneath it, and only when `DESIGN.md` allows it.

- **LOOK-3** Pick one way to lift a surface: a 1px border, or one soft shadow. Not a border, a shadow and a
  tinted background together. No large or coloured shadows, no glow. A hover state changes colour or underline; it
  does not lift, scale and add a shadow.

  Bad:

  ```css
  .card { border: 1px solid #e5e7eb; box-shadow: 0 20px 40px rgb(99 102 241 / .25); border-radius: 24px; }
  .card:hover { transform: translateY(-4px) scale(1.02); }
  ```

  Good:

  ```css
  .card { border: 1px solid var(--border); border-radius: var(--radius-md); }
  .card:hover { border-color: var(--border-strong); }
  ```

- **LOOK-4** One radius scale (for example 4, 8, 12 px) taken from `DESIGN.md`. Small controls get the small
  radius, large panels the larger one. A pill shape is for things that are pills (tags, switches), not for every
  button and input. An inner element's radius is the outer radius minus the padding between them.

- **LOOK-5** One icon set, one stroke width, one size per context. Icons earn their place by helping the user
  recognise an action or a place (navigation, toolbar, status); they do not decorate headings. No icon in a tinted
  rounded square above every card title. No emoji as icons, bullets or empty-state art in product UI.

- **LOOK-6** Align text to the start edge. Centre only a short, single block (an empty state, a sign-in panel). Do
  not build a page as stacked full-width sections that each hold a centred heading and a row of three identical
  cards with an icon, a title and two lines. Use a table or list for data, prose for explanation, and cards only
  for independent things the user opens or acts on. Never put a card inside a card.

- **LOOK-7** Make hierarchy with size, weight and space before boxes. A section is a heading and white space, not a
  bordered, shaded, shadowed panel. Use three or four type sizes and two weights on a screen. Do not put a small
  upper-case, letter-spaced label ("eyebrow") above every heading.

- **LOOK-8** Space follows meaning: things that belong together sit close, groups sit apart. One gap value
  (`gap: 1.5rem`) repeated between everything reads as a template. Take values from the spacing scale in
  `DESIGN.md`, and vary them by relationship.

- **LOOK-9** Build with real content. Use real-length names, a long list, an empty list, long unbroken words and
  large numbers. No lorem ipsum, no invented round statistics ("10k+ users", "99.9% uptime"), no row of stock
  avatars, no made-up testimonials, no "Acme". If real copy does not exist yet, write plain, specific
  placeholder text and say in the hand-off that it is a placeholder.

- **LOOK-10** Show what the user acts on. No row of four KPI tiles with delta arrows and sparklines unless the
  task asks for those numbers (the kit's identity list also says to avoid excessive metrics). A screen opens on the
  user's work, not on a welcome banner or a marketing hero.

- **LOOK-11** Use badges and pills sparingly. A status is text, with colour as support (a word, plus a dot or icon
  if needed), not a coloured capsule on every row and heading.

- **LOOK-12** Motion explains a state change or it is absent. No fade-up on scroll for every section, no bounce, no
  pulse, no shimmer as decoration, no parallax. Details are in `motion.md`.

- **LOOK-13** Dark mode comes from the same tokens (`typography-color.md`), not a separate near-black palette with
  neon accents and glow. Raise surfaces by making them lighter, lower the saturation of the accent, and test the
  contrast of every text and border pair.

- **LOOK-14** Type comes from `DESIGN.md`. If it names none, ask; if the project must proceed, use the system UI
  font stack and say so. Do not import a web font by habit, and do not use a second family to look designed. A
  display font is for one headline style, not for the interface.

- **LOOK-15** A component kit left on its default theme is the most recognisable tell of all. When the project uses
  one, set its tokens (radius, colour, border, shadow, font) from `DESIGN.md` before building screens on it, and
  then remove the pieces that were only there as demo styling (default shadows on cards, gradient buttons).

- **LOOK-16** Prefer one good way to do a thing over several decorated ways. One primary button per view, secondary
  actions as plain buttons or links, destructive actions visually quieter until confirmed. Several equal-weight
  accent buttons in a row is a tell and a usability problem.

## Tells to search for

Run this on the files you changed (R9: written in full, no variables). It lists code that usually produces a tell.
It prints a hit in any tracked or new file, so check the path before you act: a hit in a file you did not touch is
not yours, report it.

```sh
git grep --untracked -nE "bg-clip-text|text-transparent|bg-gradient-to|linear-gradient|radial-gradient|backdrop-blur|backdrop-filter|animate-(bounce|pulse|ping)|hover:(scale|-translate-y)|shadow-(xl|2xl)|blur-(2xl|3xl)|rounded-(2xl|3xl)" -- "*.tsx" "*.jsx" "*.vue" "*.svelte" "*.css" "*.scss" "*.html"
```

Each hit needs a reason: a `DESIGN.md` token or a requirement in the task. A hit with neither is removed, and the
hand-off lists what you removed. A search that finds nothing does not prove the screen is clean; it only checks
this list. The next section is the part a search cannot do.

## Read your own output as a stranger would

Before the hand-off, look at the markup you wrote and answer yes or no to each:

1. Could this screen be re-skinned for a different product by changing the logo and the words? If yes, find the
   one thing that belongs only to this product (its data, its vocabulary, its main task) and give it room.
2. Is any visual element there only because it looked good in other interfaces?
3. Does every repeated element repeat because the data repeats, and not because the layout wanted three of them?
4. Would the text still make sense with the styling removed?

For a new screen, the Layout gate in your agent file still comes first: no confirmed layout, no invented one.
