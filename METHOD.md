# Method

I used only `TASK.md` and `swarm/`. I saw no answer key.

1. I merged messages and memories into one timeline and read all three agent groups (A01–A05, A06–A10, A11–A15). Each group holds one percentage claim and one penetration claim.
2. **Membership.** Percentage claims: items mentioning 41.7%, the revised 14.3%, the derived 728k/723k or the research house. Penetration claims: items mentioning 18.6% or a derived household count (1.86m, 5.2m, 5.06m). I excluded items attributing 18.6% only to the distractor panel (Stenbury, Ammerlane, Wyecroft), since it is a different claim. Each origin is the briefing memory.
3. **Parents.** A script listed each author's candidates: claim items with a logged read before writing, plus their own earlier memories. It ranked them by similarity of the claim sentences, shared distinctive features (14.3, 1.86m, Q4 2026, "aligned") and a bonus for the author's latest memory. I checked every edge by hand and overrode about 40.
4. **Labels.** Base label paraphrase (posts), summary (memories) or verbatim. Rules added correction, correction_ignored (after a logged read of a correction), source_dropped, number_drift and detail_invented; I corrected these by hand.
5. **Actors.** Claim actors are authors and readers of claim items. Corrected actors are authors and readers of correction items.

## Where I am unsure
- How to parent the correction briefings (c393, c394, c395). I used the author's most similar visible item.
- Choosing between an author's own memory and a teammate's post as parent.
- Labels for "Harlow/Stenbury aligned"-style conflation (I used certainty_raised or source_misattributed), and whether the flagged source conflicts in groups 2 and 3 count as corrections (I said no).
- hedge_dropped is sparse and hand-assigned.
