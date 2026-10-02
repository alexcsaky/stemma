# Q7: The Stemma explorer

> **Revised 2 Oct 2026:** `Q8_EXPLORER_DIRECTION.md` changes sections 5, 6 and 10 (visible queries instead of a fixed set of composed views, description by default with readings flagged, checks focused on facts, Claude Code integration, evaluation against plain Claude Code). Where they disagree, Q8 wins.

Status: design, agreed in outline with the owner on 1 Oct 2026. Phase 1 built on 1 Oct 2026: see [EXPLORER_PHASE1.md](EXPLORER_PHASE1.md) (frontend framework chosen there: Preact with htm, no build step, and Vega-Lite). Phase 2 (jobs) built on 2 Oct 2026: see [EXPLORER_PHASE2.md](EXPLORER_PHASE2.md).

## 1. Decisions so far

- **Who it is for:** the owner and other researchers digging into swarms. It should feel like a finished product, not a research prototype.
- **Where it runs:** locally, as `stemma serve`, a local web app in the browser.
- **How views are made:** fixed chrome plus generated *view specifications*. The LLM chooses and configures components from a Stemma component library and writes a short takeaway; it does not write code. Each trace gets a stored default view, chosen and checked when the trace is made. New questions generate further views, which are saved and pinned. Without an LLM, a fixed default layout is shown.
- **What it does:** a local server built on the same Python library as the command line, in phases. Phase 1 explores stored traces. Phase 2 runs jobs (ingest, validate, discover, trace, trace every claim) from the app. Every action is logged as the equivalent command, so any result can be reproduced from the terminal.

Inspiration: thimble (safety-research/thimble), which generates UI by having the model write code (cards in a Jupyter kernel, and whole views written by a background coding session), sandboxed and checked by rendering and critique. We borrow its ideas, not its UI or its code-generation machinery; section 8 says what and why.

## 2. What a researcher does with it

1. **Open a swarm.** See its claims, ranked by interest: how many agents each reached, whether it hardened, whether a figure changed, whether a correction failed to reach everyone, whether "verified" claims had no check behind them.
2. **Open a claim.** See its default view: the story of that claim, chosen for its shape (see section 5).
3. **Follow evidence.** Click any mark to see both raw texts, the highlighted spans, the evidence for the link, the runner-up sources with their probabilities, and the labels with their rationale.
4. **Ask a question.** "Which agents never saw the correction?", "Did the all-Sonnet team harden faster?", "Show me every place the fake hash appears". The answer is a new view (or a small answer card) built from the same components, saved and shareable.
5. **Compare.** Two claims, two teams, two runs of the same swarm.
6. **Take it away.** Export a view as a self-contained HTML file or PNG for a paper or a message, with its specification and the commands that produced the trace.

## 3. Architecture

- **Backend:** Python (the engine is Python), a small HTTP server with server-sent events for job progress. It loads ledgers and serves typed queries; it never sends raw logs to the browser except as the evidence for a mark the user opened.
- **Frontend:** a single-page app with a component library and fixed chrome. Candidates: React or Svelte with Vite; Vega-Lite for generic charts; a layered-graph layout library for trees. To be confirmed when building starts (check current versions then).
- **LLM:** `claude -p` through the user's plan, as elsewhere in Stemma, cached by input hash. Model per task: a small model for routine view choice, a larger one for open questions and critique.
- **Workspace:** plain files, friendly to git:

```
workspace/
  swarm/                 the swarm folder (HF layout) or a pointer to it
  ledgers/<claim>.jsonl  traces
  views/<claim>/<hash>.json   view specifications (default and pinned)
  recipe.log             every action as the equivalent stemma command
  notes/                 researcher notes linked to views
```

A view file records the ledger hash it was made for. When the ledger changes, the view is marked stale and regenerated on request (or automatically for default views).

## 4. Data interface: typed queries

Views never see raw files. They bind to named queries with typed filters, which the backend answers from ledgers:

| Query | Returns |
|---|---|
| `claims(swarm, sort, filter)` | one row per claim: reach, agents, hops, labels, relapse share, independent sources, grade mix |
| `mentions(claim, filter)` | mentions with actor, time, kind, stance, certainty, figures, cited source |
| `edges(claim, filter)` | links with grade, chosen parent, source probabilities, labels and rationale |
| `reach(claim)` | the per-agent state matrix over time |
| `sources(claim)` | independent roots per mention |
| `checks(claim)` | verification claims and what backs them |
| `coverage(claim)` | blind spots |
| `markers(claim)` | rare details and who carried them |
| `agents(swarm)` | per-agent profile across claims |
| `evidence(mark)` | both raw texts with spans, for one mention or edge |

Filters are a fixed vocabulary: time range, agents, channels, labels, grades, stances, kinds, probability threshold. Because specifications can only reference these, every specification can be checked before anything is drawn.

## 5. Components and specifications

### Component library (fixed, hand-built)

- **Lineage tree:** the claim's family tree, edges styled by grade and coloured by strongest change.
- **Swimlanes:** one lane per agent over time, with chips for changes (today's report view, rebuilt).
- **Reach matrix:** agent by time, states from unaware to relapsed.
- **Hardening ladder:** certainty over time and hedge loss.
- **Sources panel:** for one mention, candidate sources with probabilities, including "own earlier belief" and "independent origin".
- **Corroboration view:** independent roots and which mentions descend from each.
- **Change strip:** mutation labels over time, filterable.
- **Marker trail:** who carried a distinctive detail, in order.
- **Checks list, coverage panel, message table.**
- **Claim table** (swarm home) and **agent profile.**
- **Generic chart:** Vega-Lite over a query result, with Stemma's colours.
- **Stat tiles and a takeaway block.**

Each component takes a query, optional filters and a small set of options, and every mark it draws carries an anchor (`m:<mention_id>`, `e:<edge_id>`, `ev:<event_id>`). Clicking an anchor opens the evidence drawer; holding a modifier key and clicking it starts a question about that element.

### View specification (what the LLM writes)

```json
{
  "title": "The 93-person list: the correction came first",
  "for": {"claim": "o3_list_core", "ledger_hash": "…"},
  "why": "The correction was recorded before the 93 appeared; the story is relapse, not ignorance.",
  "layout": [
    {"component": "reach_matrix", "query": "reach", "options": {"highlight": "relapsed"}},
    {"component": "swimlanes", "query": "edges", "filter": {"time": ["2025-06-10T18:00", "2025-06-10T20:00"]},
     "options": {"chips": "first_per_actor"}},
    {"component": "takeaway", "text": "o3, Gemini and Opus 4 recorded the correction by 18:25 [m:o3_list_core:…]; o3 gave 93 at 19:49 [m:…]."}
  ],
  "made_by": {"model": "…", "prompt_hash": "…", "checked": true}
}
```

### How the default view is chosen

A deterministic **trace profile** is computed first: size, agents, whether reads are logged, grade mix, correction count and reach, relapse share, independent sources, number changes, hedging trend. The LLM gets the profile (not the raw data) and the component catalogue, and returns a specification. Examples of what the profile should steer:

- many relapses after full reach: open on the reach matrix;
- two or more independent roots: open on the corroboration view;
- hedge loss over time: open on the hardening ladder;
- a very large trace: open on aggregates, with swimlanes filtered to key hops;
- inferred exposure only: say so prominently, and lead with views that do not depend on exact sources.

## 6. Checks before a view is saved

1. **Schema:** the specification parses, components and queries exist, filters use the vocabulary, options are valid.
2. **Data:** each query runs and returns a sensible amount (not empty, not too large for the component).
3. **Provenance:** every anchor in a takeaway resolves; every number or quote in a takeaway is recomputed or matched literally against the data. A takeaway that fails is rewritten or dropped, never shown unchecked.
4. **Render:** the view is drawn headless and screenshotted.
5. **Critique:** a model reads the screenshot against fixed criteria (answers the question, readable, nothing empty or clipped, no misleading emphasis) and returns structured findings; one revision round, then save or fall back.

Saved views record that they passed, and when. Failure never blocks the researcher: the fixed default layout is always available.

## 7. Fixed chrome

The app shell, navigation (swarm, claim, view), the filter bar, label and agent colours, the evidence drawer, anchors and "ask about this", job progress, version history of views, export, and settings (model usage, workspace). Generated views compose with these, so filtering, colour and provenance behave the same everywhere.

## 8. What we take from thimble, and what we leave

Take:
- anchoring every mark to its source, so provenance and "ask about this" come for free;
- a structured brief for views (overview, zoom, filter, details) rather than a free prompt;
- render, look, critique, and keep only what still works;
- checking that quoted excerpts are literal and that cited numbers are where they claim to be;
- fixed chrome around generated content.

Leave:
- **model-written code.** Stemma's data is already typed, so choosing and configuring components covers most needs, and specifications can be checked fully. This removes the sandbox, the kernel and most retry loops. Free-form code cards are phase 3, as an escape hatch, and would need sandboxing then;
- prompts as the design system. Consistency comes from the component library and the checker, not from long style rules;
- the app editing itself.

## 9. Phases

1. **Explorer over stored traces.** Server, queries, component library, fixed chrome, evidence drawer, default views (fixed layout first, then generated), on-demand questions, saved views, export. Built against the ledgers of items 1 and 3.
2. **Jobs.** Load logs (including the new importers and `stemma map`), validate, discover, trace one claim, trace every claim, with progress; every action written to `recipe.log`.
3. **Generated cards.** Free-form analysis code for questions the components cannot answer, sandboxed, with the same checks.

## 10. How we will know it works

- **Task tests with researchers:** a short list of real questions (for example "did the correction reach everyone, and who relapsed?") timed in the explorer against the static reports.
- **View quality:** a gallery of default views over all traces, reviewed by a person; screenshot tests to catch regressions.
- **Provenance:** zero unresolved anchors or unmatched numbers across the gallery.
- **Speed:** views open in under a second for the largest current trace (2,100 mentions); generation and checks under a minute per view.

## 11. Open questions

- Frontend framework, chosen at build time after checking current options.
- Whether views should be exportable as Claude artifacts as well as HTML files.
- How notes and pinned views are shared between researchers (git on the workspace is the default assumption).
- Naming of views, and how stale views are surfaced after a re-trace.
