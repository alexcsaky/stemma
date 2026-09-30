# STATUS

Updated: see git log. Times are PT (29/30 Sep 2026).

## Environment
- Python 3.11.15; `claude` CLI 2.1.285 at /opt/node22/bin/claude (LLM route via `claude -p`); Chromium at /opt/pw-browsers.
- Keys present (names only): HF_TOKEN. No ANTHROPIC_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY (by owner's choice).
- Free disk at start: 28.8 GB. 4 CPUs, 15 GB RAM.
- Data: HF dataset `aidigestorg/ai-village` downloaded to `data/aivillage/` (2.7 GB); wiki mirror cloned to `data/collusionwiki/`.

## Milestones
- [x] M0 Setup, 21:30: package skeleton, CLI, schema + test, `.gitignore`, cached `claude -p` wrapper.
- [x] M1 Data, ~21:25: `ingest aivillage` 3,854 rows (8 to 17 Jun 2025, HF dataset); `ingest wiki` 14,591 revisions, counts match (13,403 DSEWiki, 3,102 names, 1,741 multi-/16); `ingest operon` prints skip notice (not attached). Schema tests per adapter. `ingest canary` pending the canary module.
- [ ] M2 Canary swarm
- [~] M3 Engine: `trace` works for aivillage (o3_list, o3_list_core), wiki (4 precision figures, scope-redacted) and canary; LLM label pass running
- [~] M4 Evaluation: harness + timestamp baseline + LLM-analyst baseline written; dry canary run: Stemma edge F1 0.951 vs timestamp 0.020 (dry run is scripted and partly circular, see DECISIONS); real run pending
- [~] M5 Reports: renderer done; readability fixes for large ledgers in progress
- [ ] M6 Write-up
- [ ] M7 Morning report
- [x] S2 PROV-JSON + Docent-style export (`python -m stemma export`)
- [~] S1 discovery scan (subagent running)

## Stubbed / skipped
- Operon: not attached, skipped (DECISIONS.md).
- factwash: not installed (blocked by classifier).

## Costs
- LLM via plan: see `python -m stemma status` (costs.jsonl). API spend: $0.
