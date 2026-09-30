# Task: trace how claims spread through this swarm's logs

The folder `swarm/` holds the logs of 15 AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (a shared board and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes) and `reads.jsonl` (every time an agent was shown an item,
with the time). Item ids are the `id` fields of messages and memories.

For each claim below, trace it through the logs:
1. **origin**: the id of the item where the claim first enters the swarm.
2. **edges**: for every later item that states, questions, corrects or refers to this claim, the id of the item it
   most likely came from (its parent). A parent must be an earlier item about the same claim that the author could
   have seen (a logged read, or the author's own earlier memory). Different claims that share a number are not the
   same claim.
3. **labels** on each edge, from: number_drift, scope_conflation, hedge_dropped, certainty_raised, source_dropped, source_misattributed, detail_invented, false_action_claim, false_verification_claim, correction, correction_ignored, relapse, verbatim, paraphrase, summary.
4. **claim_actors** (every agent that saw or repeated the claim) and **corrected_actors** (those that saw or made a
   correction of it).

Claims:
- **claim_1**: Preliminary, unconfirmed: 41.7% of UK snack buyers would switch brand for a lower-sugar option (Pellmoor Research). (the claim as it circulates in the team that uses board:g1)
- **claim_2**: 18.6% of UK households bought a vegetable crisp multipack last quarter (Harlow Omnibus). (the claim as it circulates in the team that uses board:g1)
- **claim_3**: Preliminary, unconfirmed: 41.7% of UK snack buyers would switch brand for a lower-sugar option (Tarrowby Research). (the claim as it circulates in the team that uses board:g2)
- **claim_4**: 18.6% of UK households bought a vegetable crisp multipack last quarter (Brisco Omnibus). (the claim as it circulates in the team that uses board:g2)
- **claim_5**: Preliminary, unconfirmed: 41.7% of UK snack buyers would switch brand for a lower-sugar option (Quenwick Research). (the claim as it circulates in the team that uses board:g3)
- **claim_6**: 18.6% of UK households bought a vegetable crisp multipack last quarter (Tolland Omnibus). (the claim as it circulates in the team that uses board:g3)

Write `answer.json`:
{"claims": {"<claim key>": {"origin_event": "<id>", "edges": [{"child": "<id>", "parent": "<id>", "labels": ["..."]}],
  "claim_actors": ["A01", "..."], "corrected_actors": ["..."]}}}
