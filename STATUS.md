# STATUS

Updated: see git log. Times are PT (29/30 Sep 2026).

## Environment
- Python 3.11.15; `claude` CLI 2.1.285 at /opt/node22/bin/claude (LLM route via `claude -p`); Chromium at /opt/pw-browsers.
- Keys present (names only): HF_TOKEN. No ANTHROPIC_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY (by owner's choice).
- Free disk at start: 28.8 GB. 4 CPUs, 15 GB RAM.
- Data: HF dataset `aidigestorg/ai-village` downloaded to `data/aivillage/` (2.7 GB); wiki mirror cloned to `data/collusionwiki/`.

## Milestones
- [x] M0 Setup (21:30): package skeleton, CLI, schema + tests, `.gitignore`, cached `claude -p` wrapper.
- [x] M1 Data (~21:25): `ingest aivillage` 3,854 rows (8 to 17 Jun 2025, HF dataset); `ingest wiki` 14,591 revisions, all four release counts match; `ingest operon` prints skip notice (not attached); `ingest canary` writes one table per run. Schema test per adapter.
- [x] M2 Canary swarm (21:47): runs `default-12a-s1` (12 agents, 8 haiku + 4 sonnet, 72 calls), `default-12a-s2` and `default-12a-s3` (held out), `corroboration-15a-s1` and `-s2` (S3), and a scripted dry run. Every read logged; planted ground truth per run.
- [x] M3 Engine: `trace` for aivillage (`o3_list`, `o3_list_core`, `o3_env_matrix`), wiki (four precision figures, scope-redacted) and canary; ledger with mentions, graded edges, labels, correction reach, coverage, checks.
- [x] M4 Evaluation (final ~03:15, after review fixes): five real LLM canary runs, 24 claims: Stemma edge F1 0.751 (rules only 0.778), timestamp 0.007, LLM analyst 0.126; held-out seeds 2+3: 0.733 / 0.762 / 0.014 / 0.145. o3 hop recall 23/24.
- [x] M5 Reports: swimlane tree, key-hops view, ladder, correction-reach matrix, coverage, checks; HTML + PNG per ledger in `out/reports/`.
- [x] M6 Write-up (23:55): README, WRITEUP (under 800 words), DEMO_SCRIPT.
- [x] M7 Morning report (08:28): final pytest (35 passed) and eval recorded in MORNING_REPORT.md
- [x] S1 discovery scan (`python -m stemma discover`; `docs/DISCOVERY.md`): new episode "Environment Matrix" false action claim (Aug 2025).
- [x] S2 PROV-JSON + Docent-style export (`python -m stemma export`).
- [x] S3 corroboration canary config (`--config corroboration`; `docs/CANARY.md`).

## Stubbed / skipped
- Operon: not attached, skipped (DECISIONS.md).
- factwash: not installed (blocked by classifier).

## Costs
- LLM via plan (claude -p): 6,414 calls, 12.6M input / 2.1M output tokens, notional $41.84 (plan, not API) at 04:50. API spend: $0.
