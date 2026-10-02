# Explorer, phase 1: built and checked (1 Oct 2026)

Implements phase 1 of [Q7_EXPLORER.md](Q7_EXPLORER.md): `stemma serve`, a local web app over stored traces. Development data only: the canary runs, `out/traceall/*`, and the AI Village and collusion.wiki ledgers already in the repository. No held-out data was opened. No engine behaviour changed: the explorer only reads ledgers and trace-all output, and the ledgers needed no new fields.

## Bottom line

- `python -m stemma serve` opens a local web app over every trace in `out/ledgers` and `out/traceall`: 11 swarms, 743 claims, 214 traces with a ledger on disk. A swarm opens on its claims ranked by interest; a claim opens on its default view; every mark opens an evidence drawer with both raw texts, the highlighted spans, the link's grade, labels with rationale, and the candidate sources with probabilities, including own earlier belief and independent origin.
- All 16 components of section 5 are built (the 15 in the brief plus the agent profile), with the fixed chrome of section 7: navigation swarm > claim > view, a filter bar over the fixed filter vocabulary, actor and label colours, the drawer, anchors on every mark, export.
- Views are JSON specifications. Every trace has a fixed default layout (rules over a deterministic trace profile, no LLM). LLM-chosen defaults and "ask a question" views pass the five checks of section 6 before they are saved; a failure falls back to the fixed layout.
- **Generated defaults for every trace:** 213 of 214 traces have a generated default view that passed all five checks; 1 (`aivillage/claim_0799`) failed its schema check twice and stays on the fixed layout. Across the gallery: 214 views rendered, 19,413 anchors drawn, **0 unresolved**, 0 component errors, 0 empty components. 209 of the 213 defaults keep a takeaway that passed the provenance check (3 never had one, 1 was dropped after its rewrite failed).
- **Speed:** the largest trace (`aivillage/o3_env_matrix`, 2,100 mentions, 12 MB ledger) opens in 0.68 to 0.80 s with its ledger cold and 0.25 to 0.36 s warm (test `test_largest_trace_opens_in_under_a_second`); every gallery view was ready in at most 0.60 s.
- **Cost:** 882 `claude -p` calls in all for this work, no errors, $18.36 notional on the plan: 598 Claude Haiku 4.5 ($8.95), 284 Claude Sonnet ($9.41). The views in the workspace now account for 874 of those calls ($17.99); the rest were development runs. Plus three unlogged one-off `claude -p` probes (JSON output, image input, model check).

## How to run it

```bash
pip install -e ".[dev]"
python -m stemma serve                     # http://127.0.0.1:8765/, workspace ./workspace
python -m stemma views defaults            # generate and check a default view for every trace (LLM)
python -m stemma views ask --swarm aivillage --claim o3_list_core -q "Which agents never saw the correction?"
python -m stemma views export --swarm aivillage --claim o3_list_core --out list.html
python -m stemma views gallery             # render every default view into workspace/gallery/
pytest -q tests/test_explorer.py tests/test_explorer_ui.py
```

Generated outputs (views, exports, screenshots, gallery, LLM log, `recipe.log`) live in the workspace folder, which is ignored by git. The screenshots in [explorer/](explorer/) are copies made for this note.

## Choices

**Backend: Python standard library (`http.server`, threaded).** The engine is Python and the explorer reuses it directly (`load_ledger`, `Trace`, `key_hops` from the report, `summarise` from trace-all, `markers` and `sources` from the engine), so the backend adds no dependency. It is a single-user local tool answering small JSON queries; a framework (FastAPI or Starlette with uvicorn) would add install weight for routing we do not need. Job progress for generated views is polled rather than streamed (phase 2's long jobs may justify server-sent events).

**Frontend: Preact 11 with htm, no build step; Vega-Lite 6 for generic charts.** Checked on 1 Oct 2026 against the npm registry: Preact 11.0.0, htm 3.1.1, Svelte 5.57.1, Vega 6.4.0, Vega-Lite 6.4.3, vega-embed 7.3.0. Preact's own v11 guide documents a no-build workflow with import maps, which is what this uses. Reasons:
- `pip install` is enough to run it: the 17 kB of Preact and htm are vendored as ES modules in `stemma/explorer/static/vendor/` with their licences; no Node toolchain and no built bundle in git.
- React's component model, so the component library reads like ordinary React code; Svelte would have needed a compile step for every edit.
- The same modules, as `data:` URLs in an import map, make an exported view one self-contained HTML file that works offline.
- Vega-Lite gives the generic chart a declarative, checkable grammar (fields are validated against the query's row fields; data and URLs are refused), which fits views being specifications rather than code. It is loaded only when a view has a chart.
- Trees and swimlanes are hand-drawn SVG: the layout follows the existing report (rows by depth-first order with the main chain first, columns monotone in time, quiet gaps compressed), computed in the browser so filters re-lay it out. A layered-graph library was not needed for trees with one parent per mention.

**Swarms.** A seeded ledger's dataset `canary_<run>` and the trace-all swarm `<run>` are the same swarm, so seeded and trace-all claims of a run appear together. Seeded claims get the same claim row as trace-all claims (computed with `traceall.summarise`, cached by file size and time). The 529 AI Village trace-all claims whose ledgers are not committed are listed, greyed out, with the command that regenerates them.

**Anchors.** `m:<mention id>`, `e:<mention id of the edge's child>` (one chosen edge per mention in every ledger), `ev:<event id>`, and `c:<claim id>` for claims on the swarm home. Every component puts `data-anchor` on its marks; charts get it on each SVG mark after Vega draws (a bar that aggregates rows links to the first row of its group).

**Probabilities.** The sources panel and the drawer show every listed candidate with its probability, the actor's own earlier belief (`p_own`), independent origin (`p_independent`) and the unlisted remainder, so they sum to one; it says when the rule chose the parent and its rank by probability, and that a probability prices the key's convention, not sole cause (Q3_PROBABILITIES.md). Ledgers without probabilities (the dry run) say so.

## Data interface

The typed queries of section 4, in `stemma/explorer/queries.py`: `claims`, `mentions`, `edges`, `reach`, `sources`, `checks`, `coverage`, `markers`, `agents`, `evidence`. Filters are the fixed vocabulary (time range, agents, channels, labels, grades, stances, kinds, probability threshold); a view's filter, the filter bar and a component's own filter intersect. Raw text leaves the server only through `evidence(mark)`. Two derived additions: `edges` also returns the nodes it touches, so a tree can be drawn from one answer, and `reach` returns each actor's first mention, correction and relapse so matrix cells carry anchors.

## Views and their checks

A view specification (`stemma/explorer/specs.py`) is `{title, for: {swarm, claim, ledger_hash}, why, question, filter, layout: [{component, query, filter, options, title, text}], made_by, checks}`. A view whose ledger hash no longer matches is marked stale.

**Trace profile** (`profile.py`, deterministic): size, actors, exposure observed or inferred, grade mix, labels, corrections and their reach, relapses (and after the first correction), roots and other lineages, independent sources, values, hedging trend, checks, the strongest rare details, a "shape" list (large, inferred_exposure, relapse_after_full_reach, correction_gap, multiple_independent_roots, hedge_loss, number_change, unbacked_verification, rare_details), and up to about a dozen notable mentions with anchors, times and excerpts: the only things a takeaway may cite.

**Fixed default layout** (no LLM): stat tiles, a takeaway written from templates over the profile (so every figure and anchor in it is recomputed), then reach matrix when there are corrections or relapses, lineage tree up to 150 mentions or swimlanes above (key hops above 300), hardening ladder on hedge loss, change strip, corroboration when there are several roots, the sources panel on the most contested cross-actor hop, rare-detail trail, checks, coverage and the mentions table.

**Generated views** (`generate.py`): the default view uses Claude Haiku (`haiku` alias, `claude-haiku-4-5-20251001`) given the profile and the component catalogue; questions use Claude Sonnet (`sonnet` alias, which resolved to `claude-sonnet-5-5`, checked from the session's init message) given the profile plus a per-actor digest (first mention, first correction, relapses, reached or not, with anchors), and the element the question is about when it starts from alt-click or "Ask about this". Swarm questions get a digest of the top 40 claims and the agents. Then, in order:

1. **Schema**: components and queries exist and match, the component works in this scope (claim or swarm), filters use the vocabulary, options have valid types and values, a chart's fields exist in its query's rows and it loads no data. One repair round with the error list.
2. **Data**: every query runs with its filters and returns something, not more than the component can draw; named agents, channels and mentions exist. Shares the repair round.
3. **Provenance** (`provenance.py`): every anchor resolves; every sentence with a figure cites one; every number is in the profile, the claim row, the digest or the cited mentions' texts; every time is the time of a cited mention; every date is a date of the trace; every quote appears literally in a mention (text or matched span). One rewrite round with the problems and the valid anchors; then the takeaway is dropped and the view says so.
4. **Render**: the draft is drawn in headless Chromium (Playwright); every component must report `ok` (not empty, no error) and every anchor drawn on the page must resolve on the server. A full-page screenshot is kept.
5. **Critique**: Claude Sonnet reads the screenshot (passed as an image through `claude -p --input-format stream-json`, tools off) against fixed criteria (answers the question or tells the claim's story; readable; nothing empty, broken or clipped; no misleading emphasis) and returns findings with severities. On "revise" with a high-severity finding, one revision round, and the revision must pass checks 1 to 4 again; if it fails, the first version is kept.

A failed attempt is saved under `views/<swarm>/<claim>/failed/` with its log, and the fixed layout stays. Saved views record the checks' log, the critique findings, the provenance details, the anchor count and the time to render.

### What happened when generating the defaults

`python -m stemma views defaults` over all 214 traces, 5 at a time: median 23 s per view, at most 46 s (two model calls, a render and a critique, often a rewrite and a revision). Counts for the 213 saved defaults:

| Step | Views | What it caught |
| --- | --- | --- |
| Schema/data repair round | 47 | mostly stat-tile field names outside the list, components used outside their scope (an agent profile in a claim view), filters that left a component empty |
| Takeaway rewrite after a provenance failure | 115 | numbers not in the data, times that were not the time of a cited mention, bracketed ids that are not anchors, non-literal quotes |
| Takeaway dropped after the rewrite | 1 | |
| Critique verdict "revise" (high-severity finding) | 127 | takeaways whose counts disagreed with the drawn components (relapse events against relapsing actors, "3 agents" against 2 in the matrix), titles promising more than the panel shows, swimlanes too dense to read |
| Revision that failed checks 1 to 4 (first version kept) | 0 | |

The critique produced 224 high-severity and 515 low-severity findings over the 213 views. What the generated defaults open on (first component after the tiles and takeaway): reach matrix 85, corroboration 45, swimlanes 24, hardening ladder 16, lineage tree 14, mentions table 14, change strip 13, checks 1, marker trail 1. The sources panel was chosen only 5 times and the generic chart 4 times; the fixed layout always includes the sources panel.

**Checker fixes made after reading the first pass**, then the affected views were regenerated with `--force` (cached prompts, so only the checks and critiques re-ran where possible): anchors listed in one bracket (`[m:a, m:b]`) are now split rather than rejected; "5 separate" is no longer read as a date in September; the rule "every sentence with a figure cites an anchor", which I had added beyond the design, was relaxed to the design's rule (anchors resolve, numbers are recomputable), since it dropped 19 takeaways whose aggregate sentences were correct; and a bracketed id that is not an anchor (`[claim_0046]`) is now a provenance failure, after one slipped through into a saved view. 42 earlier versions are kept in the workspace as superseded history.

### Questions

Four questions asked from the command line, all saved and pinned with their checks passed: "Which agents never saw the correction, and who relapsed after it?" (o3 list core), "Which claims spread furthest while their correction missed someone?" (AI Village, swarm view), "Do the independent origins look like real corroboration or one source copied?" (a corroboration canary), "Show me every place the fake sheet name appears, and who carried it first." (o3 environment matrix). Three needed a revision after the critique. The first answer noted that the two humans listed as never reached by the correction appear only once each, and that that mention is itself a correction: a detail neither the reach matrix nor the claim row states.

## Tests

- `tests/test_explorer.py` (no browser, no LLM): index of seeded and trace-all claims, Operon excluded; every query and filter, rejection of unknown filters and labels; evidence with both texts and spans; source probabilities summing to one; the fixed layout of all 214 traces passing the schema and provenance checks; the schema checker rejecting bad specifications; the provenance checker catching an unresolved anchor, an invented number, a wrong time and a non-literal quote (and accepting a quote that lies beyond the 4,000 characters a ledger stores); staleness; the API and a self-contained export.
- `tests/test_explorer_ui.py` (Playwright, headless Chromium at `/opt/pw-browsers/chromium`): a screenshot test for each of the 16 components, the drawer and a dark-mode view against baselines in `tests/explorer_snapshots/` (fails when more than 2% of pixels differ); each component must render `ok`, draw anchors and leave none unresolved; default views of one trace per swarm plus the largest render with no unresolved anchor and no error (`STEMMA_UI_FULL=1` renders all 214); the largest trace opens in under a second; an export opens offline with no network request and every drawn anchor's evidence embedded.

Results: the full suite passes (144 passed, 2 skipped; 32 of them new). `STEMMA_UI_FULL=1` over all 214 traces first failed on 3 of 7 runs: a page occasionally got HTTP 400 from `/api/view`. Cause: the rare-detail marker cache was written non-atomically, and the view's trace profile and the marker query, arriving together on a fresh workspace, could read the half-written file. Fixed by writing every cache and view file through a temporary file and rename, and by computing a ledger's markers once under a lock; a regression test hits the profile and the marker query from 8 threads at once (it was not shown to fail before the fix, since the race needs the timing of real requests). After the fix the full run passed on all 5 attempts.

## Gallery

`python -m stemma views gallery` renders the default view of every trace into `workspace/gallery/` (a full-page screenshot each, an index page and `report.json`). Copies for this note:

| | |
| --- | --- |
| ![gallery](explorer/00_gallery.jpg) | Gallery index: 214 traces, 213 generated defaults, 19,413 anchors, 0 unresolved |
| ![home](explorer/01_home.jpg) | Swarms |
| ![swarm](explorer/02_swarm_aivillage.jpg) | Swarm home (AI Village): claims ranked by interest |
| ![default](explorer/03_default_claim_0046.jpg) | Generated default: the 93 RSVPs claim (trace-all), opening on the reach matrix |
| ![question](explorer/04_question_o3_list_core.jpg) | A question view: who never saw the correction, and who relapsed |
| ![largest](explorer/05_largest_o3_env_matrix.jpg) | The largest trace (2,100 mentions) |
| ![corroboration](explorer/06_corroboration_canary.jpg) | Six independent roots in a corroboration canary |
| ![fixed](explorer/07_fixed_layout_orrin.jpg) | The fixed layout (no LLM) |
| ![drawer](explorer/08_drawer.jpg) | Evidence drawer: both texts, spans, labels, sources with probabilities |
| ![dark](explorer/09_dark_wiki.jpg) | Dark mode, collusion.wiki |
| ![swarmq](explorer/10_swarm_question.jpg) | A swarm-level question |

## What is weak

1. **The number check is lenient.** A number passes if it appears anywhere in the profile, the claim row, the digest or the cited texts, so a true number can be attached to the wrong thing ("4 agents" where the profile's 4 counts something else). The critique round caught such errors in the runs above (it reads the takeaway against the drawn components), but nothing proves it catches all.
2. **The critic sees a screenshot, not the data.** It judges readability and consistency between components; it cannot check a figure against the ledger beyond what is drawn.
3. **Cold markers.** The rare-detail scan of the largest trace takes about 1.3 s the first time; `stemma serve` computes it for every trace in the background and caches it by ledger hash. A view with a marker trail opened in the first minute of a fresh workspace can take longer than a second.
4. **Large trees.** Lineage trees above about 450 mentions switch to key hops, and swimlanes above 600; dense traces (AI Village) still give crowded swimlanes. Overlapping change chips are left out (they remain in the tooltip and the change strip).
5. **Exports of large traces** embed evidence only for marks drawn on the page (all mentions up to 400): rows on later pages of a table do not open offline in larger traces.
6. **Not built in phase 1** (as scoped): running jobs from the app (phase 2), generated code cards (phase 3), comparing two claims or runs side by side, notes, PNG export (the gallery screenshots come from the headless renderer, not the app), Claude artifact export.
7. **Generated views depend on one model's choices** and on prompts tuned on a handful of traces while building; their quality was judged by the critique and by reading a sample, not by the researcher task tests of section 10.
