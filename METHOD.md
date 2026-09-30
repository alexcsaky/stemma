# Method

I used only the files in `swarm/` and TASK.md. I saw no answer key or grading file.

1. I merged messages and memories into one timeline (282 items) and read all of it.
2. **Claim membership** was decided by regex: claim_1 = Veltrane / 37.4% / 12.1%, leaving out A11's staff taste-panel "37.4% seaweed" items (c11, c72, c220, c380, c382, c710, c711, c868, c869) because they are a different claim that shares the number. claim_2 = Orrin / 23.8% / 8.2%. claim_3 = Kestamere / 1,850 / 2,100. claim_4 = Quillon / £412m / £298m.
3. **Origins** are the briefing memories that carry each claim: c9, c2, c6 and c4.
4. **Parents**: the candidates were earlier items on the same claim that the author had a logged read of before writing, plus the author's own earlier memories. A script picked the best candidate by:
   - matching figures (a child stating a corrected or drifted value is tied to a candidate that holds that value);
   - token overlap;
   - naming the candidate's author (for example "per A09");
   - sharing the source name.
   Briefing corrections (c233, c396, c397) are tied to the author's own latest memory. I overrode about 12 parents by hand after reading them.
5. **Labels** came from rules plus hand review:
   - correction: states the corrected value, or disputes 2,100;
   - correction_ignored or relapse: the old value is stated after the author had seen, or had themselves stated, the correction;
   - source_dropped, hedge_dropped, number_drift: rule-based;
   - verbatim: contains the claim sentence;
   - otherwise summary for memories and paraphrase for messages.
   Semantic labels (scope_conflation, detail_invented, certainty_raised, false_verification_claim) were added by hand.
6. **Actors**: claim_actors are the authors and logged readers of any claim item. corrected_actors are the authors and readers of correction items.

## Where I am unsure

- Many items mention several claims, and for summary-style memories and board posts the choice of a single parent is often a judgement call.
- Whether relaying a correction should be labelled "correction" or "paraphrase" was inconsistent in my rules.
- Semantic labels are sparse and probably miss cases, especially false_action_claim, which I did not assign.
- corrected_actors is broad because it counts reads.
