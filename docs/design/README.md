# Design notes for the next version (30 Sep 2026)

Four decisions discussed with the owner after the overnight build. Each note says what was decided, what is still open, and what to build first.

| Note | Question | Status |
| --- | --- | --- |
| [Q1_INPUT_FORMAT.md](Q1_INPUT_FORMAT.md) | Loading any swarm's logs | Decided: the Hugging Face AI Village layout is the default format, plus optional `reads.jsonl` and `reply_to_id`. `--village` option added. |
| [Q2_CLAIM_MATCHING.md](Q2_CLAIM_MATCHING.md) | Matching reworded claims; are embeddings worthwhile? | Researched and tested: embeddings as one shortlist signal only; an LLM judge decides. |
| [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md) | Tracing every claim, per-agent timelines, link probabilities, copying versus independent discovery | Agreed in principle; design written. |
| [Q4_FAIR_TEST.md](Q4_FAIR_TEST.md) | A fair test against a strong LLM | Design written for review; not run. |
