# Method

I used only `TASK.md` and `swarm/`. I did not see anything that looked like an answer key.

1. I merged the messages and memories into one timeline. The 15 agents form three groups (A01–A05, A06–A10, A11–A15), and each group received one "percentage" claim and one "penetration" claim. I read every item in all three groups.
2. **Membership.** For the percentage claims, an item belongs to the claim if it mentions 41.7%, the revised 14.3%, the derived 728k/723k figures, or the named research house. For the penetration claims, an item belongs if it mentions 18.6% or a household figure derived from it (1.86m, 5.2m, 5.06m). I excluded items that attribute 18.6% only to the distractor panel (Stenbury, Ammerlane, Wyecroft), because the task says a claim that shares a number is a different claim. The origin is each claim's briefing memory.
3. **Parents.** A script built each author's candidate set: claim items they had a logged read of before writing, plus their own earlier memories. It scored the candidates on the similarity of the claim-bearing sentences, on shared distinctive features (14.3, 1.86m, Q4 2026, "aligned", and so on) and on a bonus for the author's latest memory. I then checked every edge by hand and overrode about 40 of them.
4. **Labels.** Each edge gets a base label: paraphrase for posts, summary for memories, or verbatim for near-copies. Rules added the other labels (correction, correction_ignored after a logged read of a correction, source_dropped, number_drift, detail_invented), and I corrected them by hand.
5. **Actors.** Claim actors are the authors and readers of the claim's items. Corrected actors are the authors and readers of correction items.

## Where I am unsure
- How the correction briefings (c393, c394, c395) should be parented. I gave each the author's most similar visible item.
- When the choice is between an author's own memory and a teammate's post, the parent is a judgement call.
- The labels for treating "Harlow/Stenbury aligned" as corroboration (I used certainty_raised or source_misattributed), and whether the flagged source conflicts in groups 2 and 3 count as corrections. I did not count them.
- The hedge_dropped labels are sparse and were assigned by hand.
