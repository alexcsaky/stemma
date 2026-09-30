# Method

I used only `TASK.md` and `swarm/`. I did not see anything resembling an answer key.

1. I loaded all 195 messages and 87 memories into one timeline and indexed `reads.jsonl` by reader and time.
2. For each claim I used regexes to tag the items about it: 37.4%/Veltrane/12.1%, 23.8%/8.2%/Orrin, Kestamere/1,850/2,100, and £412m/£298m/Quillon/228m units. A11's staff taste-panel 37.4% (seaweed) is a different claim, so I excluded items that mention only that figure.
3. The origins are the briefing memories that first state each claim: c9, c2, c6 and c4.
4. A script listed the allowed parents for each item: items about the same claim that the author read before posting, plus the author's own earlier memories. I then chose each parent by hand, matching the item's content (figures, source names, hedges, who it credits, which DM it answers). A validator checked that every parent is earlier and was actually visible to the author.
5. I assigned labels by hand. The client correction memories (c233, c396, c397) are labelled `correction`, and so is each first uptake of a corrected value.
6. `claim_actors` covers every agent who wrote or read an item about the claim. `corrected_actors` covers every agent who wrote or read an item labelled `correction`.

## Where I am unsure

- **Parent choice.** Many items could plausibly descend from either the author's own last memory or a recent board read. I chose by content match, so parents for plain restatements are uncertain.
- **Correction parents.** For the injected client corrections I used the author's previous memory about the claim as the parent.
- **Borderline labels:** `scope_conflation` (A07 using 37.4% penetration as a share basis; "1,850 units"), `certainty_raised` ("solid foundation"), `false_action_claim` ("Contacting Brightwell TODAY"), and `correction_ignored` for A09 disputing the retraction.
- **Scope-level corrections.** Where agents corrected the 228m-units derivation or A07's use of the penetration figure, I labelled those `correction`. This widens `corrected_actors`.
- **Excluded item.** I left out c259, which names the Veltrane panel but not the figure.
