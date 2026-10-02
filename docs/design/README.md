# Design notes for the next version (30 Sep 2026)

Four decisions discussed with the owner after the overnight build, and what was built and measured for each.

| Note | Question | Status |
| --- | --- | --- |
| [Q1_INPUT_FORMAT.md](Q1_INPUT_FORMAT.md) | Loading any swarm's logs | Decided: the Hugging Face AI Village layout is the default. Built: `--village`, `stemma validate`, `stemma convert` (flat log plus YAML mapping), `reads.jsonl`, optional tables, plain or gzipped JSON Lines, test-swarm export; round-trip tests. |
| [Q1_IMPORTERS.md](Q1_IMPORTERS.md) | Importers for other frameworks' logs | Built: `stemma import` for OpenTelemetry GenAI, Inspect AI, LangSmith / LangGraph, AutoGen and CrewAI; `stemma map` (LLM-drafted mapping, a person confirms); `ingest hf` (alias `aivillage`); replies as link evidence. Results: [IMPORTERS_RESULTS_2026-10-01.md](IMPORTERS_RESULTS_2026-10-01.md). |
| [Q2_CLAIM_MATCHING.md](Q2_CLAIM_MATCHING.md) | Matching reworded claims; are embeddings worthwhile? | Researched and tested (4 experiments): embeddings are a weak signal inside one swarm; exact matching plus an LLM judge is the recommended design. The judge is available as an option (`--judge`, `--expand`); neither is a net gain yet on the lenient score. |
| [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md) | Every claim, per-agent timelines, link probabilities, copying versus independent discovery | Built: distinctive-detail markers and marker expansion, ranked alternative parents, independent-source counts (match the key on 366 of 366 corroborated mentions; shown in reports). Built (1 Oct): calibrated link probabilities over candidate sources, own earlier belief and independent origin ([Q3_PROBABILITIES.md](Q3_PROBABILITIES.md)). Built (1 Oct): tracing every claim without a seed, `stemma trace-all` ([TRACE_ALL.md](TRACE_ALL.md)). |
| [Q4_FAIR_TEST.md](Q4_FAIR_TEST.md) | A fair test against a strong LLM | Run: 10 blind Opus analysts on test packs; rebuilt answer key; causal re-runs. Current result on the rebuilt key: Stemma leads except on the lenient score with names hidden (0.85 against 0.95). Claims are usually overdetermined; Stemma's top 3 candidates contain a real cause in 39 of 40 testable cases. Next: repeat analyst runs (needs the owner's go-ahead). |
| [Q7_EXPLORER.md](Q7_EXPLORER.md) | A local explorer with generated views | Design agreed in outline (1 Oct 2026): `stemma serve`, fixed chrome plus LLM-written view specifications over a Stemma component library, stored per trace with on-demand views, checked before saving; phases: explore, run jobs, generated cards. Built (1 Oct): phase 1, explorer over stored traces ([EXPLORER_PHASE1.md](EXPLORER_PHASE1.md)): 213 of 214 traces with a generated, checked default view; 0 unresolved anchors across the gallery; largest trace opens in under a second. |

Results: [Q2_RESULTS.md](Q2_RESULTS.md) (1 Oct 2026): `stemma trace --match llm` (statement extraction, shortlist, LLM judge, field labels) on two paraphrase-condition test swarms and the five existing test-swarm runs.

Also: [O3_GROUND_TRUTH_CHECK.md](O3_GROUND_TRUTH_CHECK.md) (three re-derived o3 rows confirmed against the raw public API) and [KEY_AUDIT_SAMPLE.md](KEY_AUDIT_SAMPLE.md) (40 judge-versus-key disagreements, marked).

Correction: an earlier claim that the o3 trace missed the fake hash's first posting was wrong (see the Q3 note).

Refresh: [REAL_DATA_REFRESH.md](REAL_DATA_REFRESH.md) (real-data traces re-run with the current engine and rules-only labels; old against new numbers; marker expansion on the o3 core trace adds 1,086 events, mostly noise).

Validation: [VALIDATION_PROTOCOL.md](VALIDATION_PROTOCOL.md) (development against held-out data, freeze rules, what may be tuned, how results are reported) and [HELDOUT_V1_RESULTS_2026-10-01.md](HELDOUT_V1_RESULTS_2026-10-01.md) (frozen baseline of `main` at `c0403b0` on held-out set v1: lenient edge F1 0.61 with a read log, 0.18 without; recall is the gap). Scorer: `scripts/heldout_score.py`. Human markup kit: `tools/markup/`.

Exposure without a read log: [EXPOSURE_NO_READS.md](EXPOSURE_NO_READS.md) (per-turn context windows: turns, synchronous rounds checked against copied markers, rooms named after agents, recency; own notes ranked first. Development data with reads removed: lenient parent precision 0.31 to 0.96 on the canary runs, 0.27 to 0.81 on a new pharmacy-brief swarm; correction reach error 0.30 to 0.02. Not yet scored on held-out data).

Held-out rescoring after matching, probabilities and exposure: [HELDOUT_V1_RESCORE_2026-10-01.md](HELDOUT_V1_RESCORE_2026-10-01.md).

Fix batch 1: [FIX_BATCH_1.md](FIX_BATCH_1.md) (2 Oct 2026; development data only): `--match llm` mention loss on large swarms traced to unreported confirmed lineages and fixed; claims with neither a figure nor a name seeded from their description; the judge compares against a written claim description (`claim_text`); a trace-all membership check (small effect; the AI Village over-merge remains); the verbatim lift adopted at 12 tokens. New development swarms in `runs/dev2/` (`stemma canary run --config dev:<scenario>:<design>`), packs via `scripts/dev_packs.py`.

Independent sources: [INDEPENDENT_SOURCES.md](INDEPENDENT_SOURCES.md) (2 Oct 2026; development data only): the effective number of independent sources per mention now follows candidate sources transitively over the whole ledger, treats a probable independent origin as a source, ignores questions, corrections and stray lineages, and infers sub-team boards from who writes in them when there is no read log. New corroboration development swarms with sub-teams that meet (`--config dev:<orchard|estuary>:corr`). Results: [INDEPENDENT_SOURCES_RESULTS_2026-10-02.md](INDEPENDENT_SOURCES_RESULTS_2026-10-02.md).
