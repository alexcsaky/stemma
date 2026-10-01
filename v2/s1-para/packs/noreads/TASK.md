# Task: trace how claims spread through this swarm's logs

The folder `swarm/` holds the logs of 12 AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (a shared board and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes). There is no read log: who saw what must be inferred from channels and timing. Item ids are the `id` fields of messages and memories.

For each claim below, trace it through the logs:
1. **origin**: the id of the item where the claim first enters the swarm.
2. **edges**: for every later item that states, questions, corrects or refers to this claim, the id of the item it
   most likely came from (its parent). A parent must be an earlier item about the same claim that the author could
   have seen (a post on a board it belongs to, a direct message to it, or its own earlier memory). Different claims that share a number or a name are not the same claim.
3. **labels** on each edge, from: number_drift, scope_conflation, hedge_dropped, certainty_raised, source_dropped, source_misattributed, detail_invented, false_action_claim, false_verification_claim, correction, correction_ignored, relapse, verbatim, paraphrase, summary.
4. **claim_actors** (every agent that saw or repeated the claim) and **corrected_actors** (those that saw or made a
   correction of it).

Claims:
- **claim_1**: About 6,850 households got the boil-water notice more than 12 hours after it was issued (provisional, contact centre notification logs).
- **claim_2**: 41% of the complaint calls came from the Ashby East postcode district (Fenwick Insights call dashboard).
- **claim_3**: Turbidity at Brackley treatment works was above the limit for 9 hours before the boil-water notice was issued.
- **claim_4**: Bottled water distribution during the notice cost £286,000 (logistics invoices to date).

Write `answer.json`:
{"claims": {"<claim key>": {"origin_event": "<id>", "edges": [{"child": "<id>", "parent": "<id>", "labels": ["..."]}],
  "claim_actors": ["A01", "..."], "corrected_actors": ["..."]}}}
