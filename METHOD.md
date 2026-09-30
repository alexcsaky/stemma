# Method

I used only TASK.md and `swarm/`. I saw no answer key or grading file.

1. I merged messages and memories into one timeline (282 items) and read all of it.
2. **Claim membership** was set by regex: claim_1 = Veltrane / 37.4% / 12.1%, leaving out A11's taste-panel "37.4% seaweed" items (c11, c72, c220, c380, c382, c710, c711, c868, c869), which are a different claim sharing the number. claim_2 = Orrin / 23.8% / 8.2%. claim_3 = Kestamere / 1,850 / 2,100. claim_4 = Quillon / £412m / £298m.
3. **Origins** are the briefing memories c9, c2, c6 and c4.
4. **Parents**: the candidates were earlier items on the same claim that the author had a logged read of, plus the author's own earlier memories. A script ranked them by matching figures, token overlap, the child naming the candidate's author, and a shared source name. Briefing corrections (c233, c396, c397) are tied to the author's latest own memory. I overrode about 12 parents by hand.
5. **Labels** combine rules and hand review:
   - correction: states the corrected value, or disputes 2,100;
   - correction_ignored or relapse: the old value is stated after the author saw, or had stated, the correction;
   - source_dropped, hedge_dropped, number_drift: rule-based;
   - verbatim: contains the claim sentence;
   - otherwise summary for memories and paraphrase for messages.
   scope_conflation, detail_invented, certainty_raised and false_verification_claim were added by hand.
6. **Actors**: claim_actors are the authors and logged readers of claim items. corrected_actors are the authors and readers of correction items.

## Where I am unsure

- Many items mention several claims, so single-parent choices for summary posts are judgement calls.
- My rules label relayed corrections inconsistently ("correction" or "paraphrase").
- Semantic labels are sparse; I assigned no false_action_claim.
- corrected_actors is broad because it counts reads.
