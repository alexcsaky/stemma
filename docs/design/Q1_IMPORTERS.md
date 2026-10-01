# Q1: Importers for other swarms' logs

Status: built on branch `input/importers` (1 Oct 2026). Follows `Q1_INPUT_FORMAT.md` ("Not done" and "Later"). Results and weak points: `IMPORTERS_RESULTS_2026-10-01.md`.

Every importer is a converter into the default swarm-folder layout (the Hugging Face AI Village layout), so imported logs go through the same `validate` and `ingest hf` path as AI Village. Nothing downstream of the adapter changed except that a `reply` ref now counts as observed exposure.

```bash
python -m stemma import <otel|inspect|langsmith|autogen|crewai|auto> <log> <folder> [--swarm <id>]   # writes the folder, then validates it
python -m stemma ingest hf --source <folder> --name <dataset> --start <date> --end <date>
python -m stemma.importers.trace_check otel tests/fixtures/importers/otel_relay.json --regex Halvorsen --regex '\b37(?:\.4)?%'

python -m stemma map sample.jsonl --out stemma-map.yaml     # an LLM drafts the mapping for a flat log; a person confirms
python -m stemma convert log.jsonl stemma-map.yaml <folder>
```

## What each format gives Stemma

"Reads" means `reads.jsonl` rows: grade A parent links. They come from the input of each logged model call: every earlier message whose text (or id) is in the model's input was read by that agent at the call time. This is stronger than a read log of a chat UI, because it is what the model was actually given.

| | OpenTelemetry GenAI (OTLP JSON) | Inspect AI eval log | LangSmith / LangGraph runs | AutoGen AgentChat | CrewAI `output_log_file` |
| --- | --- | --- | --- | --- | --- |
| Speaker | `gen_ai.agent.name` on the span or nearest `invoke_agent` ancestor; else `service.name` | nearest span of type `agent`; else model role; else model name | AI message `name`; else outermost `langgraph_node`; else root run name | `source` | `agent` (role) |
| Times | span start and end (ns) | event `timestamp` / `completed` | run start and end | `created_at` (0.6.0+); older logs get order-only times | task start and end, local time to the second, read as UTC |
| Reads | yes, when content capture is on (`gen_ai.input.messages`, opt-in in the conventions); by text | yes, by message id (model event `input` or `input_refs`) | yes, by message id (LLM run `inputs.messages`); by text without ids | no (not logged per call) | the task description is the agent's prompt: a read of the task message, and of any earlier output quoted in it |
| Replies (`reply_to_id`) | an agent called from inside another agent's span replies to the caller's request | none | none | the target of a `HandoffMessage` replies to the handoff | the task output replies to the task |
| Memory | system instructions (one snapshot per change); `create/update/upsert_memory` spans with `gen_ai.memory.records`; `search_memory` results count as context (a read of any message they quote) | system messages; `store` changes (the sample's shared store, attributed to the agent whose span changed it) | system prompts | `MemoryQueryEvent` results | none in the log |
| Tool calls | `execute_tool` spans (arguments and results are opt-in), tool-call parts | `tool` events | tool runs | `ToolCallRequestEvent` / `ToolCallExecutionEvent` | none in the log |
| Channel | `gen_ai.conversation.id`, else trace id | one per sample and epoch | `thread_id`, else trace id | one per log | one per log |

Tool calls are written as `TOOL_CALL` / `TOOL_RESULT` rows in `events.jsonl.gz` (a Stemma extension the adapter reads as `tool_call` / `tool_result`), so "verified" claims can be checked against tool activity. A tool result is also a read for the agent that called the tool, so an agent called as a tool is linked to its caller when the answer comes back.

## What is lost, per format

- **OpenTelemetry.** Content capture is opt-in; without `gen_ai.input.messages` / `gen_ai.output.messages` there is no text, only timing and tool names. Frameworks put messages in different places (span attributes, `gen_ai.client.inference.operation.details` events, deprecated per-message events, OpenLLMetry's `gen_ai.prompt.N.*`); all four are read, but any other vendor-specific attribute (for example Pydantic AI's `pydantic_ai.all_messages`, Strands' `system_prompt`) is used only where noted. Reasoning parts, images and files are dropped. Agents without `gen_ai.agent.name` (single-agent apps) are named after the service. The GenAI conventions are still at "development" status and moved to `open-telemetry/semantic-conventions-genai` in 2026; attribute names may change.
- **Inspect AI.** Messages have no times of their own; a message gets the time of the first model event that shows it. Handoff text prefixes (`[researcher] ...`) are kept as written. `state` events, scores, sandbox events and subtasks are not used. The store is per sample, not per agent, so store snapshots are attributed to the agent whose span made the change. The interim `message_pool` layout (between versions) is not read.
- **LangSmith.** Chain runs are used only for agent names and ancestry; their inputs and outputs (graph state) are not re-read. Agent identity in a custom graph whose nodes are all called `model` or `agent` falls back to the root run's name. The bulk export (Parquet) is not read directly: export to JSON Lines first.
- **AutoGen.** No per-call context, so there are no reads; exposure is inferred from the shared team room (grade B or C). That matches RoundRobin, Selector and Swarm teams, where every participant receives every chat message, but not GraphFlow with message filters. Logs before 0.6.0 have no times and before 0.6.2 no ids. `ThoughtEvent` text (model reasoning) and agents' own model contexts in `save_state()` are not used.
- **CrewAI.** The log has only task starts and completions: no tool calls, no delegation between agents, no memory, and not the context CrewAI passes from earlier tasks unless it is quoted in the task description. CrewAI's event listeners or OpenTelemetry instrumentation give more; use the OpenTelemetry importer for those.

## Assisted mapping (`stemma map`)

For a flat JSON Lines log that none of the importers covers. One `claude -p` call (default model sonnet, cached) sees the field list (dotted paths, fill rate, example) of up to 200 rows, six rows chosen to cover different row shapes and type values, and a rule-based guess. Its mapping is cleaned (unknown keys and paths not in the sample are dropped), checked (fill rate per field, `kinds` values, a conversion of the sample through `stemma validate`) and printed with what is missing and what each gap costs. The file is written with `confirmed: true` only after a person answers "y" (or passes `--yes`); otherwise it is a draft, and `stemma convert` refuses drafts. `id: _row` and `time: _row` are allowed for logs without ids or times (row order, not real times). When the sample looks like one of the importer formats, `map` says to use `stemma import` instead. `--no-llm` uses the rule-based guess alone.

## Other changes

- The adapter is now `stemma/adapters/hf.py` (`ingest hf`), with `ingest aivillage` as an alias that keeps the AI Village defaults (dataset name `aivillage`, the 2025 village). `ingest hf` takes the only village in the folder, or stops and lists the ids; `--name` sets the dataset name.
- `reply_to_id` on a chat message becomes a `{"type": "reply", "target": <id>}` ref, and the exposure model treats a reply as an observed read of the message replied to (grade A), from the reply's time. `stemma convert` accepts `reply_to:` in the mapping.
- Engine files changed: `stemma/engine/exposure.py` only (the reply rule: a `replies` index built in `__init__` and one check in `level` after the logged-read check). `parents.py`, `mentions.py` and `labels.py` are unchanged.

## Tests and fixtures

- `tests/fixtures/importers/*_relay.*`: one synthetic multi-agent story in each format (`scripts/make_importer_fixtures.py`). A web search returns "37.4% of trial users churned" (Halvorsen survey); the researcher reports it, a coordinator relays it, the writer drops the scope and rounds the figure ("our churn rate hit 37%"), and the coordinator repeats the writer.
- `tests/fixtures/importers/real/`: real public samples (OpenTelemetry from Strands Agents and Pydantic AI, two Inspect logs, a LangSmith LangGraph trace, two AutoGen runs), trimmed; sources and licences in `real/SOURCE.md`.
- `tests/test_importers.py`: for each format, a round trip (import, validate, `ingest hf`, message, read and tool counts unchanged, message ids kept) and a trace of the claim (the writer's version is found, its parent is the agent it read, and every cross-agent edge rests on a logged read where the format logs model inputs). Real samples: import counts pinned and ingested. Also the `hf` village choice, the alias and reply exposure. `tests/test_mapper.py`: the guess, a mocked LLM proposal, the checks and the confirmation gate.

## Trace of one claim, per importer

`python -m stemma.importers.trace_check <format> tests/fixtures/importers/<format>_relay.* --regex Halvorsen --regex '\b37(?:\.4)?%'` (rules-only labels). Parent, child, grade, labels, evidence:

**OpenTelemetry** (sub-agents called as tools, so each sees only its request):
- researcher's tool result to researcher's message: A, verbatim (own tool result)
- researcher to supervisor (tool result, message and the request to the writer): A, read at 10:00:09.3
- supervisor to writer: A, `number_drift`, paraphrase; read at 10:00:13.3 (the writer saw only the supervisor's request)
- writer to supervisor (tool result and final message): A, verbatim; read at 10:00:18.3

**Inspect AI** (handoffs; the handed-off agent sees the whole history):
- researcher to supervisor: A, read at 10:00:10
- researcher to writer: A, `number_drift`, summary; read at 10:00:14 (the writer read both the researcher and the supervisor in the same call, and the same-call tie goes to the researcher)
- writer to supervisor: A, verbatim

**LangSmith** (langgraph-supervisor, shared history): the same four edges as Inspect.

**AutoGen** (RoundRobin, no reads): researcher to analyst C, researcher to writer C (`number_drift`), writer to analyst B (verbatim); all "shared channel team".

**CrewAI** (sequential tasks; each description quotes the previous output): Senior Researcher to Analyst A (read of the quoted output), Analyst to Writer A (`number_drift`, paraphrase).

With LLM labels (`--llm`, two haiku calls) the OpenTelemetry writer edge becomes `number_drift`, `scope_conflation`, `paraphrase`.

Real samples, one claim each: in the Strands trace, "Section 4.2.1" goes from the `lookup_formulary` tool result to the agent's final answer (grade A, own tool result); in the AutoGen Swarm run, the TSLA price 180.25 goes from the `get_stock_data` result to the financial analyst's tool summary (grade A).
