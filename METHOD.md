# Method

I merged `chat_messages` and `agent_memories` into one timeline and read it end to end. For each claim I tagged every item mentioning its figure (claim_1: 37.4%/12.1%; claim_2: 23.8%/8.2%; claim_3: 1,850/2,100; claim_4: £412m/£298m). I excluded items where 37.4% refers only to A02's staff taste panel (c2, c24, c26, c91, c201), since that is a different claim sharing the number. Origins are the briefing memories c5, c7, c9 and c11.

For each tagged item, a script listed the earlier tagged items the author could have seen: logged reads before the item's time, plus the author's own earlier items. Parent rules, in order:
1. If the child carries the corrected value, prefer parents that also carry it.
2. Prefer parents sharing the child's number.
3. A DM or memory written within a minute of the author's own post takes that post as parent.
4. For the claim's owner, prefer their own chain.
5. Otherwise prefer an item by an agent named next to the figure, or failing that the most recent one seen.

I then overrode about 20 parents by hand where the wording pointed elsewhere (for example c40←c5, c187←c46, c70←c11).

Labels: memories are `summary` and messages `paraphrase`. `correction` goes on items that introduce or relay a correction. `correction_ignored` or `relapse` goes on items that restate the old value after the author saw a correction. Specific mutations were labelled by hand: c14 hedge dropped, c13/c16 source dropped, c15 number drift, c321 false action, c164 false verification, c605/c763 invented year, misattributions c178/c334/c389.

Actors are the authors plus logged readers of tagged items. Corrected actors are the authors and readers of items carrying the correction.

Where I'm unsure:
- Parent choice for multi-claim memories and board posts. Many items are equally plausible parents, so the heuristic may miss the intended one.
- Whether conflation flags, questions and "monthly" rewordings should carry extra labels.
- Whether corrected_actors should include readers.

I saw nothing resembling an answer key.
