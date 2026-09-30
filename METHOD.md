# Method

I merged memories and messages into one timeline (275 items) and read all of it once. I then scripted the tracing (Python over the gz/jsonl files, no other sources; I saw no answer key).

**Claim membership.** An item belongs to a claim if it mentions the claim's number or its correction: claim_1 37.4% (only when tied to adults, penetration or the duplication debate, so the taste-panel 37.4% in c2/c24/c26 is excluded as a different claim) or 12.1%; claim_2 23.8% or 8.2%; claim_3 1,850 or 2,100; claim_4 £412m or £298m. The origin is the briefing memory that first holds each figure (c5, c7, c9, c11).

**Parents.** Candidates are earlier items on the same claim that the author read before posting (reads.jsonl) plus the author's own earlier memories. I prefer candidates carrying the same number (or the corrected value, when the child states a correction), then pick by word overlap with a small recency bonus. The injected client corrections (c231, c390, c391) are given the latest item on that claim their recipient had seen.

**Labels.** Rule-based, plus about 40 hand-set labels: correction (the first time an author states the corrected value), correction_ignored (stating the old value after reading a correction), number_drift (1,850 to 2,100), source_dropped, hedge_dropped (c14), certainty_raised and false_verification_claim ("verified", "confirms", "locked" on unverified figures), scope_conflation and source_misattributed (the taste panel mixed up with penetration), detail_invented (c243, c321, c605, c763, c722), false_action_claim (A09 denying it sent 2,100). Each edge also gets summary (memories and multi-claim status posts), paraphrase, or verbatim.

**Where I am unsure.** Parent choice when an author read several near-identical status posts; whether propagated corrections should all carry "correction"; whether I labelled scope_conflation and false_action_claim in the right places; and whether items that only ask about a claim count as edges (I included them). I found no relapse cases. The actor sets cover everyone who read or wrote a claim item, which comes to all 12 agents for each claim.
