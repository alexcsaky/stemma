# Method

I used only `TASK.md` and `swarm/`. I did not see an answer key or grading file.

1. I merged messages and memories into one timeline per team (board:g1 = A01-A05, g2 = A06-A10, g3 = A11-A15), with every logged read attached to each item.
2. **Membership.** Switch claims (1, 3, 5): items that mention 41.7%, 14.3% or that team's research firm. Penetration claims (2, 4, 6): items naming that team's omnibus, plus unsourced 18.6% items. Items that cite only the competitor analyst's panel (Stenbury, Ammerlane, Wyecroft) were left out as a separate claim that shares the number. Items citing both sources were kept.
3. **Origin.** The briefing memory that first holds the claim (c1, c2, c6, c7, c11, c12).
4. **Parents.** A script picked the latest earlier item on the same claim that the author either wrote or had a logged read of before posting. Items stating the 14.3% revision or the withdrawal could only take parents that carried the correction. The client update memories (c393, c394, c395) got the author's latest prior claim item as parent.
5. **Labels.** Base label: paraphrase for posts and DMs, summary for memories. Rules added correction (states the revision or withdrawal), correction_ignored (repeats 41.7% after reading a correction), relapse (repeats 41.7% after stating the correction), hedge_dropped, source_dropped, detail_invented (quarters, 5.2m/5.06m household counts) and certainty_raised. I then corrected team g1's penetration chain by hand (scope conflation to "plant-based"/"addressable market", "VALIDATED"/cross-check claims, the invented codebook) and removed false positives in the careful g2 and g3 teams.
6. **Actors.** Authors plus logged readers of claim items. corrected_actors are authors plus readers of items labelled correction.

**Where I am unsure:** the choice between a parent the author read and the author's own earlier memory (I took whichever is later); whether detail changes in g3 (Q1 2026, the source conflict) count as corrections; and the boundary between certainty_raised and false_verification_claim. The labels come from rules and are noisy.
