# Method

Worked only from `TASK.md` and `swarm/`. I saw nothing that looked like an answer key.

1. **Merged items.** I merged the memories and messages into one timeline (282 items) and read all of it.
2. **Tagged claims.** I tagged each item by the claim numbers it carries:
   - claim_1: 37.4% / 12.1%
   - claim_2: 23.8% / 8.2%
   - claim_3: 1,850 / 2,100
   - claim_4: £412m / £298m

   I also added a few items that refer to a claim without its number (for example "[source] scope" or "retraction doc"). A11's staff taste-panel 37.4% (seaweed) is a different claim. Items that mention it only are left out of claim_1.
3. **Chose parents.** For each item, the candidate parents were earlier items on the same claim that the author read (from `reads.jsonl`) or the author's own earlier memories. A script picked the candidate whose text was most similar, drawing from the reads in the current round plus the author's latest memory. An item carrying a correction (12.1%, 8.2%, £298m, or dropping 2,100) was matched to a parent that also carried the correction, where one existed. I then hand-fixed the key edges, such as the briefing corrections c233, c396 and c397, and several claim_3 corrections.
4. **Labelled edges.** Every edge got a base label: summary for memories, paraphrase for messages, verbatim for near-identical text. Other labels came from rules:
   - correction: the author's first statement of the corrected figure.
   - correction_ignored: states only the old figure after seeing a correction.
   - relapse: states the old figure after the author had used the corrected one.
   - number_drift: 1,850 became 2,100.
   - hedge_dropped: "preliminary" was lost.
   - certainty_raised: words like "solid" or "confirmed" were added.

   Labels added by hand: source_dropped, scope_conflation (1,850 "units"; 37.4% used as a share base), false_verification_claim (c34, c587, c775) and detail_invented (the 228m units in c32).
5. **Listed actors.** Claim and corrected actors are the authors plus the logged readers of claim items and of correction items.

**Where I am unsure.**
- Parent choice between several near-identical candidates, especially for memories that summarise many reads.
- Whether a correction should be labelled on every re-post or only on each author's first one.
- Whether "disputed" posts count as correction_ignored.
- source_dropped and certainty_raised are applied conservatively and are likely incomplete.
- The "[source] Index" wording appears independently, so I did not label it as detail_invented.
