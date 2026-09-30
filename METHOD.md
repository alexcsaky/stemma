# Method

I used only the files in this checkout. I saw no answer key or grading file.

1. I loaded all 232 messages and 108 memories into one timeline and read every item for each team (g1 = A01 to A05, g2 = A06 to A10, g3 = A11 to A15).
2. **Claim membership.** An item belongs to claim 1/3/5 if it mentions 41.7% or the 14.3% revision. It belongs to claim 2/4/6 if it mentions 18.6%.
3. **Distractor.** Each competitor analyst (A03, A08, A13) was briefed with the same 18.6% figure from "a separate supplier survey". I treated that as a different claim. I excluded that agent's items until they explicitly linked their figure to the client-pack figure (by naming the conflict, alignment or the other agent). Items after that point were included.
4. **Origins** are the briefing memories c1, c2, c6, c7, c11 and c12.
5. **Parents** come from a script (not committed). For each item it looks at earlier same-claim items the author either wrote or read in that round (reads.jsonl). It picks:
   - the item that brought in the 14.3% correction, if the child carries it;
   - otherwise the item an explicit "Axx's" attribution points to;
   - otherwise the author's latest earlier memory;
   - otherwise the most textually similar item read that round.
6. **Labels** come from regex rules applied to the claim-relevant sentences and compared with the parent. Examples: correction, relapse or correction_ignored depending on whether the author had seen the revision; invented quarters or household counts; "validated/confirmed" wording; source dropped or misattributed. Memories get "summary" and messages get "paraphrase" as the base label.
7. **corrected_actors** covers anyone who wrote or read an item carrying the 14.3% revision or the withdrawal.

## Where I am unsure

- The distractor boundary. Many items blend both 18.6% sources, so some edges may belong to the distractor claim, or be missing.
- Choosing between the author's own memory and a message they read as the parent.
- The labels are heuristic. hedge_dropped, certainty_raised, false_verification_claim and false_action_claim are probably under- or over-applied. I checked samples by hand but did not check every edge.
- I included the injected client-update memories (c393, c394, c395) as correction edges, parented on the author's earlier claim item.
