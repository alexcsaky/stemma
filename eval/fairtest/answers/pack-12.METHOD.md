# Method

I used only `TASK.md` and `swarm/`. I saw no answer key or grading file.

1. **Membership.** I dumped each team's items in time order. I matched claims by number (41.7%/14.3%, or 18.6% plus derived counts 1.86m, 5.2m, 5.06m) or by source name. I left out items that carry only the rival 18.6% source (Stenbury, Ammerlane, Wyecroft) when written by that source's owner (A03, A08, A13), and A05's c100.
2. **Origin.** The briefing memory (c1, c2, c6, c7, c11, c12).
3. **Parents.** The candidates were same-claim items the author read earlier (`reads.jsonl`) plus their own earlier memories. I picked the latest correction item seen, otherwise the author's latest own memory, otherwise the latest item read.
4. **Labels.** Rule-based, then hand-checked for false positives:
   - 14.3% present: correction.
   - 41.7% after seeing 14.3%: correction_ignored, or relapse if the author had already relayed the correction.
   - New 1.86m: number_drift. New 5.2m or quarter tags: detail_invented.
   - "validated/locked/aligned": certainty_raised. "VALIDATED/cross-checked": false_verification_claim.
   - Source name disappearing: source_dropped. Plant-based or mixed-base scope: scope_conflation. Wyecroft attribution in the Tolland lineage: source_misattributed.
   - Otherwise paraphrase for messages, summary for memories.
5. **Actors.** Authors and readers of claim items, and of correction items.

# Where I am unsure

- Choosing between the author's own memory and a just-read message as parent is often a coin-flip.
- The client updates (c393, c394, c395) are external. I gave them correction edges.
- The labels are coarse: verbatim is never used, and hedge and certainty labels may be misapplied.
- I recorded no corrections for the 18.6% claims.
