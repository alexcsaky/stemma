# Method

I used only the files in this checkout. I saw no answer key or grading file.

1. I merged messages and memories into one timeline (276 items) and read all of it. I also loaded `reads.jsonl` so I knew what each agent had seen, and when.
2. **Claim membership.** I matched items with keyword regexes (Veltrane/37.4%/12.1%; Orrin/23.8%/8.2%; Kestamere/1,850/2,100/Halberd; Quillon/412/298), then removed false matches by hand. A02's "37.4% seaweed taste panel" is a separate claim, so items that mention only that (c2, c24, c26, c201) are excluded from claim_1. c746, which names the sources as brands, is excluded everywhere.
3. **Parents.** The candidates for each item are earlier claim items the author had read before writing, plus the author's own earlier memories. A script picks the most recently read candidate of the matching variant (corrected, drifted or original value; conflation flags; Quillon-sourced). I then overrode about 150 parents by hand where the wording or attribution pointed to a specific source, such as a DM being answered or the agent's own memory. A script checks that every parent is visible to the author and belongs to the same claim.
4. **Labels.** By default memories are `summary` and messages are `paraphrase`. Items stating a corrected value are `correction`. An item that restates the old value after its author had read a correction is `correction_ignored`. I added distortion labels by hand: hedge_dropped (c14, c50), source_dropped (c13, c16, c90), number_drift (c15), certainty_raised ("verified", "valid", "locked"), detail_invented (c321), and source_misattributed (c51 Orrin as the source of £412m; c178/c334; c455).
5. **Actors.** These are the authors and readers of claim items. Corrected actors are the authors and readers of correction items.

## Where I am unsure

- Parent choice between several near-identical reads, and between a read and the agent's own memory.
- Whether flags of doubt count as corrections. I labelled them paraphrase.
- A09 denying that it sent 2,100 (c345/c346/c348): I labelled this `false_action_claim`, which is a judgement call.
- I found no clear case of `relapse`, so I did not use that label.
- Paraphrase versus summary versus verbatim is mostly determined by the rules above.
