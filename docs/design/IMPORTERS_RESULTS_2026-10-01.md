# Importers and assisted mapping: results (1 Oct 2026)

What was built is described in `Q1_IMPORTERS.md`. This note gives the numbers and what is weak.

## Formats checked against current versions

Checked on the web on 1 Oct 2026: OpenTelemetry GenAI conventions at `open-telemetry/semantic-conventions-genai` (commit b31e9e8, 30 Sep 2026, still "development"; they moved out of the main semantic-conventions repo this year), inspect_ai 0.3.273, langsmith 0.14.2 / langgraph 1.2.12, autogen-agentchat 0.7.5, crewai 1.15.23. Field-level details came from each project's source at HEAD.

## Real public samples

No permissively licensed real multi-agent log was found for any of the five formats. The real samples are single-agent (or, for AutoGen, multi-agent but from documentation output). They test parsing, not spread.

| Sample | Messages | Humans | Reads | Replies | Tool events | Memories |
| --- | --- | --- | --- | --- | --- | --- |
| OpenTelemetry, Strands Agents (6 spans) | 3 | 1 | 3 | 0 | 2 | 1 |
| OpenTelemetry, Pydantic AI (4 spans) | 3 | 1 | 2 | 0 | 2 | 1 |
| Inspect, browser task (0.3.95) | 2 | 1 | 5 | 0 | 8 | 4 (store changes) |
| Inspect, agent_bench_os (0.3.263, pooled messages) | 1 | 1 | 1 | 0 | 0 | 1 |
| LangSmith, LangGraph ReAct (26 ingest records) | 2 | 1 | 3 | 0 | 6 | 1 |
| AutoGen GraphFlow (0.6.2+) | 4 | 1 | 0 | 0 | 0 | 0 |
| AutoGen Swarm (0.4, no ids or times) | 11 | 1 | 0 | 6 (handoffs) | 16 | 0 |
| CrewAI, two one-task crews (not stored) | 2 each | 1 | 1 each | 1 each | 0 | 0 |

All import, validate and ingest. One claim each on two of them: in the Strands trace "Section 4.2.1" goes from the `lookup_formulary` result to the final answer (grade A, own tool result); in the AutoGen Swarm run the price 180.25 goes from the `get_stock_data` result to the analyst's tool summary (grade A).

## Synthetic relay (one story, five formats)

The writer's version ("our churn rate hit 37%") and where Stemma says it came from, rules-only labels:

| Format | Mentions | Edges | Writer's parent | Grade | Cross-agent edges on a logged read |
| --- | --- | --- | --- | --- | --- |
| OpenTelemetry | 8 | 7 | supervisor (correct: the writer saw only the supervisor's request) | A | 6 of 6 |
| Inspect AI | 5 | 4 | researcher (the writer saw both in one call) | A | 3 of 3 |
| LangSmith | 5 | 4 | researcher (same) | A | 3 of 3 |
| AutoGen | 5 | 4 | researcher (wrong by the story: the analyst relayed it) | C | 0 of 3 (no reads) |
| CrewAI | 5 | 3 | Analyst (correct) | A | 2 of 2 |

Every writer edge carries `number_drift` (37.4% to 37%). With LLM labels on the OpenTelemetry relay the writer edge also gets `scope_conflation`.

## Assisted mapping (`stemma map`)

Four samples, sonnet:

- Canary raw log (884 rows): the proposed mapping matches the hand-written `docs/examples/stemma-map.canary.yaml` on every key (id, time, sender, text, channel, model, kind, kinds, read_target), and converting the full log with either mapping gives the same counts (195 messages, 87 memories, 602 reads, 63 rooms). In the first version the LLM saw six memory rows only and guessed the message and read kind values; rows are now chosen to cover different row types.
- AutoGen GraphFlow messages: id, time, sender and text correct; it says there is no channel, model, read or reply field, which is true.
- AutoGen 0.4 Swarm messages (no ids or times): the first version reported id and time missing and stopped; with `_row` allowed it proposes row numbers for both and maps the two chat message types.
- LangSmith run records: the mapping validates but is wrong in substance (sender is the run name, text is filled in 5 of 26 rows). The checks flag both fields as sparse, and `map` now says to use `stemma import langsmith`.

## LLM calls

10 calls, all through `claude -p` with `--tools ""` and `MAX_THINKING_TOKENS=0`, cached under `cache/llm/`: 8 sonnet calls for `stemma map` (four samples, run twice: before and after the row-choice change), about 32,600 tokens in total; 2 haiku calls for the LLM-labelled OpenTelemetry relay trace (one same-fact check, one edge-label batch), about 3,200 tokens. Tests make no LLM calls (the mapper test mocks the call). The calls are not added to `costs.jsonl` in this branch, to avoid merge conflicts with sibling branches that also append to it.

## What is weak

1. **No real multi-agent sample.** Multi-agent behaviour is tested only on fixtures written for this work. They follow each framework's documented format, but two details are unverified: what Inspect names handoff spans, and where LangSmith stores a tool run's `tool_call_id` (read from `extra.tool_call_id`).
2. **Reads in one call are not ordered.** When a model's input holds several earlier versions of the claim (Inspect handoffs, LangGraph shared history), all are read at the same time, and the engine picks among them by text similarity. In the relay it picks the researcher over the supervisor whose message the writer was answering. Using the position in the input (later in the prompt = more recent) would fix this; not done.
3. **Read matching by text.** OpenTelemetry, LangSmith without message ids, and CrewAI match an earlier message to a model input by normalised text: equal, or contained when at least 24 characters long. A relayed message that the framework rewrites (a prefix of more than the message, a summary, a translation) is not a read. Inspect and LangSmith with ids do not have this problem.
4. **AutoGen and CrewAI are thin.** AutoGen logs no per-call context, so its edges are grade B or C and the relay's writer edge points to the wrong agent. CrewAI's log has no tool calls, delegation or memory.
5. **Duplicated mentions in OpenTelemetry.** An agent called as a tool appears twice: its own message, and the caller's tool result carrying the same text. Both are correct events, but the trace has 8 mentions where the other formats have 5.
6. **Inspect message times** are the time of the first model event that shows the message, not when it was written.
7. **Mapper accuracy is measured on four samples only**, and a mapping that validates can still be wrong (the LangSmith case). The person confirming is the real check.
8. **Scale.** Not run on a large real log. A synthetic history of 1,500 model calls with 200 messages each imports in about 1.2 s and resolves 252,180 reads in about 1.1 s.
9. **Rule labels** do not catch the dropped scope ("trial users" to "our churn rate") without the LLM pass, and mark some tool-call mentions `detail_invented`.
