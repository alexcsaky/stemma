# Decisions log

Format: time (PT), decision, why, how to reverse. Entries marked **[confirm]** are ones the owner should check.

- 21:07 (earlier session) Preflight run; see PREFLIGHT.md.
- 21:20 HF_TOKEN present in this fresh container; using the gated Hugging Face dataset as the primary AI Village source (public API kept as fallback only). Reverse: `--source api` path not needed.
- 21:20 **[confirm]** Operon not attached: skipped entirely; Operon items dropped from M1, M3, M5 (operator notes item 2). `stemma ingest operon` prints a skip notice. Reverse: attach files under `local/operon/` and implement the adapter.
- 21:20 No LLM API keys by owner's choice; all LLM calls go through `claude -p` (haiku for labelling and canary agents, sonnet as the second model family), cached on disk under `cache/llm/`, logged to `costs.jsonl` with cost `plan` (not counted against the $25 cap). No-key provider probes and factwash install were blocked by the auto-mode classifier in the first session and are not retried (owner instruction).
- 21:20 factwash not installed (blocked); mutation labels use deterministic checks plus one `claude -p` pass. Reverse: install factwash and add it to `stemma/engine/labels.py`.
- 21:25 Storage: one Parquet file per dataset at `data/events/<dataset>.parquet` (gitignored); list columns stored as JSON strings. Canary runs are synthetic, small and committed under `runs/canary/<run_id>/` so evaluation is reproducible. Trace ledgers go to `out/ledgers/`, reports to `out/reports/` (committed; none contain private data).
- 21:25 `claude -p` calls use a short custom `--system-prompt` instead of the default Claude Code system prompt, which costs ~4k input tokens per call. Reverse: drop the flag in `stemma/llm.py`.
