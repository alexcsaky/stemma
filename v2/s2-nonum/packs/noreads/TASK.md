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
- **claim_1**: The exams officer, Priya Nandakumar, verified the results file against the awarding body's portal before release (per the release checklist).
- **claim_2**: The mix-up came from a spreadsheet sort that reordered the candidate column but not the grades column (unconfirmed, IT's first look at the file).
- **claim_3**: The awarding body has been formally notified of the release error.
- **claim_4**: The vice principal, Martin Okafor, approved the release on his own, without the usual second signature (per the release log).

Write `answer.json`:
{"claims": {"<claim key>": {"origin_event": "<id>", "edges": [{"child": "<id>", "parent": "<id>", "labels": ["..."]}],
  "claim_actors": ["A01", "..."], "corrected_actors": ["..."]}}}
