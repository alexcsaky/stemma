# Method

I merged messages and memories into one timeline (282 items) and read all of it, plus `reads.jsonl`.

**Tagging.** An item was tied to a claim by its figures: claim_1 = 37.4% of adults / 12.1% retraction; claim_2 = 23.8% / 8.2%; claim_3 = 1,850 / 2,100 supermarkets; claim_4 = £412m / £298m. I excluded A11's taste-panel 37.4% (seaweed preference; origin c11) because it is a different claim that shares the number. Items that only mention it, such as c380, c710, c711, c868 and c869, are left out. Items that refer to a claim without its number (for example "[source] scope") are not traced.

**Parents.** A candidate parent had to be an earlier item on the same claim that the author had read before posting (going by `reads.jsonl`), or one of the author's own earlier memories. A script ranked the candidates by word overlap, a matching figure (old or corrected), agent attributions such as "per A10" and how recent the read was. I checked every claim_3 edge by hand and overrode the key claim_1, claim_2 and claim_4 edges. These were mainly the correction chains (c233, c396 and c397, the client briefing updates), A07's use of penetration as a share basis and A02's false "value basis confirmed".

**Labels.** Labels come from hand overrides where I was confident, and heuristics everywhere else. Every edge gets a form label (paraphrase, or summary for memories). The heuristics also flag: correction when the child carries the corrected value; correction_ignored or relapse when the author had already seen or used the correction but repeats the old figure; and source_dropped, hedge_dropped and certainty_raised from keyword checks.

**Actors.** claim_actors are the authors and readers of tagged items. corrected_actors are the authors and readers of items labelled correction.

**Where I am unsure.**
- Parent choice among several read items that say the same thing, especially for claims 2 and 4, which have over 130 edges each.
- The heuristic source_dropped and certainty_raised labels, which are probably noisy.
- Whether A09's disputing of the uncited retraction should count as correction_ignored.
- Whether edges that pass on a correction should carry "correction".

I did not see any answer key or grading file.
