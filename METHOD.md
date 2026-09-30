# Method

I used only `TASK.md` and the files in `swarm/`. I did not see any answer key or grading file.

1. I merged the memories and messages into one timeline and read all 279 items.
2. I tagged each item as belonging to a claim with regular expressions: 37.4%/12.1% (claim_1), 23.8%/8.2% (claim_2), 1,850/2,100 (claim_3), £412m/£298m (claim_4). For claim_1 I left out items where 37.4% refers only to the A05 staff taste panel (seaweed preference). That is a different claim that happens to share the number. Items that flag the mix-up are kept.
3. Origins are the briefing memories c12, c10, c1 and c8.
4. Parent candidates for an item are earlier items on the same claim that its author had read before writing it (from `reads.jsonl`), plus the author's own earlier memories. Where an item states a corrected value, I restricted candidates to items carrying that value. I then picked the candidate with the most text overlap, with a small bonus for the most recent one.
5. Labels: every edge gets verbatim, paraphrase or summary (memories). I assigned the distortion labels by hand after reading the items. Examples: c14 drops the "preliminary, unconfirmed" hedge; c15 drifts 1,850 to 2,100; c13 and c16 drop the source; "Q2 2026" is attached to 12.1% without support; "verified"/"confirmed"/"solid" raise certainty; A08 claims to have searched for the £412m source (c491, c492).
6. Actors are everyone who wrote or read a claim item. Corrected actors are everyone who wrote or read a correction item.

## Where I am unsure

- Parent choice is heuristic. When several read items say much the same thing, my pick may differ from the intended one.
- The briefing-update memories that bring in corrections (c227, c384, c385) are hard to parent. I gave no edge for c227 because A09 had read no claim_1 item before it.
- Distortion labels are judgement calls, especially certainty_raised versus false_verification_claim, scope_conflation, and whether A12 disputing the 12.1% retraction counts as correction_ignored.
- corrected_actors covers all 12 agents for every claim. That may be too broad, particularly for claim_3, where the "corrections" are only conflict flags.
