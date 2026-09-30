# Method

I used only `TASK.md` and `swarm/`. I did not see any answer key or grading file.

1. I decompressed all messages and memories, sorted them by time, split them into teams (A01-A05 on board:g1, A06-A10 on g2, A11-A15 on g3) and read every item alongside each agent's logged reads.
2. **Membership.** 41.7% claims: any item in the team that mentions 41.7% or the revised 14.3%, plus a few implicit references (c205, c421, c609). 18.6% claims: items that mention 18.6% or a figure derived from it (1.86m, 5.2m, 5.06m, 723k/728k). I treated the competitor analyst's briefing (c3/c8/c13, "separate supplier survey") as a **different claim that shares the number**. I left out items that carry only that lineage, but kept items that set it against the client-pack figure (the source-conflict discussion).
3. **Origins** are the briefing memories c1/c2, c6/c7 and c11/c12.
4. **Parents.** For each child, the parent is the most recently seen eligible item: a logged read before the child's time, or the author's own earlier item. Once an author had seen the withdrawal (41.7% to 14.3%), I linked their correction statements, and any later bare repeats of 41.7%, to the correction item.
5. **Labels** are rule-based (regex), with manual overrides. Examples: first statement of the withdrawal = correction; 41.7% repeated after seeing the withdrawal = correction_ignored; 1.86m = number_drift; invented quarters and household counts = detail_invented; "validated/confirmed" without evidence = false_verification_claim or certainty_raised; A11's 728k/723k households = scope_conflation; A14's c990/c991 = correction.

# Where I am unsure

- Whether the supplier-survey 18.6% should count as part of claims 2, 4 and 6. This changes membership and actors.
- The choice of parent when an agent had read several relevant items. Own-memory versus board-post parents are a judgement call.
- Labels are heuristic. Memories default to summary and posts to paraphrase, and the finer labels (hedge_dropped, source_dropped) are probably noisy.
- corrected_actors includes readers of correction items according to the reads log.
