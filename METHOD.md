# Method

I merged memories and messages into one timeline and read all 279 items in full. Origins are the four client-research-pack briefing memories (c12, c10, c1, c8). The retraction or revision memories (c227 for claim_1, c384 for claim_2, c385 for claim_4) are where the corrections enter.

A script then found every item mentioning each claim's figures: 37.4%/12.1%, 23.8%/8.2%, 1,850/2,100 and £412m/£298m. For claim_1 I left out A05's statements about the seaweed taste panel (c5, c289, c448, c451, c615), because that is a different claim with the same number. Items that point out the clash between the two 37.4% figures stay in.

For each item, the candidate parents were the claim items that the author had a logged read of before posting, plus the author's own earlier memories. The script picked:
- a read item by an agent the child cites (such as "per A09"), if there was one;
- otherwise, for memories, the author's own latest memory;
- otherwise, the latest read.

It matched on the variant: parents carrying the corrected value for children that use it, and the old value otherwise. Labels came from rules (source dropped, certainty words, correction on first adoption, correction_ignored or relapse after a logged read of a correction, and summary for memories). I then fixed a handful by hand: number drift only at c15, detail invented for the "Q2 2026" / "2025" labels added to corrected figures (c396, c586, c662), false verification or action claims, and scope conflation (c814).

c227 has no edge: A09 never read any claim_1 item before it, so there is no parent it could have seen.

# Where I am unsure

- Parent choice between the author's own memory and a recent read is often a coin toss.
- The label rules are approximate; certainty_raised and hedge_dropped are the least reliable.
- claim_actors includes everyone with a logged read of any claim item. Every agent qualifies, which may be broader than intended.
- claim_3 has no correction, so corrected_actors is empty.
- I saw no answer key or grading file.
