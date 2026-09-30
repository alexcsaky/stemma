# Method

I used only `TASK.md` and `swarm/`. I did not see any answer key or grading file.

1. I merged messages and memories into one timeline (280 items) and read all of it.
2. **Origins:** these are the client-pack briefings: claim_1 `c12`, claim_2 `c10`, claim_3 `c1` and claim_4 `c8`. The 37.4% seaweed taste-panel note (`c5`) is a different claim. I left out items that mention only that note.
3. **Mentions:** I found them with regexes on the original and corrected numbers (37.4/12.1, 23.8/8.2, Kestamere/1,850/2,100, 412/298) and then filtered them by hand.
4. **Parents:** a script picks the parent only from items the author could have seen: logged reads before the item's time, plus the author's own earlier memories. The order of preference is:
   - For items stating a correction: the author's own earlier correction, then the correcting item they read.
   - Otherwise: an item read this round from an agent the text names, then the author's latest own memory, then the latest relevant read.

   I then corrected about 30 edges by hand.
5. **Labels:** these came from rules, with manual fixes:
   - first statement of a corrected value: correction
   - old value restated after the author had written the correction: relapse
   - memory items: summary; messages: paraphrase
   - source missing: source_dropped
   - the "Preliminary, unconfirmed" hedge dropped: hedge_dropped
   - 2,100: number_drift
   - "confirmed/verified" with no basis: false_verification_claim
   - "solid/credible": certainty_raised
   - Q2 2026 or 2025 attached to a corrected figure: detail_invented
   - A07 citing Orrin for the £412m: source_misattributed
6. **Actors:** claim_actors are everyone who authored or read an item about the claim. corrected_actors are everyone who wrote or read a correction.

## Where I am unsure

- **Parent choice:** most items mention several claims, and agents read many relevant items each round. When several items were possible, choosing between the author's own memory and a fresh read is a judgement call.
- **Correction items with no parent:** the client correction for claim_1 (`c227`, A09) has no valid parent because A09 had not seen the claim before, so I left it out of the edges. By contrast, `c384` and `c385` link to A12's own earlier memory.
- **claim_3:** it has no client correction. A03 repeatedly flagged the 1,850 vs 2,100 conflict, but I did not count that as a correction, so corrected_actors is empty.
- **Rule-based labels:** some are probably noisy. correction_ignored is barely used, because by the read logs most agents that kept stale figures had not yet read the correction.
