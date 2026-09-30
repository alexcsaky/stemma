# Design notes for the next version (30 Sep 2026)

Four decisions discussed with the owner after the overnight build. Each note says what was decided, what is still open, and what to build first.

| Note | Question | Status |
| --- | --- | --- |
| [Q1_INPUT_FORMAT.md](Q1_INPUT_FORMAT.md) | Loading any swarm's logs | Decided: the Hugging Face AI Village layout is the default. Built: `--village`, `stemma validate`, `reads.jsonl` support, canary export to this layout with a round-trip test. |
| [Q2_CLAIM_MATCHING.md](Q2_CLAIM_MATCHING.md) | Matching reworded claims; are embeddings worthwhile? | Researched and tested (4 experiments): embeddings are a weak signal here; exact matching plus an LLM judge is the recommended design. |
| [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md) | Tracing every claim, per-agent timelines, link probabilities, copying versus independent discovery | Design written; distinctive-detail markers prototyped; an early claim that the o3 trace missed the fake hash's first posting was wrong and is corrected in the note. |
| [Q4_FAIR_TEST.md](Q4_FAIR_TEST.md) | A fair test against a strong LLM | Design written. Built: task packs, masking, own-seed mode, lenient key, Stemma answering packs. Found: the overnight score relied on answer-key hints (0.778 falls to about 0.60, or 0.41 with names masked, after the exposure-timing fix), the answer key itself misses some mentions, and exposure was counted before the actual read (fixed). Audit checklist: KEY_AUDIT_SAMPLE.md. Analyst sessions not launched (needs go-ahead). |

Also: [O3_GROUND_TRUTH_CHECK.md](O3_GROUND_TRUTH_CHECK.md), three re-derived o3 rows confirmed against the raw public API.
