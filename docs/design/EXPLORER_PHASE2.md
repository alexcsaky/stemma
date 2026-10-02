# Explorer, phase 2: jobs (2 Oct 2026)

Implements phase 2 of [Q7_EXPLORER.md](Q7_EXPLORER.md) (sections 1, 3 and 9): from `stemma serve`, a researcher can load logs, validate them, discover claims, trace one claim from a description and trace every claim, as background jobs with live progress, cancellation, a cost estimate before running and the cost spent after. Builds on [EXPLORER_PHASE1.md](EXPLORER_PHASE1.md). Development data only: the importer fixtures in `tests/fixtures/importers/` and one committed canary run (`runs/canary/default-12a-s2-202609300447`). No held-out data was opened. Operon stays out (job names and paths matching it are refused, and it is never listed as a dataset).

## Bottom line

- **A job is a `stemma` command.** The explorer builds the command's arguments from a form, shows the command before it runs, writes it to `recipe.log`, and runs exactly that command (`python -m stemma ...`) in a child process. So the job code is the CLI code (there is no second code path), and pasting a line from `recipe.log` into a terminal reproduces the result: a test runs a job's recipe line again and gets the same ledger, apart from its creation time.
- **Every phase 2 action is a job:** import (OpenTelemetry GenAI, Inspect AI, LangSmith, AutoGen, CrewAI), `stemma map` with the person checking, editing and confirming the draft mapping, convert, validate, `ingest hf`, discover, trace one claim from a description (with `--match llm` as an option), trace every claim, and generating default views for new traces. Import and convert chain an ingest; a trace can chain its default view.
- **Progress** streams to the browser as server-sent events: the command's stages (for example "extracting statements (LLM) 25 of 55"), every LLM call with its notional cost, and every line the command prints. **Cancel** stops a queued job at once and a running one within seconds (SIGKILL after 5 s at the latest), together with any `claude -p` calls in flight (the whole process group is signalled). Jobs that wait for a cancelled or failed job are skipped and say why.
- **Cost:** an estimate before running (a range of prompts and dollars per stage, with the prompts already in the LLM cache counted as free, where they can be built in advance), and the exact notional spend after, per model. An optional budget stops a job when its spend passes it.
- **New results appear without a restart.** The workspace reads its own `ledgers/` and `traceall/` folders; when a trace finishes the index is reloaded and the browser told, so an open home page or swarm page shows the new trace at once. Each new trace has its fixed default view straight away (no LLM); with the LLM, a chained `stemma views defaults` job generates and checks its generated default view.
- **Real run** (section "A run with the real LLM"): 15 jobs, 136 real `claude -p` calls, **$2.21 notional** (Claude Haiku 4.5: 68 calls, $0.63; Claude Sonnet: 68 calls, $1.57). Trace-all over a 12-agent canary run (275 texts) was estimated at $1.65 to $3.07 and spent $2.07; its 55 extraction prompts were predicted exactly. Tests and development used the stubbed LLM only.
- **Tests:** 17 new job API tests with a stubbed LLM (a fake `claude` on PATH), including cancellation, and 2 Playwright tests (import plus a rules-only trace end to end on a small fixture; cancelling from the Jobs screen). The suite passes: 175 passed, 2 skipped.

The new screens are deliberately plain and use phase 1's chrome (topbar, cards, toggles, the kv lists); the owner is reviewing the phase 1 design on a canvas, and the job API, progress and robustness got the effort instead.

## How to run it

```bash
python -m stemma serve            # then "Jobs" in the top bar, or http://127.0.0.1:8765/#/jobs
STEMMA_JOBS=1 python -m stemma serve   # one job at a time (default 2)
pytest -q tests/test_explorer_jobs.py tests/test_explorer_jobs_ui.py
```

A typical session: **Load logs** (choose or upload a log file; the format is guessed; "then ingest it" is ticked), then on the finished ingest job **Trace a claim in <dataset>**, describe the claim, read the command and the estimate, **Trace**, then **Open the trace**. For a flat JSON Lines log: **Flat JSON Lines log**, **Draft mapping**, then check the draft in the review box on the job page (the field checks and the sample conversion are shown above it), edit, **Save and confirm**, then **Convert and ingest**.

## How jobs work (`stemma/explorer/jobs.py`)

| Kind | Command (outputs inside the workspace) | LLM |
| --- | --- | --- |
| import | `import <format> <log> <ws>/swarms/<name> --swarm <name>`, then `ingest` | no |
| map | `map <sample> --out <ws>/maps/<name>.yaml --rows 6 --model sonnet` (or `--no-llm`); writes a draft | one Sonnet prompt |
| map-confirm | `map <sample> --mapping <ws>/maps/<name>.yaml --out <same> --yes` after the person saved their edits | no |
| convert | `convert <log> <ws>/maps/<name>.yaml <ws>/swarms/<name>`, then `ingest` | no |
| validate | `validate <folder>` | no |
| ingest | `ingest hf --source <folder> --name <name> --start <d> --end <d> --out <ws>/events/<name>.parquet` (dates from the folder's messages unless given) | no |
| discover | `discover --events <table> --start <d> --end <d> --top 20 --min-agents 3 --out <ws>/discover/<file>.json [--llm]` | optional, Haiku |
| trace | `trace --dataset <name> [--events <table>] --describe "<text>" --seed-id <id> --out <ws>/ledgers/<name>__<id>.jsonl [--no-llm] [--match llm]`, then optionally `views defaults` | labels (Haiku); `--match llm` (Haiku and Sonnet) |
| trace-all | `trace-all <table or dataset> --out <ws>/traceall/<name> --min-agents 2 --workers 4 [--no-llm]`, then optionally `views defaults` | statements (Haiku), grouping (Sonnet) |
| views | `views defaults <ws> --swarm <s> [--claim <c>]` | Haiku and Sonnet |

- **Same code as the CLI.** The server only builds arguments (each kind has a `check` that validates the form and an `argv` builder) and runs `sys.executable -m stemma <argv>`. Paths in the command are absolute, so the recipe line works from any directory. A job that waits for another (an ingest after an import) builds its command when it starts, from what the earlier job made, and records it then.
- **Progress** (`stemma/progress.py`): when `STEMMA_PROGRESS` names a file, commands append JSON lines to it (stages, steps with done and total, results); `stemma.llm` adds one line per LLM prompt, cached or not, with its notional cost. Without the variable every call is a no-op, so the terminal behaves as before. The job manager reads the file five times a second, folds it into the job (stage list, current step, spend by model, result), and publishes changes, at most five a second per job and never holding the last one back.
- **Server-sent events** (`GET /api/events`): `hello` (all jobs), `job` (a job's state after any change), `log` (one printed line, numbered so the page can merge it with the stored log without gaps or repeats), `workspace` (new traces on disk: the browser drops its query cache and refreshes the home page, the swarm page, and an open claim page if that claim was traced again), `datasets` and `views`. Heartbeats every 15 s; the browser reconnects by itself.
- **Queue:** up to `STEMMA_JOBS` jobs at a time (default 2), oldest first, each once the jobs it waits for are done.
- **Cancel:** SIGTERM to the job's process group, then SIGKILL after 5 s. The recipe gets a closing comment line for every job that started, for example `# job 20261002-152203-67b6a2 done after 266.4 s; 118 LLM calls (0 cached), $2.07 notional`; a cancelled or failed job's line ends with the reason.
- **Errors, plainly:** a refused form gets a 400 with one sentence ("dataset: no event table called 'nope'; load logs and ingest them first", "Operon data is out of scope for Stemma"). A failed command shows the command's own message: the `FAIL` and `MISSING` lines of validate, import and map, the message of a `SystemExit`, or the last line of a traceback, with the full log one click away. A missing `claude` now stops the command with "the `claude` command was not found: install Claude Code ... or run without the LLM (--no-llm)" instead of a traceback (this changes `stemma.llm` for the terminal too).
- **Storage:** `<ws>/jobs/<id>/job.json`, `log.txt` and `progress.jsonl`. History survives a restart; jobs that were running or queued when the server stopped are marked "interrupted" and can be run again.
- **One runner per workspace:** the job manager holds a lock on `<ws>/jobs/runner.lock`; a second `stemma serve` on the same folder explores normally but refuses jobs and says which process holds the lock. The short-lived servers that `stemma views` starts for rendering never start a job manager (otherwise a `views defaults` job would mark its own parent's jobs as interrupted; a test covers this).
- **Requests that change things** (every POST) must carry a JSON content type or an `X-Stemma` header, a matching `Origin` if any, and, on a loopback address, a loopback `Host`, so a web page in another tab cannot start jobs that read files and spend LLM money (cross-site requests and DNS rebinding).

### CLI additions made for this (usable from the terminal too)

- `stemma trace --describe "<text>"` traces a claim from a plain description (the same `seed_from_description` the fair test uses: names and figures in the text become the seed); `--seed-id` then names the claim (default: from the description, for example `halvorsen_survey_churn_rate_37_4`). `--events <table>` reads another event table than `data/events/<dataset>.parquet`.
- `stemma ingest hf --out <table>` (the adapter already honoured it; the flag was missing).
- `stemma discover --out <file>`; without it, the file is named after the event table when `--events` names something other than the AI Village scans (it was always `aivillage_<start>_<end>.json`).
- `stemma map <sample> --mapping <file> [--yes]` checks (and confirms) a mapping someone wrote or edited instead of proposing one.
- `STEMMA_LLM_CACHE` and `STEMMA_COSTS` move the LLM cache and the cost log (used by the tests, so they never touch the real ones).

### Cost estimates (`stemma/explorer/estimate.py`)

A range of prompts per stage, priced at the average notional cost of earlier calls with the same model and purpose in `costs.jsonl` (constants when there is no history). Where the prompts can be built before running, they are built with the same functions the job uses and looked up in the LLM cache: statement extraction in trace-all and in `trace --match llm` (both now go through `match.extract_chunks` and `match.extract_prompt`), and the mapping prompt (`mapper.map_prompt`). Later stages depend on earlier answers and are ranges: label prompts from the exact mentions the description finds now, grouping prompts from the ratio of grouping to extraction prompts in earlier trace-all runs (0.93 to 2.04 in `out/traceall`), up to 30 discover judgements, $0.04 to $0.20 per generated default view (phase 1 averaged $0.085). The form shows the command and the estimate as the researcher fills it in; "How" lists the stages.

## A run with the real LLM

Driven through the HTTP API exactly as the Jobs screen does it, on a fresh workspace, `claude -p` through the plan, tools off, no thinking. `haiku` resolved to `claude-haiku-4-5-20251001` (checked with one unlogged probe, $0.0014) and `sonnet` to `claude-sonnet-5-5` (from the critique call's init message).

| Job | Estimate | Spent | Calls |
| --- | --- | --- | --- |
| A1 import `otel_relay.json`, then ingest | none | none | 0 |
| A2 trace from a description, LLM labels | $0.006 to $0.019 (1 to 4 prompts) | $0.008 | 2 Haiku |
| A2 then its default view (`views defaults`) | $0.04 to $0.20 | $0.058 | 2 Haiku, 1 Sonnet (critique); saved, checks passed |
| A3 trace `--match llm` | $0.032 to $0.072 (3 to 9) | $0.028 | 5 Haiku, 1 Sonnet (2 more from cache) |
| A4 trace-all with the LLM | $0.041 to $0.132 (3 to 7) | $0.025 | 2 Haiku, 2 Sonnet |
| A5 discover `--llm` | $0 to $0.103 (0 to 30) | $0.005 | 2 Haiku |
| B1 map a canary run's flat `events.jsonl` (Sonnet drafts) | $0.03 (1) | $0.017 | 1 Sonnet |
| B2 confirm, B3 convert, then ingest | none | none | 0 |
| B4 trace-all with the LLM on that run (12 agents, 275 texts) | $1.65 to $3.07 (106 to 168) | **$2.07** | 55 Haiku (55 predicted), 63 Sonnet (51 to 113 predicted) |
| B5 the same again | $0 to $2.59 (55 cached) | $0 | 118 answered from the cache, 2 s |
| **Total** | | **$2.21** | 136 real calls |

The 136 calls in `costs.jsonl` match the jobs' own count. Sonnet's draft mapping for the canary log was the documented one (`docs/examples/stemma-map.canary.yaml`) apart from the swarm name, and its notes flagged the two things a person should check (`read_target` filled only on read rows; other kinds would be skipped); I confirmed it as the person would. B4 grouped the run's statements into 44 claims and traced the 14 stated by two or more agents, which opened in the explorer as soon as the job ended.

What the estimates got wrong: on the tiny fixture (A3, A4), the prompt counts fell inside the ranges but the dollars came in under the low end, because the per-prompt averages come from earlier runs with longer prompts; the mapping prompt (no history) used a constant of $0.03 against $0.017 spent. On the re-run (B5) the extraction prompts were correctly found cached, but the grouping range still allows for paying again, since grouping prompts cannot be built until the statements are known; in practice they were all cached.

## Tests

- `tests/test_explorer_jobs.py` (17 tests, stubbed LLM, no browser): import, ingest and a rules-only trace that appears in the explorer at once with its fixed default view and its job command as its recipe; recipe lines are exactly the jobs' commands and reproduce the ledger from a terminal; a trace with the stubbed LLM, its estimate before and its spend after (calls, dollars, by model), and the second run answered from the cache; `map` with the stub proposing an empty mapping, the draft refused by `convert`, the person's edit saved and confirmed, then convert and ingest; validate, discover and trace-all; the trace-all estimate counting cached extraction prompts; **cancelling a running job** kills its in-flight `claude -p` processes and writes the closing recipe line, and the browser is told the current stage; **cancelling a queued job** skips the job waiting for it at once; a budget stops a job; plain errors (refused forms, validate's FAIL lines, a failed import, the skipped follow-up); the server-sent event stream (hello, job states in order, numbered log lines, the workspace event); restart marks running jobs interrupted and keeps history; render servers leave the queue alone; one job runner per workspace; cross-site POSTs refused; a missing `claude` is a plain error; a trace with default views chains a `views defaults` job with the right command.
- `tests/test_explorer_jobs_ui.py` (2 tests, Playwright): import `otel_relay.json` from the Jobs screen (format guessed, command and "Cost: none" shown), open the chained ingest, trace a claim rules-only from its description, see the new swarm appear on a home page open in another tab without a reload, open the trace with every component `ok` and no unresolved anchor; and cancel a running trace-all (stubbed slow LLM) from the screen, with the running badge cleared.

Bugs the tests found and I fixed: progress lines that arrived within 0.2 s of the previous update were applied but never sent to the browser until something else changed (a page could show "loading events" while the job was extracting statements); jobs waiting for a cancelled job were only skipped once a worker was free; the recipe's closing line was written after the job's final status, so a reader could miss it; job times had one-second resolution, so jobs made in the same second sorted unreliably (now milliseconds); and the explorer reloaded its index just after a job read as done, so a client reacting to "done" could briefly see the old index (it now reloads first; found by a full-suite run, 1 failure in 3).

## Screenshots

| | |
| --- | --- |
| ![form](explorer/p2_04_form_estimate.jpg) | Trace every claim: the command and the estimate per stage, before running |
| ![running](explorer/p2_05_running.jpg) | A running job (stubbed slow LLM): stage, progress, spend so far |
| ![cancelled](explorer/p2_06_cancelled.jpg) | The same job after Cancel |
| ![done](explorer/p2_01_trace_all_done.jpg) | The real trace-all of the canary run: estimate against spend, stage times |
| ![mapping](explorer/p2_02_mapping_review.jpg) | `stemma map`: the draft, its checks and the sample conversion, edited and confirmed by the person |
| ![swarm](explorer/p2_03_new_swarm.jpg) | The new swarm in the explorer, without a restart |

## What is weak

1. **Estimates are ranges, priced from history.** Only the first LLM stage of trace-all and `trace --match llm`, and the mapping prompt, are built and checked against the cache; later stages are ranges from counts and earlier runs. Small swarms cost less per prompt than the averages (see the real run). The budget is the backstop.
2. **Cancel loses the partial work.** A cancelled trace-all writes nothing (its LLM answers so far are cached, so running it again is cheaper). There is no pause or resume.
3. **Ingest windows are whole days.** An imported or converted folder is ingested over the UTC dates of its messages; a narrower window needs the Ingest form.
4. **One machine, one user.** No authentication (as in phase 1; the server binds to 127.0.0.1); uploads are read into memory; job logs are kept in full.
5. **Default views for trace-all** are opt-in (one view per traced claim, about $0.04 to $0.20 each); without them, new claims open on the fixed layout, which is what phase 1 shows when no generated view exists.
6. **Styling** is minimal pending the design review; the job API (`/api/jobs*`, `/api/events`) is what the restyled screens should keep.
7. **Not built:** canary runs and other folders in the canary layout are not offered as datasets (they can be converted with `stemma map` and `stemma convert`, as in the real run); seeds from `seeds.yaml` can be traced through the API (`seed_id`) but the form only takes descriptions; comparing runs; notes.
