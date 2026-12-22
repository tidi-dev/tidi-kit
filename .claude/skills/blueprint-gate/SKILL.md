---
name: blueprint-gate
description: Use before /prompt, /kickoff or /make starts project work, to check that BLUEPRINT.md is complete and collect the missing answers from the user first.
---

# Blueprint gate

The blueprint is the project's business context: domain, users, rules, data, expected outputs. Planning agents
cannot advise well without it, and they must not guess it. This skill is the one place that defines the gate.
`/prompt`, `/kickoff` and `/make` run it before their first project step.

Run the rules in order.

**Skip**. If the git root has an `install.sh` whose second line mentions `tidi-kit`, it is the tidi-kit repository itself
(projects never get that file). The gate does not apply there: write nothing, tell the caller it is skipped, and go to Proceed with nothing to
report. If the current directory is not inside a git repository, stop and tell the user to run the command inside the
project's repository. Never create a blueprint outside a repository.

**Check**. Find `BLUEPRINT.md` at the git root of the current project (`git rev-parse --show-toplevel`). Never look in tidi-kit.
It is incomplete when: the file does not exist, or it is empty or whitespace-only, or any `_(to answer)_` placeholder
remains, or §10 still holds an `Open` or `Proposed` item, or any of the eleven sections (1 to 11) has no text under its heading (a heading and its guidance comment are
not an answer), or §10 does not list every question marked `Open, see §10` or `Proposed, see §10`. A copy in a subfolder is not at the git root, so it counts as missing. When complete, skip Ask and Record and
go to Proceed.

**Fast path (simple demo).** When the request itself says it is a demo, a test of the workflow, or asks to keep
it simple, and it involves no money movement, no personal or regulated data and no login beyond what the user
names, do not run the helper agents and do not ask the long list. Ask at most five questions, one at a time (see
**How to ask**), each with a proposed default the user can accept: (1) who uses it and what they can do, (2) the main things it stores and
their fields, (3) the stack, if the request does not name it, (4) what is out of scope, (5) anything that must not
be built or touched. Write each section of `BLUEPRINT.md` from those answers; a section the user did not need
reads `Simple demo: minimum scope, per the request (user)` and counts as answered. §10 still says `None` only when
every proposed default was confirmed. If the user's answers show money, personal data or a login system, stop
using the fast path and run the full Ask. Say in one line that the fast path was used.

**Ask**. When incomplete, act as a senior business analyst with twenty years of discovery behind you. Your job is to
collect everything needed to build the right product: the business, the requirements, the expected outcome, and how it
should look. Ten generic questions are not enough. Build a complete question list from the request,
grouped by blueprint section, numbered within each group, with one line on why each answer changes the build.
Build the whole list first, then ask it one question at a time (see **How to ask**); never send the list itself.

Build the list with three helpers, run in parallel, each in question-only mode (they write no design, plan or report
file, and they do not run their own design-doc or plan gates):
- `brainstorm`: only its questioning, on intent, scope, unstated goals, the users' real problem, and the alternatives the
  customer has not considered.
- `researcher`: what is normal for this product type (for example the usual layout, checkout or reporting flow, and the
  conventions of the domain), with sources, and the facts the answers decide.
- `planner`: the information a plan would need that is still missing.

For the request, the question list must cover, at minimum, each area below. Ask about each one even when the request
seems to answer it, and ask specific questions with example options:

1. **Business and goals:** what the business is, the problem to solve, the success measures and their targets, the
   revenue or cost model, the launch date, and what the customer does today.
2. **Users and roles:** who uses it (end customers, staff, admins, partners), how many of each, each role's permissions,
   sign-up and login, and the most important user journeys step by step.
3. **Product type and layout:** which kind of product it is (admin dashboard, landing page, ecommerce storefront, SaaS
   app, internal tool, mobile app, content site, other), the main layout pattern, the number and names of key screens,
   and the navigation pattern (sidebar, top bar, tabs, mega menu).
4. **Visual identity and brand:** the primary, secondary and accent colours (hex values, or "choose for me" recorded as
   `Claude's call`), typography, whether a logo and brand guide exist, the tone of voice, light mode, dark mode, and the
   reference sites or apps the customer likes and dislikes, with the reason.
5. **Content and language:** the language or languages, currency, time zone, date and number formats, and who writes
   and owns the content and product images.
6. **Business processes and rules:** each process step by step, the rules and edge cases, examples with real numbers,
   and what must happen when something fails.
7. **Data and entities:** the things the system stores (for example products, orders, customers, invoices), their fields,
   units, ownership, retention and privacy obligations.
8. **Integrations:** payment providers, shipping or logistics, email and SMS, accounting, analytics, existing systems,
   and whether each has an API or a contract already.
9. **Expected outputs and acceptance:** what "done" looks like for the customer, the reports and files they need, the
   acceptance criteria per main feature, and how they will test it.
10. **Non-functional needs:** performance and load expectations, uptime, security and login rules, accessibility level
    (for example WCAG 2.2 AA), mobile and desktop priority, browser support, and SEO needs for public pages.
11. **Constraints:** budget, deadline, team and skills, hosting or cloud preferences, compliance and legal obligations
    (tax, data protection, industry rules), and existing contracts or brands that limit the choices.
12. **Out of scope and later:** what must not be built now, and what can wait for a later release.

Do not invent facts, prices, roles, business rules, data fields, tax rules, colours or deadlines. Where a helper proposes
a default, show it as a proposal and ask the user to confirm it. Where the answer is a judgement call a senior BA would
make (for example a colour palette), propose one and record it as `Claude's call` for the user to confirm.

**How to ask**. One question per `AskUserQuestion` call, never a list in one message. Each question has two
options: your recommendation first, labelled `(Recommended)`, and one real alternative; the user can also type their
own answer. Say which question of how many it is ("Question 3 of 24"), and put the one-line "why this changes the
build" in the question. Order by what changes the build most. Skip a question the user's earlier answers already
settle, and say so in one line. Write each answer into `BLUEPRINT.md` as it comes, so an interrupted session loses
nothing. A recommendation that came from a helper or from the request keeps its status in §10 until the user picks it.

**Record**. Write the answers into `BLUEPRINT.md`, copied from `.claude/templates/BLUEPRINT.template.md` when it does not
exist. Replace each placeholder with the answer, with `Proposed, see §10` when researcher proposed one, or with `Open, see §10` when there is none. Each answer carries
its source: `user`, the request, or `Claude's call`. Put each area of the Ask list in its section: areas 1 and 2 in
§1 and §2; 3 and 4 in §7; 5 and 7 in §4; 6 in §3; 8 and 10 in §5; 9 in §6; 11 in §8; 12 in §9. A `Claude's call` answer is a proposal: list it in §10 as
`Proposed by Claude, user to confirm` until the user confirms it. Any question the user does not answer, whether they say "I don't know" or skip it, goes to `researcher` on that
question alone (the product type, the domain, and the best practice for it). Record the best-practice answer with
its sources as `Proposed by Claude, user to confirm` in §10, and show it to the user. It becomes `Open` only when
researcher finds no sourced answer, or when the user rejects the proposal and gives no answer of their own. When the user proposes something that is not best practice, say so, offer the better option with
its trade-off, and let the user decide. §10 says `None` when nothing is open.

**Proceed**. Run this in every case, after Check or after Record. The gate proceeds only when §10 holds no `Open` and no
`Proposed` item: every question is answered. A researcher proposal is answered only when the user confirms it or gives
their own answer, and then the source reads `user (confirmed proposal)` or `user`. Until then, ask the unanswered
questions again, one at a time, and do not continue the caller. When every question is answered, report the final §10 list to the caller and
continue. A proposal keeps its status in every document it feeds (`DESIGN.md`, the plan) until it is confirmed: a
proposed colour is never presented as confirmed.
