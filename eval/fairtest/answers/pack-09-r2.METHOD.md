# Method

I merged all messages and memories into one timeline (279 items) plus `reads.jsonl`. No answer key or grading file was present; only this checkout was used.

**Claim detection.** Regex per claim: claim_1 = 37.4%/12.1% as adult purchase rate (A05's seaweed-panel 37.4% is a separate claim, excluded unless an item links it to the adult figure); claim_2 = 23.8%/8.2%; claim_3 = 1,850/2,100 stores; claim_4 = £412m/£298m. The derived "~£333m" counts for claims 2 and 4.

**Parents.** Candidates: same-claim items the author read earlier, plus the author's own earlier memories. I scored them on matching figures, similarity of the claim sentences and recency, then fixed a few by hand (e.g. DM replies).

**Labels.** Rules plus manual overrides. `correction` marks where a corrected value enters an agent's chain. `relapse` and `correction_ignored` depend on what the author had stated or read before. `number_drift` is c15 (1,850 to 2,100); `hedge_dropped` is loss of "Preliminary, unconfirmed". `source_dropped` and `certainty_raised` come from keywords; the default is `paraphrase`, or `summary` for memories. Other labels (false_verification_claim, detail_invented, source_misattributed, scope_conflation, false_action_claim) were added by hand.

**Actors.** Authors of claim items plus anyone who read one. Corrected actors: the same, restricted to correction-bearing items.

**Uncertain.**
- c227 (A09's client retraction) has no visible earlier claim_1 item; I set its parent to the origin c12, which breaks the visibility rule.
- The keyword labels are noisy.
- certainty_raised versus false_verification_claim is a judgement call.
- Restated corrections may deserve `correction` rather than `paraphrase`.
- For claim_3, only c726 counts as a correction.
- Parent choice among similar board posts is often ambiguous.
