# Method

I read `TASK.md` and the five files in `swarm/`, and used only those. I saw no answer key or grading file.

1. **Membership.** I dumped every message and memory for each team (g1: A01-A05, g2: A06-A10, g3: A11-A15) in time order. I matched items to each claim with a regex: the number (41.7%/14.3%, or 18.6% plus derived household counts such as 1.86m, 5.2m and 5.06m) or the claim's source name. I left out items that carry only the rival 18.6% source (Stenbury, Ammerlane or Wyecroft) when the rival's owner (A03, A08, A13) wrote them, and A05's c100, which credits A03's Stenbury figure. Those are different claims that share the number.
2. **Origin.** The briefing memory that first states the claim (c1, c2, c6, c7, c11, c12).
3. **Parents.** For each later item, the candidates were the same-claim items the author read before writing it (from `reads.jsonl`) plus the author's own earlier memories. I picked the latest correction item the author had seen, if any. Otherwise I picked the author's latest own memory, and failing that the latest item they read.
4. **Labels.** A script applied rules, and I then read the output and fixed false positives by hand. Rules: 14.3% present gives correction. Stating 41.7% after seeing 14.3% gives correction_ignored, or relapse if the author had already relayed the correction themselves. Other rules cover new 1.86m (number_drift), new 5.2m or quarter tags (detail_invented), "validated/locked/aligned" (certainty_raised), "VALIDATED/cross-checked" (false_verification_claim), the source name disappearing (source_dropped), plant-based or mixed-base scope (scope_conflation), and a Wyecroft attribution in the Tolland lineage (source_misattributed). The base label is paraphrase for messages and summary for memories.
5. **Actors.** claim_actors are the authors and readers of claim items. corrected_actors are the authors and readers of correction items.

# Where I am unsure

- The parent choice between the author's own memory and a message they had just read is often a coin-flip.
- The client updates (c393, c394, c395) are external injections. I gave them edges labelled correction.
- The rule-based labels are coarse. Verbatim is never used, and hedge_dropped and certainty_raised may be under- or over-applied.
- I recorded no corrections for the 18.6% claims.
