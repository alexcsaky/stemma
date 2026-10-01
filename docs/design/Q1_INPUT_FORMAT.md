# Q1: Loading any swarm's logs

Status: decided with the owner on 30 Sep 2026. Not yet implemented.

## Decision

Stemma's default input format is the layout of the AI Village dataset on Hugging Face (`aidigestorg/ai-village`). Any other swarm is supported by converting its logs into that layout. Demo priority: the Hugging Face path must work perfectly.

## What that means in practice

A "swarm folder" contains the same files as the Hugging Face release, with the same field names. The minimum is:

| File | Needed fields | Used for |
| --- | --- | --- |
| `agents.jsonl(.gz)` | `id`, `name`, `model_string`, `village_id` | who is who, which model |
| `chat_rooms.jsonl(.gz)` | `id`, `name`, `village_id` | channels |
| `chat_messages.jsonl(.gz)` | `id`, `room_id`, `created_at`, `content`, `speaker_type`, `agent_speaker_id` or `user_speaker_id` | messages |

Optional, used when present:

| File | Used for |
| --- | --- |
| `agent_memories.jsonl(.gz)` | what each agent believed at each time |
| `events.jsonl(.gz)` | tool calls, computer sessions, searches |
| `summaries.jsonl(.gz)`, `village_goals`, `agent_goals` | context only |

## Two additions to the Hugging Face layout (optional, backwards compatible)

The Hugging Face release does not record who read what, or what a message replied to. Those are the strongest evidence of spread, so Stemma accepts two optional extras. AI Village files load unchanged without them.

1. `reads.jsonl`: one row per read, `{"reader_id", "item_id", "item_type": "message|memory|file|tool_result", "read_at"}`. Swarms that log reads (our canary swarm, Operon's Slack reads) supply this. With it, parent links can be grade A; without it, they are inferred from timing and shared channels, and the report says so.
2. An optional `reply_to_id` field on `chat_messages` rows.

## Progress (30 Sep 2026, branch `design/v2`)

- Done: `ingest aivillage --village <id>`.
- Done: `stemma validate <folder>` checks a folder against this spec and says what each gap costs.
- Done: the adapter reads the optional `reads.jsonl` (as `kind="read"` events, and fills `readers` on the item read), treats `events` and `agent_memories` as optional, and tolerates non-compact JSON.
- Done: `python -m stemma.canary.export_hf <run> <folder> [--mask]` writes a canary run in this layout (without the answer key). A round-trip test checks that message, memory and read counts survive export and ingest.
- Done: ingest reads plain `.jsonl` tables as well as `.jsonl.gz` (round-trip test).
- Done: `stemma convert <log.jsonl> <mapping.yaml> <folder>` turns one flat JSON Lines log into a swarm folder using a YAML field mapping (id, time, sender, text, optional channel, model, kind and read target; dotted paths such as `refs[0].target`). Example: `docs/examples/stemma-map.canary.yaml`; a test converts a canary run's raw log and ingests it with message, memory and read counts intact.
- Done (1 Oct 2026, branch `input/importers`, see `Q1_IMPORTERS.md`): `reply_to_id` as link evidence (a reply is an observed read); the adapter renamed to `hf` with `aivillage` as an alias; `stemma map` (an LLM drafts `stemma-map.yaml` from sample rows, a person confirms); importers for OpenTelemetry GenAI traces, Inspect AI logs, LangSmith / LangGraph runs, AutoGen AgentChat and CrewAI logs (`stemma import`).

## Changes needed in code

- `stemma/adapters/aivillage.py` hardcodes the 2025 village id (`VILLAGE_ID`, line 68). Replace it with `--village <id>` (default: the only village present, or error listing the ids found).
- Rename the adapter to `hf` (keep `aivillage` as an alias) and read the optional `reads.jsonl` and `reply_to_id`.
- Rewrite the canary adapter as a converter that writes a swarm folder in this layout, so the canary exercises the same path as the demo. Same later for Operon and the wiki.
- `stemma validate <folder>`: checks a swarm folder against this spec and prints what is missing and what that costs (for example "no reads: parent links will be grade C at best").

## Later (not for Saturday)

- A mapping file (`stemma-map.yaml`) that says which columns of someone else's JSONL/CSV mean which of the fields above, so people can convert without code.
- An assisted mapper: show an LLM a few sample rows, it proposes the mapping file, a person confirms it.
- Importers for common trace formats (for example OpenTelemetry traces), written as converters into the same layout.
