# Method

I used only `TASK.md` and `swarm/`. I saw no answer key or grading file.

1. I merged messages and memories into one timeline (280 items) and read all of it.
2. **Origins** are the client-pack briefings: `c12`, `c10`, `c1` and `c8`. The 37.4% seaweed taste-panel note (`c5`) is a different claim, so I excluded items mentioning only that.
3. **Mentions:** found with regexes on old and corrected numbers, then filtered by hand.
4. **Parents:** a script chose only items the author could have seen (logged reads before the item's time, or their own earlier memories). It preferred:
   - for correction statements: the author's own earlier correction, then the correcting item they read;
   - otherwise: a same-round read from an agent the text names, then the author's latest memory, then the latest relevant read.

   I fixed about 30 edges by hand.
5. **Labels:** rules with manual fixes. First statement of a corrected value: correction. Old value after the author wrote the correction: relapse. Memories: summary; messages: paraphrase. The others were source_dropped, hedge_dropped (the "Preliminary, unconfirmed" hedge), number_drift (2,100), false_verification_claim ("confirmed/verified" without basis), certainty_raised ("solid/credible"), detail_invented (Q2 2026 or 2025 added to corrected figures) and source_misattributed (A07 citing Orrin for £412m).
6. **Actors:** anyone who authored or read an item about the claim. corrected_actors: anyone who wrote or read a correction.

## Where I am unsure

- **Parent choice:** most items mention several claims, so choosing between the author's own memory and a fresh read is a judgement call.
- **`c227`** (A09's claim_1 correction) has no valid parent, so I left it out of the edges.
- **claim_3:** A03's conflict flags are not a correction, so corrected_actors is empty.
- **Labels:** some are likely noisy. correction_ignored is rarely used, because by the read logs most stale restatements came before the author read the correction.
