# Stemma internal interfaces

The code is the source of truth (`stemma/schema.py`); this file explains the contracts between components so they can be built in parallel.

## 1. Event table (adapters write, engine reads)

`data/events/<dataset>.parquet`, written with `stemma.schema.write_events(rows, path)`; read with `read_events(dataset_or_path)` (sorted by ts).
Canary runs: `data/events/canary_<run_id>.parquet`.

| field | type | notes |
| --- | --- | --- |
| event_id | str | unique within dataset; for AI Village use the source row id; wiki `rev:<revision id>`; canary `c<seq>` |
| dataset | str | `aivillage`, `wiki`, `canary_<run_id>` |
| ts | str | ISO 8601 UTC with microseconds and `Z` (`stemma.schema.iso`) |
| actor | str | display name (`o3`, `Claude Opus 4`, human handle, wiki editor name, canary agent name) |
| actor_model | str/null | model string when known |
| channel | str | `general` (AI Village chat room name), `memory:<actor>`, `computer:<actor>`, wiki page title, canary `board` / `dm:<a>-><b>` / `memory:<a>` |
| kind | str | message, memory, revision, tool_call, tool_result, file, read |
| text | str | for wiki revisions: the text ADDED by this revision (diff vs previous revision of same page) |
| audience | list/null | actors who could see it (inferred) |
| readers | list/null | observed reads only (canary; null elsewhere) |
| refs | list of dict | `{"type": reply|mention|attribution|read|identity|parent_rev, "target": str, "text": str?}`; a canary `read` event has `refs=[{"type":"read","target":<event_id read>}]` |
| raw_ref | str | pointer back to source (`events.jsonl.gz:<id>`, `revisions.jsonl:<line>`, ...) |

## 2. Canary run folder (`runs/canary/<run_id>/`)

- `events.jsonl`: event rows exactly as in section 1 (including `kind="read"` events, one per item an agent was shown).
- `ground_truth.json`:

```json
{
  "run_id": "...", "config": "default", "agents": [{"name": "A01", "model": "haiku"}],
  "parent_rule": "text explaining how true parents were derived from the read log",
  "claims": [
    {"claim_id": "canary_<slug>", "token": "<unique canary token>", "number": "37.4",
     "seed": {"strings": ["..."], "regexes": ["..."]},
     "origin_event": "c12", "origin_actor": "A03",
     "correction_event": "c80", "correction_actor": "A07",
     "decoy_events": ["c33"]}
  ],
  "mentions": [{"event_id": "c12", "claim_id": "canary_x", "actor": "A03", "ts": "...", "is_decoy": false,
                 "is_correction": false, "planted_labels": ["hedge_dropped"]}],
  "edges": [{"child_event": "c20", "parent_event": "c12", "claim_id": "canary_x", "evidence": "read c12 at ..."}],
  "correction_reach": {"canary_x": {"claim_actors": ["A03", "..."], "corrected_actors": ["..."], "reach": 0.5}},
  "cost": {"calls": 0, "input_tokens": 0, "output_tokens": 0, "notional_usd": 0.0}
}
```

A "mention" is event-level: one mention per (event, claim). Ground-truth mentions are events whose text contains the claim (by token, number or clear paraphrase; the run decides by construction and by exact matching, and documents how).

## 3. Trace ledger (`stemma trace` writes, eval and report read)

`out/ledgers/<dataset>__<seed_id>.jsonl`, one JSON object per line, discriminated by `"type"`:

- `{"type": "meta", "dataset", "seed_id", "seed": {...}, "created": iso, "n_events_scanned", "labeller"}`
- `{"type": "mention", "mention_id": "<claim_id>:<event_id>", "claim_id", "event_id", "actor", "ts", "channel", "kind", "span_text", "text" (full event text, truncated to 4000 chars), "stance", "certainty", "cited_source", "unit_values": {...}, "is_root": bool, "cluster": "claim"|"decoy"|"<other lineage id>", "raw_ref"}`
- `{"type": "edge", "child_mention", "parent_mention", "grade": "A|B|C|D", "score": float, "evidence": {"text": str, "raw_refs": [...]}, "labels": [...], "label_rationale": str, "labeller": "rule"|"llm:haiku", "alternatives": [{"parent_mention", "grade", "score", "p"}], "p", "p_rank", "p_own", "p_independent", "p_unlisted", "chosen_by": "probability"|"rule"}`. The `p` fields are link probabilities (`stemma/engine/probs.py`, `docs/design/Q3_PROBABILITIES.md`): over every candidate source plus independent origin, summing to one; `p_own` sums the actor's own candidates; `p_unlisted` is the mass on candidates beyond the listed alternatives. Mentions carry `p_independent` too (1.0 for a root with no candidate). Absent when the weights are switched off (`STEMMA_PROB_WEIGHTS=off`). Independent-source counts per mention are computed from these rows by `stemma/engine/sources.py` (`docs/design/INDEPENDENT_SOURCES.md`); fair-test answers carry them on each edge as `independent_sources` (`STEMMA_SOURCES=off` leaves them out).
- `{"type": "correction_reach", "claim_id", "corrections": [mention_id...], "claim_actors": [...], "corrected_actors": [...], "reach": float, "relapses": [{"mention_id", "actor", "ts"}], "matrix": {"actors": [...], "times": [iso...], "states": [[state...]...]}}` where state is one of `unaware, exposed, asserted, doubted, corrected, relapsed`.
- `{"type": "coverage", "channels_not_observed": [...], "edge_grade_share": {"A": f, "B": f, "C": f, "D": f}, "rows_missing_ts": int, "identity_ambiguity": str, "notes": [...]}`
- `{"type": "check", "mention_id", "check_type": "verification_claim_without_check"|"tool_check", "detail": str}`

The "main chain" for the hardening ladder is the root-to-leaf path with the most edges carrying mutation labels (ties: longest).

## 4. Trace-all output (`stemma trace-all <swarm>` writes; the explorer's `claims()` query reads)

`out/traceall/<swarm>/`, written whole on every run (`docs/design/TRACE_ALL.md`):

- `claims.jsonl`: one `meta` row, then one `claim` row per claim stated by at least `--min-agents` agents, in rank order.
  - `{"type": "meta", "swarm", "source", "family", "created", "settings": {"llm", "min_agents", "start", "end", "extract_model", "judge_model", "k", "tau", "pair_batch", "extract_batch", "embeddings", "rank_weights", "extract_prompt", "check", "consolidate", "consolidate_split", "consolidate_assign", "move_from_major", "join_share"}, "counts": {"events", "texts", "statements", "micro_claims", "pairs_shortlisted", "pairs_same", "pairs_covers", "rounds", "round<N>": {"units", "pairs", "joined"}, "check", "consolidate": {"split_prompts", "claims_split", "claims_added", "majors", "assign_prompts", "units_judged", "moved", "attached", "majors_joined", "joins_asked", "joins_confirmed"}, "claims", "attached", "claims_traced", "claims_one_agent"}, "llm": {"extract_prompts", "judge_prompts", "judge_failed", "calls" (real, uncached calls in this process), "calls_by_model", "notional_usd", "llm_seconds"}, "seconds": {"texts", "statements", "grouping", "tracing", "total"}}`
  - `{"type": "claim", "claim_id": "claim_<n>", "rank", "title", "score", "signals": {"agents_reached", "value_changed", "hardened", "correction_gap", "unbacked_verification", "relapsed"}, "agents", "n_agents", "agents_reached", "n_reached", "mentions", "statements", "hops", "roots", "first_ts", "last_ts", "values", "certainty_trend", "labels": {label: count}, "grades": {grade: count}, "corrections", "correction_reach", "not_reached_by_correction", "relapses", "relapse_share", "unbacked_verifications", "independent_sources", "statement_ids", "attached_statement_ids", "ledger": "ledgers/<claim_id>.jsonl"}`
- `statements.jsonl`: every statement, `{"type": "statement", "statement_id": "<event_id>[@<piece>]#<k>", "event_id", "actor", "ts", "channel", "kind", "sentence", "about", "value", "unit", "hedged", "negated", "source", "stance", "claim_id"}`. Claims stated by one agent only appear here and nowhere else.
- `ledgers/<claim_id>.jsonl`: a trace ledger as in section 3, with `meta.seed_id` = the claim id, `meta.claim.title`, `meta.matcher: "traceall"`, and on each mention `statement_id` and `statement` (the fields above; `attached: true` for a statement about several facts that covers this claim but belongs to another).
