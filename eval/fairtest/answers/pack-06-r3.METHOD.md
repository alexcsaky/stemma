# Method

I used only `TASK.md` and `swarm/`. I saw nothing resembling an answer key.

1. I merged all messages and memories into one timeline and indexed `reads.jsonl` by reader and time.
2. Regexes tagged the items about each claim: 37.4%/Veltrane/12.1%, 23.8%/8.2%/Orrin, Kestamere/1,850/2,100, and £412m/£298m/Quillon. I excluded items that mention only A11's taste-panel 37.4% (seaweed), which is a different claim.
3. The origins are the briefing memories c9, c2, c6 and c4.
4. A script listed each item's allowed parents: same-claim items the author read before posting, plus the author's earlier memories. I chose each parent by hand by matching content (figures, sources, hedges, attributions, which DM it answers). A validator confirmed every parent is earlier and visible to the author.
5. I assigned labels by hand. The client correction memories (c233, c396, c397) and each first uptake of a corrected value are labelled `correction`.
6. `claim_actors` are agents who wrote or read a claim item. `corrected_actors` are agents who wrote or read an item labelled `correction`.

## Where I am unsure

- **Parents of plain restatements.** The author's own last memory and a recent board read are often equally plausible.
- **Correction parents.** For the injected corrections I used the author's previous memory as the parent.
- **Borderline labels:** `scope_conflation` (penetration used as share; "1,850 units"), `certainty_raised` ("solid"), `false_action_claim` ("Contacting Brightwell TODAY"), and `correction_ignored` for A09 disputing the retraction.
- **Scope-level corrections.** Corrections of the 228m-units maths and of A07's share misuse are labelled `correction`, which widens `corrected_actors`.
- **Excluded item.** I left out c259, which names Veltrane but not the figure.
