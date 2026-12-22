# _(Product name)_: design system

The visual and interaction design for every screen. The technical design is in the plan's `design.md`, and the
rules for code are in `CLAUDE.md`. Implementers read this file before any UI task.

## 1. Visual identity (kit standard: keep as written)

The visual identity should feel:

- Modern
- Elegant
- Professional
- Premium
- Minimalist
- Warm and reassuring
- Easy to understand
- Clean and uncluttered

Avoid:

- Excessive gradients
- Oversaturated colors
- Heavy shadows
- Unnecessary animations
- Childish cartoon-heavy interfaces
- Decorative elements that distract from the workflow
- Complicated navigation
- Excessive dashboard metrics
- Tiny text or touch targets

## 2. Project choices

<!-- Settled with the user while planning (/kickoff step 3, the brainstorm skill): one question per row,
     with a recommendation and one alternative, for the rows the blueprint leaves open.
     Take an answer from BLUEPRINT.md when it gives one. "Source" is "user", "BLUEPRINT.md", "Claude's call",
     or a mix such as "user (warm), Claude's call (hex values)". -->

| Choice | Decision | Source |
|---|---|---|
| Personality: the product's own feel, added to §1 (for example soft and baby-friendly, playful, calm and corporate) | _( )_ | |
| Layout approach: mobile-first or desktop-first; primary devices; smallest supported width | _( )_ | |
| Palette: background, surface, primary, secondary, accent, text, muted text, border, success, warning, danger | _( )_ | |
| Typography: font families, base size, type scale | _( )_ | |
| Theme: light, dark, or both (follows the system setting?) | _( )_ | |
| Shape and depth: corner radius, borders vs. shadows, spacing scale | _( )_ | |
| Navigation pattern: bottom tabs, sidebar, top bar; number of top-level sections | _( )_ | |
| Component library and icons (for example shadcn/ui and Lucide) | _( )_ | |
| Motion: which transitions, if any | _( )_ | |
| Language, tone and terminology of the UI copy | _( )_ | |
| Installable app or PWA, offline behaviour | _( )_ | |
| Accessibility target (default WCAG 2.2 AA) | _( )_ | |

## 3. Tokens

<!-- The concrete values for section 2, as the code will name them (CSS variables or Tailwind theme keys).
     Give each colour pair's contrast ratio. -->

| Token | Light | Dark | Use |
|---|---|---|---|
| `--background` | _( )_ | _( )_ | page background |

## 4. Layout and patterns

<!-- Screen structure, the key components and how they behave: forms, lists, empty states, loading, errors,
     confirmations. Short, one line per pattern. -->

**Chosen layout:** _(the demo layout the user picked, the edits they asked for, and where the demo lives)_

## 5. Accessibility baseline

- Input text at least 16 px; touch targets at least 44 × 44 px.
- WCAG AA contrast for text and essential icons.
- Every control has a visible label or an accessible name.
- Visible focus state; full keyboard use on desktop.
- `prefers-reduced-motion` respected; no information conveyed by colour alone.
- Safe-area insets on notched phones.

## 6. Copy rules

<!-- Words to use and to avoid, number and date formats, tone for errors and empty states. -->
