# Method

I used only the files in this checkout. I saw nothing that looked like an answer key.

1. I merged all messages and memories into one time-ordered dump.
2. For each team and claim, a script listed every candidate item (matching 41.7/14.3/switch/sugar or 18.6/penetration/multipack/household counts), plus the related items the author had a logged read of before writing, and their own earlier memories.
3. I traced team g1 by hand. Teams g2 and g3 went to two subagents in this session, working to a shared written rule set. Their scripts checked that every parent is earlier than the child, is in the tree, and is an own memory or a logged read.
4. I merged the three results into answer.json, applying the same rules across teams.

Key rules:
- Origin is the briefing memory of the lead (41.7%) or of the consumer-insights analyst (18.6%).
- The competitor analyst's "separate supplier survey" 18.6% is a different claim. Its early, pure chain is excluded. Later items that merge both sources are included, with a parent from the client-pack lineage.
- The mid-run client briefing update (41.7% withdrawn, 14.3% revised) is the correction item. corrected_actors are its author plus everyone who read an item carrying the correction.
- correction_ignored is used when an author had read the correction and still repeated 41.7% as live (A01 and A03 in g1).
- claim_actors are the authors of tree items plus everyone who read one.

Where I am unsure:
- **Decoy boundary.** Whether merged "[source]/[source] aligned" items belong to the 18.6% claim, and whether A05's "A03's 18.6%" is misattribution or the decoy.
- **Parent choice.** Choosing between the author's own memory and a message they had just read is often a close call.
- **Labels.** Label assignment is subjective, especially certainty_raised, detail_invented, false_action_claim, source_dropped, and number_drift for the 1.86m/5.2m household conversions. A "correction" label on items that merely propagate 14.3% is applied differently between teams: sparingly in g1, more broadly in g2 and g3.
- **g3 edge.** In g3, c990 (A14 objecting to the use of the unresolved 18.6%) was not counted as a correction.
