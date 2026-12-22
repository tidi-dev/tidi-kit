---
name: web-platform-guidance
description: Use at the start of any browser-facing UI task, after stack-discovery and before writing markup, styles or client script. A local index of short guides on using the current web platform (dialog, popover, forms, CSS layout, motion, accessibility, performance, security) and on building an interface that does not look machine-generated. Read the index, open one to three guides, never all of them. Skip for server code, build tooling, and tests that touch no UI.
---

# Web platform guidance

Your memory of the web platform is older than the browsers. Models reach for `div` overlays, `useEffect` focus
traps, scroll listeners and `vh` units because that is what most of the training text contains. This skill is a
small local library that says what to reach for instead, and how to keep a UI from looking like every other
generated one. It is offline: there is nothing to install and no network call.

## How to use it

1. Run `stack-discovery` first. It tells you the framework and the browsers the project supports.
2. Read the index below. Pick the one to three guides that match the task. Open only those.
3. Apply them. Where a guide contradicts the project, the project wins (see Precedence).
4. Before the hand-off, do the checks in "Verify".

Always open `guides/human-made-ui.md` for a new screen, a restyle or any visual change. It is the one guide that
applies to every UI task.

## Index

| Guide | Open it when you | Id prefix |
|---|---|---|
| `guides/human-made-ui.md` | build or restyle any screen: colour, depth, radius, icons, layout, density, what makes a UI look generated | `LOOK-n` |
| `guides/ui-copy.md` | write a label, button, error, empty state, heading or any text the user reads | `COPY-n` |
| `guides/layout-css.md` | lay out a page or a component, make it responsive, handle long text at 375 px | `CSS-n` |
| `guides/typography-color.md` | set type, spacing of text, colour tokens, dark mode, contrast | `TYPE-n` |
| `guides/motion.md` | add a transition, an entrance, a loading indicator or any movement | `MOTION-n` |
| `guides/forms.md` | build a form, a field, validation or an edit screen | `FORM-n` |
| `guides/dialogs-popovers.md` | build a modal, confirmation, menu, tooltip, toast or any overlay | `DLG-n` |
| `guides/components.md` | build tabs, accordion, table, card, navigation, or a loading, empty or error state | `CMP-n` |
| `guides/accessibility.md` | check or build anything a keyboard or screen-reader user must operate | `A11Y-n` |
| `guides/performance.md` | handle images, fonts, long lists, slow interactions, layout shift | `PERF-n` |
| `guides/security.md` | render stored or user text, a URL, a redirect, a message from another window | `SEC-n` |
| `guides/js-platform.md` | write client script: fetch, dates, numbers, URLs, observers, storage | `JS-n` |
| `guides/support.md` | you are about to use a feature that may be new, or the project names browsers | none |

Cite an id (`DLG-2`) in your report when a guide shaped a decision. The reviewer may check the changed code
against the guides you cite.

## Precedence

This skill sits below the project. In order, highest first: the user's requirement; the plan, `CLAUDE.md`,
`DESIGN.md` and `.claude/rules/*`; the conventions the existing code follows; this guidance; your defaults.

- `DESIGN.md` decides palette, type, radius, density, navigation and motion. These guides never override a token or
  a choice recorded there. They fill the gaps where `DESIGN.md` is silent, and they say what a decision should look
  like once someone makes it. If `DESIGN.md` is silent on something the task needs, ask (the Layout gate in your
  agent file still applies).
- If the project already has a component for the job (its own dialog, table, toast), use it. Apply a guide to
  that component only to find a defect in it, and report the defect instead of replacing the component.
- The kit's identity words (modern, elegant, premium, minimalist, warm) are a direction, not a licence. None of
  them means gradients, glass, glow or large radii. `human-made-ui.md` explains how to honour them without the
  usual defaults.

## Browser support

Every guide marks a feature as one of three tiers, taken from the Baseline data that `guides/support.md` records.

- **Widely available:** use it with no fallback.
- **Newly available:** use it when losing it leaves the page working (an animation, a nicety, click-outside to
  close), or add the small fallback the guide gives. Feature-detect with `@supports` or a property check, never by
  browser name.
- **Limited:** an enhancement only, behind a feature check, and never the only way to do the job.

If `CLAUDE.md` or `DESIGN.md` names a browser target, it overrides these tiers. If it names none and the project
looks like it needs one (an embedded webview, an old Safari), say so in the hand-off and do not guess.
`support.md` has a snapshot with a date. When it is older than about six months, treat its tiers as a starting
point and check the feature's Baseline badge on MDN before you rely on a "Widely available" claim.

## Adapting a guide to the project's framework

The guides show plain HTML, CSS and script. Keep the platform feature and change only the wiring.

- **Do not drop the native feature to match a habit.** A `<dialog>` stays a `<dialog>` in a component; do not
  rebuild it from a positioned `div`.
- **New attributes that the type definitions do not know yet** (`commandfor`, `popover`, `closedby`) are passed
  through with a cast or a spread. Do not delete the attribute because the type checker complains.
- **Server rendering:** never touch `window`, `document` or `matchMedia` while rendering on the server. Use them
  in an effect or an event handler. A feature check that runs at render time breaks hydration when the server and
  the browser disagree, so run it after mount.
- **Ids:** an `id` that must link two elements (`aria-labelledby`, `commandfor`, `anchor-name`) comes from the
  framework's id generator, per instance, so two copies of a component on one page never collide.
- **Imperative calls** (`showModal()`, `showPopover()`, `focus()`) go through a ref, on a node the framework does
  not re-create. Mirror the state back through the element's own events (`close`, `toggle`), not a second flag.
- **CSS that must stay global** (`:root` tokens, `@starting-style`, `@layer` order) stays in the global sheet, not
  inside a scoped or modular stylesheet.

## Verify

You have no browser, so what you can check is the code and the tests. Do these and report each one with its
command or `path:line`:

1. Run the tells search from `guides/human-made-ui.md` on the files you changed. Each hit has a reason in
   `DESIGN.md` or the task, or it goes.
2. For every guide you opened, read your diff against its Do and Don't lines once.
3. Test the keyboard path in a component test: tab to the control, operate it with the keyboard, assert the
   result. Query by role and name, which also fails when the name is missing.
4. Say plainly what you did not look at. A rendered check, a screen-reader pass and a 375 px look are "not done"
   unless someone opened a browser.

Never write "accessible", "responsive" or "looks good" for something nobody tested or opened.
