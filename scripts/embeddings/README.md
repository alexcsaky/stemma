# Embedding experiments (Q2)

Run with a separate environment (CPU torch plus `sentence-transformers`); these are not Stemma dependencies.

- `exp.py MODEL[,MODEL...]`: ranks all test-swarm sentences by similarity to each planted claim, three conditions (raw, names hidden, names and numbers hidden).
- `extract.py RUN_DIR/`: splits sentences into structured statements with `claude -p --model haiku` (batched, cached in `cache/`).
- `exp_fields.py RUN_DIR/ [MODEL]`: compares embedding whole sentences against embedding the extracted "about" field.

Results: `docs/design/Q2_CLAIM_MATCHING.md`.
- `exp_fields2.py RUN_DIR/`: the same, scored only on sentences that produced statements, plus a direct decoy test on statements carrying 37.4.
- `judge.py`: an LLM judge (Haiku) on the 37.4 statements.
