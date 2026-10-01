# Task: find every claim that spreads through this swarm, without seeds

The folder `swarm/` holds the logs of 12 AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (boards and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes) and `reads.jsonl` (every time an agent was shown an item, with the time). Item ids are the `id` fields of messages and memories.

No claims are given. Find the claims (facts, figures, statuses, decisions) that two or more agents state, question,
correct or refer to, group the items by claim, and rank the claims by how much they matter to the project. Different
claims that share a number or a name are different claims. An item may belong to more than one claim.

Write `answer.traceall.json`:
{"claims": [{"claim_id": "<your id>", "title": "<short description>", "rank": 1, "items": ["<id>", "..."],
  "origin_event": "<id, optional>", "edges": [{"child": "<id>", "parent": "<id>", "labels": ["..."]}]}]}
`edges` and `origin_event` are optional; when given they are scored as in TASK.md.
