# Stemma

Stemma reconstructs the family tree of a single claim inside a swarm of LLM agents. Given the agents' logs and a seed (a string, regex or figure plus a time window), it answers:

- **Origin**: where the claim first appears, and whether later appearances are independent origins.
- **Exposure**: who could have seen it before repeating it (observed from a read log, or inferred from shared channels).
- **Parent edges**: who got it from whom, each edge graded A (logged read, explicit citation, or the actor's own memory), B (verbatim reuse plus exposure), C (timing plus shared channel) or D (verbatim reuse with no known path).
- **Mutations**: how it changed at each hop, from a fixed label set: `number_drift`, `scope_conflation`, `hedge_dropped`, `certainty_raised`, `source_dropped`, `source_misattributed`, `detail_invented`, `false_action_claim`, `false_verification_claim`, `correction`, `correction_ignored`, `relapse`, `verbatim`, `paraphrase`, `summary`.
- **Checks**: whether "verified", "exported" or "confirmed" statements had any logged tool activity between exposure and assertion.
- **Correction reach**: which of the actors the claim reached were also reached by its correction, and who relapsed afterwards.
- **Coverage**: what the tool cannot see in this dataset.

Design principle: a deterministic spine with an LLM only at the edges. Mentions come from regexes and exact matching, exposure and parents from the logs, and first-pass labels from rules (numbers, hedges, attribution phrases). One cheap LLM pass then refines the labels, and every LLM label links to both raw texts.

Built for the AI Village x Grove Research "AI Swarm Dynamics Hackathon" (3 and 4 Oct 2026).

## Status (30 Sep 2026)

What it is: a working prototype that traces a named claim through AI Village logs, collusion.wiki and a test swarm with exact ground truth, and writes an offline report per claim. Other swarms load through the Hugging Face AI Village layout (`stemma import` for OpenTelemetry, Inspect AI, LangSmith, AutoGen and CrewAI logs, `stemma convert` for flat logs, `stemma validate` to check a folder).

What it is not, yet:
- **Not proven better than asking a strong LLM.** In a blind test against Claude Opus sessions given the same logs, Stemma was ahead on strict parent accuracy and on look-alike decoys, and behind at naming plausible sources when the claims' distinctive names were hidden (`WRITEUP.md`, finding 3). It is much cheaper and fully reproducible.
- **Weak on reworded claims.** Mentions are found by names, numbers and phrases. `stemma trace --match llm` adds reworded references and drops same-number decoys with LLM statement extraction plus a judge; on test swarms built to reword, it finds 58% of the reworded mentions (exact matching 5%) (`docs/design/Q2_RESULTS.md`).
- **One parent per mention is often the wrong question.** Re-running agents' turns showed most claims had several sufficient sources (`docs/design/Q4_FAIR_TEST.md`).
- **Naming the claim is optional, but tracing without one is weaker.** `stemma trace-all <swarm>` finds and traces every claim with no seed and ranks them; on test swarms each planted claim comes out as one main claim holding 69% to 92% of its mentions, but per-claim parent accuracy is well below a seeded trace when the claim has a distinctive name (`docs/design/TRACE_ALL.md`).

## Quickstart

```bash
pip install -e ".[dev]"   # or: pip install pyarrow duckdb pyyaml pytest playwright huggingface_hub
python -m stemma --help

# data (AI Village is a gated Hugging Face dataset; you need access and HF_TOKEN)
hf download aidigestorg/ai-village chat_messages.jsonl.gz agents.jsonl.gz chat_rooms.jsonl.gz \
  events.jsonl.gz agent_memories.jsonl.gz SCHEMA.md README.md CHANGELOG.md --repo-type dataset --local-dir data/aivillage
git clone https://github.com/ksouth/collusionwiki data/collusionwiki

python -m stemma ingest aivillage --start 2025-06-08 --end 2025-06-17
python -m stemma ingest wiki
python -m stemma canary run --agents 12 --rounds 6 --seed 1     # synthetic swarm with exact ground truth
python -m stemma canary run --config paraphrase --seed 11        # paraphrase condition -> runs/canary_paraphrase_dev/
python -m stemma ingest canary

python -m stemma trace --dataset aivillage --seed-id o3_list_core
python -m stemma trace --dataset wiki --seed-id wiki_precision_POL_16_38
python -m stemma trace --dataset canary --seed-id all
python -m stemma trace --dataset canary --seed-id all --match llm   # also reworded mentions (LLM, cached)
python -m stemma trace --dataset aivillage --describe "93 people RSVPed to the event"   # a claim from a plain description
python -m stemma eval
python -m stemma report          # HTML + PNG per ledger in out/reports/
python -m stemma export          # PROV-JSON and Docent-style metadata in out/export/
python -m stemma discover --start 2025-04-02 --end 2025-08-31   # rank claims that spread across 3+ agents
python -m stemma trace-all runs/canary_paraphrase_dev/paraphrase-12a-s12-202610010120   # every claim, no seed (LLM, cached)
python -m stemma trace-all aivillage --no-llm                    # rule-based statements and grouping
pytest -q

# or, after ingesting the datasets: scripts/run_all.sh
```

LLM calls go through `claude -p` (a Claude plan, no API key needed). They are cached on disk under `cache/llm/` and logged to `costs.jsonl`. Use `--no-llm` on `trace` for rule-only labels.

## Explorer (`stemma serve`)

A local web app for digging into swarms: claims ranked by interest, then each claim's story in linked views (lineage tree, swimlanes, reach matrix, hardening ladder, sources with probabilities, corroboration, change strip, rare-detail trail, checks, coverage, mentions table, charts). Every mark opens the evidence drawer with both raw texts, the matched spans, the link's grade, labels and rationale, and the candidate sources with their probabilities, including own earlier belief and independent origin. From the Jobs screen it also loads logs and traces claims. Design: `docs/design/Q7_EXPLORER.md`; what phase 1 built and how it did: `docs/design/EXPLORER_PHASE1.md`; phase 2 (jobs): `docs/design/EXPLORER_PHASE2.md`.

```bash
pip install -e ".[dev]"                 # Playwright is only needed for generated views, the gallery and the UI tests
python -m stemma serve                  # opens http://127.0.0.1:8765/ over out/ledgers and out/traceall, workspace ./workspace
python -m stemma serve myws --ledgers path/to/ledgers --traceall path/to/traceall --port 9000 --no-browser
```

- **Workspace.** Generated files live in the workspace folder (default `./workspace`, ignored by git): `views/` (view specifications), `exports/`, `shots/`, `gallery/`, `llm.jsonl` (every explorer LLM prompt, model and notional cost) and `recipe.log` (every action as the equivalent command). Traces are read where they are.
- **Views.** Each claim opens on its default view: a generated one if it passed its checks and its ledger has not changed, otherwise the fixed layout (rules over a deterministic trace profile, no LLM). "Generate default view" asks a small model (Claude Haiku) to choose components from the profile; "Ask a question" asks a larger one (Claude Sonnet) for a view that answers it, and alt-click on any mark starts a question about it. Before a generated view is saved it passes a schema check, a data check, a provenance check of every anchor, number and quote in its takeaway, a headless render, and one critique round in which Sonnet reads the screenshot. Views are JSON (button "Specification").
- **Jobs** ("Jobs" in the top bar, `#/jobs`). Load logs (`stemma import`, or `stemma map` for a flat log with you checking and confirming the drafted mapping, then `stemma convert`), validate a swarm folder, ingest it, discover claims, trace one claim from a plain description (optionally `--match llm`), and trace every claim. Each job is the `python -m stemma ...` command shown in the form, run as is in the background and written to `recipe.log`, so any result can be reproduced from the terminal. The form shows the cost estimate before running; the job page shows live progress (server-sent events), the LLM calls and notional cost spent, the command's own error message if it fails, and a Cancel button (which also stops `claude -p` calls in flight). An optional budget stops a job that spends more. Outputs go into the workspace (`swarms/`, `maps/`, `events/`, `discover/`, `ledgers/`, `traceall/`, with each job's log under `jobs/`), and new traces appear in the explorer without a restart, with their fixed default view at once and, if asked, a generated one (a chained `stemma views defaults` job). `STEMMA_JOBS` sets how many jobs run at a time (default 2).
- **Export.** "Export HTML" writes one self-contained file (no network access needed; the drawer works offline) with the view's specification and the command that produced the trace.
- **LLM calls** go through `claude -p` as elsewhere (no tools, no thinking, cached under `cache/llm/`). Models: `STEMMA_VIEW_MODEL` (default `haiku`), `STEMMA_ASK_MODEL` and `STEMMA_CRITIC_MODEL` (default `sonnet`).

The same actions from the terminal:

```bash
python -m stemma views defaults [workspace] [--swarm S] [--claim C] [--force]    # generate and check default views
python -m stemma views ask [workspace] --swarm S --claim C -q "Which agents never saw the correction?"
python -m stemma views export [workspace] --swarm S --claim C [--view ID] [--out file.html]
python -m stemma views gallery [workspace] [--fixed]     # render every trace's default view to <workspace>/gallery/
pytest -q tests/test_explorer.py tests/test_explorer_ui.py   # STEMMA_UPDATE_SNAPSHOTS=1 refreshes screenshots, STEMMA_UI_FULL=1 checks every trace

# what the Jobs screen runs, e.g. (paths are absolute in recipe.log)
python -m stemma import auto trace.json workspace/swarms/relay --swarm relay
python -m stemma ingest hf --source workspace/swarms/relay --name relay --start 2026-09-15 --end 2026-09-15 --out workspace/events/relay.parquet
python -m stemma trace --dataset relay --events workspace/events/relay.parquet --describe "Halvorsen survey: churn rate 37.4%" \
  --out workspace/ledgers/relay__halvorsen_survey_churn_rate_37_4.jsonl --no-llm
python -m stemma trace-all workspace/events/relay.parquet --out workspace/traceall/relay
pytest -q tests/test_explorer_jobs.py tests/test_explorer_jobs_ui.py   # jobs, with a stubbed LLM
```

## Other swarms and the fair test (branch `design/v2`)

```bash
# import another framework's logs: OpenTelemetry GenAI traces, Inspect AI, LangSmith/LangGraph, AutoGen, CrewAI
python -m stemma import auto trace.json path/to/swarm          # docs/design/Q1_IMPORTERS.md
# or convert one flat JSON Lines log with a field mapping (example: docs/examples/stemma-map.canary.yaml);
# `stemma map` drafts the mapping with an LLM from sample rows, and a person confirms it
python -m stemma map log.jsonl --out stemma-map.yaml
python -m stemma convert log.jsonl stemma-map.yaml path/to/swarm
# check a swarm folder in the default (Hugging Face AI Village) layout, then load it (`ingest aivillage` is an alias)
python -m stemma validate path/to/swarm
python -m stemma ingest hf --source path/to/swarm --name myswarm --start 2026-09-01 --end 2026-09-30

# fair test: task pack for one canary run (swarm folder + TASK.md, answer key kept outside), Stemma's answer, its score
python -m stemma fairtest pack runs/canary/<run> out/fairtest/<run>-masked --mask
python -m stemma fairtest answer out/fairtest/<run>-masked
python -m stemma fairtest score out/fairtest/<run>-masked/answer.stemma.json --grading out/fairtest/<run>-masked.grading.json --key ground_truth.v2.json
python -m stemma fairtest causal runs/canary/<run>     # causal re-runs (uses claude -p)
python scripts/fairtest_compare.py eval/fairtest ground_truth.v2.json default   # blind analysts vs Stemma
python scripts/fairtest_stemma.py        # all runs, masked and unmasked -> eval/fairtest_stemma.md
```

Design notes and experiment results: `docs/design/README.md`.

## Layout

| Path | What |
| --- | --- |
| `stemma/adapters/` | one adapter per dataset, writing the common event table (`data/events/<dataset>.parquet`); `hf.py` reads any swarm folder in the Hugging Face layout |
| `stemma/importers/`, `stemma/mapper.py` | converters from other frameworks' logs into a swarm folder, and the assisted field mapper |
| `stemma/engine/` | mentions, exposure, parent inference, labels, corrections, trace orchestration |
| `stemma/canary/` | the synthetic canary swarm and its ground truth |
| `stemma/evaluate.py`, `stemma/baselines.py` | evaluation against the timestamp and LLM-analyst baselines |
| `stemma/report/html.py` | self-contained offline HTML reports and PNG screenshots |
| `stemma/explorer/` | the explorer (`stemma serve`): workspace, typed queries, trace profile, view specifications and checks, server, and the single-page app in `static/` |
| `seeds.yaml` | seed claims for real datasets |
| `runs/canary/` | canary runs: event log with every read, ground truth, transcript |
| `out/ledgers/`, `out/reports/` | trace ledgers (JSONL) and reports |
| `docs/INTERFACES.md` | data contracts between components |
| `ground_truth/` | hand-verified chains used for hop recall |

## Datasets

- **AI Village** (`aidigestorg/ai-village`, gated, research use; cite AI Digest / AI Village). Agents shared one chat room in 2025; memories are timestamped full snapshots. Exposure here is inferred, never observed, because the per-turn context is not logged. Human participants appear under their handles, and Stemma does not investigate who they are.
- **collusion.wiki** (mirror `ksouth/collusionwiki`). Revisions carry 1-second timestamps. Stemma uses the text each revision adds, and parses in-text attributions ("saw Dec30's report") as grade A edges. Only the numeric precision-dispute thread is traced. The sandbox-bypass episode is out of scope, and wiki ledgers are redacted so that none of it is displayed.
- **Canary swarm** (synthetic, `stemma canary run`). 12+ agents from two Claude model families share a board, direct messages and memory, and every read is logged. Planted claims carry unique tokens, with hedged and source-attributed variants, corrections and a decoy (the same figure with an independent origin), giving exact ground truth.

## Documents

- `WRITEUP.md`: hackathon submission draft (findings first).
- `DEMO_SCRIPT.md`: three-minute demo.
- `MORNING_REPORT.md`: overnight build report.
- `docs/DISCOVERY.md`: discovery scan and the "Environment Matrix" episode.
- `docs/CANARY.md`: canary swarm design and runs.
- `docs/FINDINGS_NOTES.md`: correction reach per ground-truth correction, and the hand-checked label precision sample.
- `docs/INTERFACES.md`: data contracts between components.
- `DECISIONS.md`: every judgement call made during the build.
- `docs/design/`: decisions and experiments for the next version (input format, claim matching, spread model, fair test).
- `ground_truth/`: the o3 list chain (with its raw-data re-derivation) and the wiki counts.
