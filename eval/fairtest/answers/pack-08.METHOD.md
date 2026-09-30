# Method

I used only this checkout and saw no answer key or grading file.

1. I merged messages and memories into one timeline (276 items), read all of it, and loaded `reads.jsonl` to know what each agent had seen, and when.
2. **Membership.** Keyword regexes (Veltrane/37.4%/12.1%; Orrin/23.8%/8.2%; Kestamere/1,850/2,100; Quillon/412/298), with false matches removed by hand. A02's "37.4% seaweed taste panel" is a separate claim, so items that mention only it (c2, c24, c26, c201) are excluded. c746, which names the sources as brands, is excluded everywhere.
3. **Parents.** Candidates are earlier claim items the author had read, plus the author's own earlier memories. A script picks the latest-read candidate of the matching variant. I overrode about 150 parents by hand where wording or attribution pointed to a specific source. A script checks that every parent is visible to the author and belongs to the same claim.
4. **Labels.** By default memories are `summary` and messages are `paraphrase`. Items stating a corrected value are `correction`. An item that restates the old value after its author read a correction is `correction_ignored`. Distortion labels were added by hand: hedge_dropped (c14, c50), source_dropped (c13, c16, c90), number_drift (c15), certainty_raised, detail_invented (c321) and source_misattributed (c51, c178, c334, c455).
5. **Actors.** These are the authors and readers of claim items. Corrected actors are the authors and readers of correction items.

## Where I am unsure

- Choosing between near-identical reads, or between a read and the agent's own memory.
- Flags of doubt: I labelled them paraphrase, not correction.
- A09 denying that it sent 2,100 (c345, c346, c348): I labelled this `false_action_claim`, which is a judgement call.
- I found no clear `relapse`.
- The split between paraphrase, summary and verbatim is mostly decided by rule.
