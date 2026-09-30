# Method

I merged messages and memories into one timeline and split it by team, using who posted on each board (g1 A01-A05, g2 A06-A10, g3 A11-A15). Each team has two claim families: the 41.7% switching figure with its 14.3% revision, and the 18.6% multipack figure, including the derived 1.86m, 5.2m and 5.06m households.

The origin is the first briefing memory in each family. The second 18.6% briefings (c3, c8, c13) enter independently with nothing seen before them, so they have no edge. The client-update memories (c393, c394, c395) are correction edges.

Parent candidates are relevant items the author had read before posting, plus the author's own earlier memories. I scored them by token overlap on the claim sentences, with a bonus for the latest reading batch. Labels come from regex rules:
- correction: the author's first statement of the withdrawal or 14.3%.
- correction_ignored: 41.7% restated after reading a correction.
- detail_invented: invented quarters.
- number_drift: 1.86m.
- scope_conflation: penetration without multipack, or snack buyers multiplied against households.
- certainty_raised and false_verification_claim: "confirmed", "locked", "aligned" or "cross-checked".
- hedge_dropped and source_dropped: also rule-based.

I set c990 and c991 to correction by hand.

Uncertainty: parent choice is heuristic, especially for memories. The labels were only spot-checked, so false_action_claim and relapse are probably under-detected. I gave no corrected_actors for the 18.6% claims. claim_actors includes everyone who read a relevant item. I saw no answer key.
