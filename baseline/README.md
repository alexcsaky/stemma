# Frozen baseline: Stemma main at c0403b0, rules only

- Scored 1 Oct 2026, once, after key.json files were committed (da59c2a).
- Command (from a stemma checkout whose `stemma/` is identical to c0403b0): `python scripts/heldout_score.py ../heldout/v1 --run`
- Stemma: `python -m stemma.fairtest.answer <pack>` defaults (decoy gate, correction anchor, value learning on; no `--llm`, `--judge` or `--expand`); no STEMMA_* environment variables set. No LLM calls.
- Answers: `v1/<swarm>/packs/<reads|noreads>/answer.stemma.json`. Scores: `scores_c0403b0.md` / `.json`.
