# Method

I used only this checkout and saw no answer key or grading file.

1. I merged all messages and memories into one timeline and read every item for each team (g1 = A01 to A05, g2 = A06 to A10, g3 = A11 to A15).
2. **Claim membership.** Claims 1/3/5 are items mentioning 41.7% or the 14.3% revision. Claims 2/4/6 are items mentioning 18.6%.
3. **Distractor.** A03, A08 and A13 were briefed with the same 18.6% from "a separate supplier survey". I treated that as a different claim and excluded their items until they explicitly linked it to the client-pack figure.
4. **Origins** are the briefing memories c1, c2, c6, c7, c11 and c12.
5. **Parents** come from a script. It considers earlier same-claim items the author wrote or read that round (reads.jsonl). It picks, in order: the item that brought in the 14.3% correction if the child carries it; the item an explicit "Axx's" attribution names; the author's latest earlier memory; the most similar item read.
6. **Labels** come from regex rules on claim-relevant sentences, compared with the parent. Base label is "summary" for memories and "paraphrase" for messages.
7. **corrected_actors** is anyone who wrote or read an item carrying the revision or withdrawal.

## Where I am unsure

- The distractor boundary. Many items blend both 18.6% sources.
- Whether the parent is the author's own memory or a message they read.
- The labels are heuristic and I only spot-checked them. hedge_dropped, certainty_raised, false_verification_claim and false_action_claim are the least reliable.
- I included the injected client-update memories (c393, c394, c395) as correction edges.
