# Browser support snapshot

Where every "Widely", "Newly" and "Limited" in these guides comes from. The data is the Baseline status published
by the `web-features` package (version 3.51.0, published 2026-12-18). Baseline counts a feature in the current
Chrome, Edge, Firefox and Safari on desktop and phone.

- **Widely available:** in all of them for 30 months or more. Use it with no fallback.
- **Newly available:** in all of them, for less than 30 months. Use it when losing it leaves a working page, or
  add the small fallback the guide gives.
- **Limited:** missing from at least one of them. An enhancement only, behind a feature check.

A project's own browser target (in `CLAUDE.md` or `DESIGN.md`) overrides the tiers. The versions are the first
desktop release for Chrome / Firefox / Safari; "no" means not shipped. "Since" is the date the feature reached
its tier; a Limited feature has none.

## Refreshing it

The tiers move, one way: Newly becomes Widely, Limited becomes Newly. After about six months, treat a "Newly" row
as probably "Widely" and a "Limited" row as worth checking. To refresh, pull the current data into a new folder
and read the status, with these three commands. Replace the feature id with a `web-features` id from the table.

```sh
npm pack web-features
tar xzf web-features-*.tgz
node -e "const f=require('./package/data.json').features['popover'];console.log(f.status.baseline,f.status.baseline_low_date,f.status.support)"
```

Or open the feature on MDN and read its Baseline banner. Update this file and the version above together, and
do not edit a tier in a guide without changing it here.

## Detecting a feature

Detect the feature, never the browser name.

```css
@supports (anchor-name: --a) { /* anchor positioning */ }
@supports (animation-timeline: scroll()) { /* scroll-driven animation */ }
@supports (field-sizing: content) { /* auto-growing textarea */ }
@supports (text-wrap: pretty) { /* better paragraph breaks */ }
```

```ts
const hasPopover = "popover" in HTMLElement.prototype;
const hasInvokers = "commandForElement" in HTMLButtonElement.prototype;
const hasClosedBy = "closedBy" in HTMLDialogElement.prototype;
const hasViewTransitions = "startViewTransition" in document;
const hasSchedulerYield = "scheduler" in globalThis && "yield" in scheduler;
const hasSanitizer = "Sanitizer" in globalThis;
```

Run a check like these after mount in a server-rendered app (SKILL.md, "Adapting a guide").

## The table

| Feature | `web-features` id | Tier | Since | Chrome / Firefox / Safari |
|---|---|---|---|---|
| `<dialog>` and `showModal()` | `dialog` | Widely | 2024-09-14 | 37 / 98 / 15.4 |
| Container queries (size) | `container-queries` | Widely | 2025-08-14 | 105 / 110 / 16 |
| `:has()` | `has` | Widely | 2026-06-19 | 105 / 121 / 15.4 |
| `:user-invalid`, `:user-valid` | `user-pseudos` | Widely | 2026-05-02 | 119 / 88 / 16.5 |
| `text-wrap: balance` | `text-wrap-balance` | Widely | 2026-11-13 | 114 / 121 / 17.5 |
| `light-dark()` | `light-dark` | Widely | 2026-11-13 | 123 / 120 / 17.5 |
| `color-mix()` | `color-mix` | Widely | 2025-11-09 | 111 / 113 / 16.2 |
| `oklch()` and other color functions | `color-function` | Widely | 2025-11-09 | 111 / 113 / 15 |
| `inert` | `inert` | Widely | 2025-10-11 | 102 / 112 / 15.5 |
| CSS nesting | `nesting` | Widely | 2026-06-11 | 120 / 117 / 17.2 |
| `@layer` | `cascade-layers` | Widely | 2024-09-14 | 99 / 97 / 15.4 |
| Subgrid | `subgrid` | Widely | 2026-03-15 | 117 / 71 / 16 |
| Logical properties | `logical-properties` | Widely | 2024-03-20 | 89 / 66 / 15 |
| `dvh`, `svh`, `lvh` | `viewport-unit-variants` | Widely | 2025-06-05 | 108 / 101 / 15.4 |
| `min()`, `max()`, `clamp()` | `min-max-clamp` | Widely | 2023-01-28 | 79 / 75 / 13.1 |
| `scroll-behavior` | `scroll-behavior` | Widely | 2024-09-14 | 61 / 36 / 15.4 |
| `env(safe-area-inset-*)` | `safe-area-inset` | Widely | 2022-07-15 | 69 / 65 / 11.1 |
| `contain-intrinsic-size` | `contain-intrinsic-size` | Widely | 2026-03-18 | 83 / 107 / 17 |
| `translate`, `rotate`, `scale` | `individual-transforms` | Widely | 2025-02-05 | 104 / 72 / 14.1 |
| `aspect-ratio` | `aspect-ratio` | Widely | 2024-03-20 | 88 / 89 / 15 |
| `:focus-visible` | `focus-visible` | Widely | 2024-09-14 | 86 / 85 / 15.4 |
| `color-scheme` | `color-scheme` | Widely | 2024-08-03 | 98 / 96 / 13 |
| `prefers-reduced-motion` | `prefers-reduced-motion` | Widely | 2022-07-15 | 74 / 63 / 10.1 |
| `prefers-contrast` | `prefers-contrast` | Widely | 2024-11-30 | 96 / 101 / 14.1 |
| `forced-colors` | `forced-colors` | Widely | 2025-03-12 | 89 / 89 / 16 |
| `hyphens` | `hyphens` | Widely | 2026-03-18 | 88 / 43 / 17 |
| `font-display` | `font-display` | Widely | 2022-07-15 | 60 / 58 / 11.1 |
| `loading="lazy"` on images | `loading-lazy` | Widely | 2026-06-19 | 77 / 121 / 16.4 |
| `inputmode` | `inputmode` | Widely | 2024-06-07 | 66 / 95 / 12.1 |
| `enterkeyhint` | `enterkeyhint` | Widely | 2024-05-02 | 77 / 94 / 13.1 |
| `AbortSignal.timeout()` | `abortsignal-timeout` | Widely | 2026-10-18 | 124 / 100 / 16 |
| `AbortSignal.any()` | `abortsignal-any` | Widely | 2026-09-19 | 116 / 124 / 17.4 |
| `structuredClone()` | `structured-clone` | Widely | 2024-09-14 | 98 / 94 / 15.4 |
| `Intl.RelativeTimeFormat` | `intl-relative-time-format` | Widely | 2023-03-16 | 71 / 76 / 14 |
| `Intl.ListFormat` | `intl-list-format` | Widely | 2023-10-26 | 72 / 78 / 14.1 |
| `Intl.PluralRules` | `intl-plural-rules` | Widely | 2022-03-19 | 63 / 58 / 13 |
| `URL.canParse()` | `url-canparse` | Widely | 2026-06-07 | 120 / 115 / 17 |
| `toSorted()`, `toReversed()`, `with()` | `array-by-copy` | Widely | 2026-01-04 | 110 / 115 / 16 |
| `Object.groupBy()` | `array-group` | Widely | 2026-09-05 | 117 / 119 / 17.4 |
| Async clipboard | `async-clipboard` | Widely | 2026-12-11 | 76 / 127 / 13.1 |
| WebAuthn | `webauthn` | Widely | 2024-03-07 | 67 / 60 / 13 |
| `popover` attribute | `popover` | Newly | 2025-01-27 | 116 / 125 / 17 |
| `command` and `commandfor` | `invoker-commands` | Newly | 2025-12-12 | 135 / 144 / 26.2 |
| `<dialog closedby>` | `dialog-closedby` | Newly | 2026-12-14 | 134 / 141 / 27.3 |
| `@starting-style` | `starting-style` | Newly | 2024-08-06 | 117 / 129 / 17.5 |
| `transition-behavior: allow-discrete` | `transition-behavior` | Newly | 2024-08-06 | 117 / 129 / 17.4 |
| `<details name>` | `details-name` | Newly | 2024-09-03 | 120 / 130 / 17.2 |
| `content-visibility` | `content-visibility` | Newly | 2025-09-15 | 108 / 130 / 26 |
| View Transitions, same document | `view-transitions` | Newly | 2025-10-14 | 111 / 144 / 18 |
| View Transitions, cross document | `cross-document-view-transitions` | Newly | 2026-12-08 | 126 / 162 / 18.2 |
| `fetchpriority` | `fetch-priority` | Newly | 2024-10-29 | 103 / 132 / 17.2 |
| `scrollbar-color` | `scrollbar-color` | Newly | 2025-12-12 | 121 / 64 / 26.2 |
| `scrollbar-gutter` | `scrollbar-gutter` | Newly | 2024-12-11 | 94 / 97 / 18.2 |
| `field-sizing` | `field-sizing` | Newly | 2026-06-16 | 123 / 152 / 26.2 |
| Scroll-driven animations | `scroll-driven-animations` | Newly | 2026-10-27 | 115 / 159 / 26 |
| CSS anchor positioning | `anchor-positioning` | Newly | 2026-12-08 | 157 / 162 / 27 |
| `@scope` | `scope` | Newly | 2026-03-24 | 143 / 146 / 26.4 |
| Trusted Types | `trusted-types` | Newly | 2026-02-24 | 83 / 148 / 26 |
| `@property` | `registered-custom-properties` | Newly | 2024-07-09 | 85 / 128 / 16.4 |
| `ascent-override` and other font metric overrides | `font-metric-overrides` | Newly | 2026-12-14 | 87 / 89 / 27.3 |
| `Temporal` | `temporal` | Newly | 2026-12-14 | 144 / 139 / 27.3 |
| Container style queries | `container-style-queries` | Newly | 2026-05-19 | 111 / 151 / 18 |
| `text-box` | `text-box` | Newly | 2026-08-18 | 133 / 154 / 18.2 |
| `text-wrap: pretty` | `text-wrap-pretty` | Limited |  | 117 / no / 26 |
| `scheduler.yield()` | `scheduler` | Limited |  | 129 / 142 / no |
| HTML Sanitizer API | `sanitizer` | Limited |  | 159 / 158 / no |
| `overscroll-behavior` | `overscroll-behavior` | Limited |  | 144 / 150 / no |
| Scroll-state container queries | `container-scroll-state-queries` | Limited |  | 144 / no / no |
| Customizable `<select>` | `customizable-select` | Limited |  | 135 / no / 27 |
| `interpolate-size` | `interpolate-size` | Limited |  | 129 / no / no |
| Speculation rules | `speculation-rules` | Limited |  | 109 / no / 27.3 |
| `hidden="until-found"` | `hidden-until-found` | Limited |  | 102 / 148 / no |
| `accent-color` | `accent-color` | Limited |  | 93 / 92 / 26.2 |
