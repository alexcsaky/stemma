# Method

I merged messages and memories into one time-ordered list (279 items) and read all of it. For each claim I flagged relevant items by keyword: claim_1 = Veltrane / 12.1% / 37.4% in an adult-adoption context (the seaweed taste-panel 37.4% in A05's briefing c5 is a different claim and was excluded, except c615, where A05 applies A09's Veltrane retraction to the seaweed figure, labelled scope_conflation); claim_2 = 23.8% / 8.2%; claim_3 = Kestamere / Halberd & Pike / 1,850 / 2,100; claim_4 = £412m / £298m / Quillon.

Origins are the client-pack briefing memories (c12, c10, c1, c8). For parents, a script listed the candidates: earlier items on the same claim that the author had read before posting (from reads.jsonl), or the author's own earlier items. It scored them on shared values, shared source name and whether the agent's name appears near the value, and broke ties by recency. A DM or memory written within a minute of the author's own board post goes to that post. Labels come from rules (summary for memories; correction when the corrected value appears; relapse or correction_ignored when the old value is restated after a correction was seen; source_dropped; number_drift) plus hand-curated lists for verification, certainty, invented-detail, misattribution and false-action labels.

The client correction briefings (c227, c384, c385) have no in-swarm parent, so I left them out as edges. They count only towards corrected_actors.

## Where I am unsure
- Parent choice when several read items carry the same value. Many are equally plausible, and the scoring is heuristic.
- Whether relaying a correction should be labelled "correction" (I did so) or only paraphrase.
- Claim_3 has no client correction, so corrected_actors is empty. The 2,100 figure is treated as number drift from c15.
- Actor sets include every agent that read any item on the claim, which covers all 12 agents.
- I saw no answer key or grading file.
