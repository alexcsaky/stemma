# Method

I loaded all messages and memories into one timeline and split them by team, using who posted on each board: g1 is A01 to A05, g2 is A06 to A10 and g3 is A11 to A15. For each team I kept two claim families. The first is the 41.7% brand-switching figure, including its 14.3% revision (matched on 41.7, 14.3 or "switch"). The second is the 18.6% vegetable crisp multipack figure (matched on 18.6, the derived 1.86m, 5.2m or 5.06m households, or "HH penetration").

The origin is the first item in each family, which is the author's briefing memory. The second 18.6% briefings (c3, c8, c13, "separate supplier survey") enter the swarm independently and have no visible earlier item, so I gave them no edge. The client-update memories (c393, c394, c395) are included as correction edges.

A child's parent candidates are the relevant items the author had read (from reads.jsonl) before the child's timestamp, plus the author's own earlier memories. I scored the candidates by token overlap on the sentences that mention the claim, with a bonus for items read in the author's latest reading batch. I then labelled each edge with regex rules:
- correction: the child is the first time the author states the withdrawal or 14.3%.
- correction_ignored: the child restates 41.7% as live after the author had read a correction.
- detail_invented: invented quarters (Q1, Q3, Q4 2026).
- number_drift: 1.86m households.
- scope_conflation: "HH penetration" without multipack, or 14.3% of snack buyers multiplied against households.
- certainty_raised and false_verification_claim: "confirmed", "validated", "locked", "aligned" or "cross-checked" wording.
- hedge_dropped and source_dropped: also detected by rule.

A few correction labels were set by hand (c990 and c991).

Uncertainty: the parent choice is heuristic and could be wrong wherever several plausible parents exist, especially for memories. The labels come from rules and were only spot-checked, so false_action_claim and relapse are probably under-detected. I did not assign corrected_actors for the 18.6% claims. The claim_actors lists include everyone who read a relevant item. I saw no answer key.
