# STATUS

Updated: see git log. Times are PT (29/30 Sep 2026).

## Environment
- Python 3.11.15; `claude` CLI 2.1.285 at /opt/node22/bin/claude (LLM route via `claude -p`); Chromium at /opt/pw-browsers.
- Keys present (names only): HF_TOKEN. No ANTHROPIC_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY (by owner's choice).
- Free disk at start: 28.8 GB. 4 CPUs, 15 GB RAM.
- Data: HF dataset `aidigestorg/ai-village` downloaded to `data/aivillage/` (2.7 GB); wiki mirror cloned to `data/collusionwiki/`.

## Milestones
- [x] M0 Setup, 21:30: package skeleton, CLI, schema + test, `.gitignore`, cached `claude -p` wrapper.
- [ ] M1 Data
- [ ] M2 Canary swarm
- [ ] M3 Engine
- [ ] M4 Evaluation
- [ ] M5 Reports
- [ ] M6 Write-up
- [ ] M7 Morning report

## Stubbed / skipped
- Operon: not attached, skipped (DECISIONS.md).
- factwash: not installed (blocked by classifier).

## Costs
- LLM via plan: see `python -m stemma status` (costs.jsonl). API spend: $0.
