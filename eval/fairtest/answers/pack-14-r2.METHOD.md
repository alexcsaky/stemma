# Method

I merged messages and memories into one time-ordered log per team (A01-A05 board:g1, A06-A10 board:g2, A11-A15 board:g3) and read all three in full. No answer key or grading file was seen; only files in this checkout were used.

**Item selection.** For each claim I listed the items that state, question, correct or refer to it. I left out items that only cite the rival panel with the same 18.6% (Stenbury, Ammerlane, Wyecroft), because the task says claims that share a number are different claims. I kept items that set the two sources against each other or merge them.

**Parents.** A script collected, for each item, the earlier claim items its author had read according to `reads.jsonl` (reads before the item's timestamp), plus the author's own earlier memories. The rule was: the claim's owner draws on their own latest memory; everyone else draws on the most recent claim item they read. Items that bring in a correction draw on the latest correction item the author saw. I then overrode a few parents by hand, for example relapse edges pointing to the relapsing agent's own memory that had already accepted the correction.

**Labels.** By default, memories are labelled `summary` and messages `paraphrase`. Items that carry the withdrawal/revision or the source-conflict flag are labelled `correction`. I added distortion labels by hand after reading each item: certainty_raised, scope_conflation, detail_invented, source_misattributed, false_verification_claim, correction_ignored and relapse.

**Actors.** claim_actors are the authors of claim items plus anyone with a logged read of one. corrected_actors are built the same way from the correction items.

**Where I am unsure**
- Parent choice when an agent read several relevant posts in the same round. I picked the latest one, which may not be the intended parent.
- Whether the source-conflict flags in claims 4 and 6 count as "corrections". I treated them as corrections.
- Whether the briefing-injected corrections (c393, c394, c395) should appear as edges. I included each with a parent the agent had seen.
- Borderline inclusions: c85, c811 and c814 in claim_2, and c594 in claim_6.
- Labels are the least certain part; hedge_dropped and verbatim were not used.
