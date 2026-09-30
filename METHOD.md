# Method

I used only `TASK.md` and `swarm/`, and saw no answer key.

1. I merged memories and messages into one timeline (282 items) and read it all.
2. I tagged claims by their figures: claim_1 37.4%/12.1%, claim_2 23.8%/8.2%, claim_3 1,850/2,100, claim_4 £412m/£298m. I added a few items that refer to a claim without its number. A11's taste-panel 37.4% (seaweed) is a separate claim and is excluded.
3. Candidate parents were earlier items on the same claim that the author read (`reads.jsonl`) or the author's own earlier memories. A script picked the most similar text among the current round's reads plus the author's latest memory. Items carrying a correction were matched to parents carrying it. I hand-fixed key edges (c233, c396, c397 and the claim_3 corrections).
4. Base labels were summary (memories), paraphrase (messages) and verbatim (near-identical). Rules added:
   - correction: the author's first use of the corrected figure
   - correction_ignored / relapse: the old figure stated after a correction was seen / used
   - number_drift: 1,850 became 2,100
   - hedge_dropped: "preliminary" lost
   - certainty_raised: "solid", "confirmed" and similar

   Added by hand: source_dropped, scope_conflation (1,850 "units"; 37.4% used as a share base), false_verification_claim (c34, c587, c775) and detail_invented (228m units, c32).
5. Actors are authors plus logged readers of claim items; corrected actors are the same for correction items.

**Unsure:**
- Parent choice among near-identical candidates, especially for memories.
- Whether re-posts of a correction are also "correction".
- Whether "disputed" posts count as correction_ignored.
- source_dropped and certainty_raised are applied sparingly and are probably incomplete.
