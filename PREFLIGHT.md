# Preflight (run 29 Sep 2026, 21:07 to 21:12 PT)

PREFLIGHT: 2 FAIL (no-key LLM completion probes blocked by the session's auto-mode classifier: using `claude -p` as the operator notes intend; factwash install from GitHub blocked by the classifier: deterministic checks only). HF rows re-run 29 Sep ~21:20 PT in a fresh container with `HF_TOKEN` set: all pass.

Superseded first-run summary: PREFLIGHT: 4 FAIL (HF_TOKEN absent so `hf auth whoami` and the gated SCHEMA.md download fail: using the public AI Village API; no-key LLM completion probes blocked by the session's auto-mode classifier: using `claude -p` as the operator notes intend; factwash install from GitHub blocked by the classifier: deterministic checks only).

| # | Check | Command run | Result | Fallback if FAIL |
| --- | --- | --- | --- | --- |
| 1a | Create, edit, delete a scratch file | `echo > scratch_probe.txt; echo >> ...; rm ...` | PASS | |
| 1b | Run a shell command | many (this table) | PASS | |
| 1c | git commit and push to `overnight/build` | `git commit` + `git push -u origin overnight/build` of this file | PASS (see commit that adds this file) | |
| 1d | Actions blocked by the session's auto-mode classifier | reading `/root/.ccr/README.md` and proxy status; no-key completion calls to LLM providers; `pip install git+https://github.com/collapseindex/factwash` | 3 actions denied (no approval prompt possible, owner asleep) | not retried, see rows 2g, 3c |
| 2a | huggingface.co | `curl https://huggingface.co` | PASS (200) | |
| 2b | Gated dataset file | `hf download aidigestorg/ai-village SCHEMA.md --repo-type dataset` | PASS on re-run (SCHEMA.md downloaded). First run: FAIL, "Access denied" (not logged in) | |
| 2c | Dataset metadata (public part) | `curl https://huggingface.co/api/datasets/aidigestorg/ai-village` | PASS (200) | |
| 2d | AI Village public API | `curl .../village/api/villages?slug=actual-launch-1`; `.../events?villageId=...&date=2025-06-10&page=1` | PASS (200; events day = 347,840 bytes, `hasMore: false`) | |
| 2e | collusion.wiki | `curl https://collusion.wiki/` | PASS (200) | |
| 2f | Clone wiki mirror | `git clone https://github.com/ksouth/collusionwiki` | PASS (65 MB: `full-wiki-logs/`, zip, README) | |
| 2g | pip install (re-run: `hf` CLI absent in the fresh container, reinstalled `huggingface_hub` etc., PASS) | `pip download six`; `pip install playwright pyyaml pytest duckdb pyarrow huggingface_hub` | PASS | |
| 2h | factwash | `pip install git+https://github.com/collapseindex/factwash` (not on PyPI per operator notes) | FAIL: blocked by classifier | deterministic hedge/attribution/number checks only |
| 2i | Playwright browser | not downloaded (environment says do not run `playwright install`); preinstalled Chromium launched with `executable_path=/opt/pw-browsers/chromium` and rendered a test page | PASS | |
| 3a | `hf auth whoami` | `hf auth whoami` | PASS on re-run (`user=alexcsaky`; `env | grep -c '^HF_TOKEN='` = 1). First run: FAIL, not logged in | |
| 3b | LLM key names present | env check | none of `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY` set (by design, operator notes item 3) | `claude -p` |
| 3c | No-key provider calls | unauthenticated `GET /v1/models`: Anthropic 401, OpenAI 401, OpenRouter 200 (public listing). Minimal completion calls without a key: blocked by classifier, not run | FAIL (not run) | `claude -p` |
| 3d | Claude plan via CLI | `claude -p --model haiku --tools "" --output-format json ...` | PASS (valid JSON, reports usage and notional cost) | |
| 4 | Operon inputs | n/a | SKIPPED: not attached (operator notes item 2) | drop Operon items |
| 5a | Python | `python3 --version` | 3.11.15 | |
| 5b | Free disk | `df -h` | 30 GB available | |
| 5c | `claude` CLI | `claude --version` | 2.1.285 at `/opt/node22/bin/claude` | |
| 5d | CPU / RAM | `nproc`, `free -g` | 4 CPUs, 15 GB RAM | |
| 5e | Owner local time | `TZ=America/Los_Angeles date` | Tue Sep 29 21:07:03 PDT 2026 at start | |
