# Method

I merged all messages and memories into one timeline (279 items) and loaded `reads.jsonl`. No answer key or grading file was present; I used only this checkout.

**Claim detection.** Regex per claim: claim_1 = 37.4%/12.1% when used for adult purchase/adoption (A05's seaweed taste-panel 37.4% is a different claim and was excluded unless the item links it to the adult figure); claim_2 = 23.8%/8.2%; claim_3 = 1,850/2,100 stores; claim_4 = £412m/£298m. Items with the derived "~£333m" were assigned to claims 2 and 4.

**Parents.** Candidates were items about the same claim that the author had read before writing (per `reads.jsonl`), plus the author's own earlier memories. I scored candidates by matching figures, text similarity of the claim sentences and recency, then fixed a few by hand (for example, DM replies go to the DM being answered).

**Labels.** Rules first, then manual overrides. `correction` is used when a new value (12.1%, 8.2%, £298m) enters an agent's chain. `relapse` and `correction_ignored` depend on whether the author had stated or read the correction beforehand. `number_drift` is the 1,850 to 2,100 change (c15). `hedge_dropped` is on the loss of "Preliminary, unconfirmed". `source_dropped` and `certainty_raised` are detected by keywords. Otherwise an edge is `paraphrase`, or `summary` for memories. I hand-added `false_verification_claim`, `detail_invented`, `source_misattributed`, `scope_conflation` and `false_action_claim` where I judged them to apply.

**Actors.** `claim_actors` are the authors of claim items plus anyone who read one. `corrected_actors` are the same, restricted to items that carry a correction.

**Where I am unsure.**
- c227 (A09's client retraction note) has no earlier claim_1 item that A09 could have seen. I set its parent to the origin c12, which breaks the visibility rule.
- The keyword labels (certainty_raised, source_dropped) are noisy.
- The line between certainty_raised and false_verification_claim is a judgement call.
- Whether restating a correction should count as `correction` or `paraphrase` is unclear.
- For claim_3, I treated only A01's "my notes say 1,850" (c726) as a correction.
- Parent choice among several similar board posts is often ambiguous.
