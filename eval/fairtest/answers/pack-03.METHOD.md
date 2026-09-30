# Method

I used only this checkout. I saw nothing resembling an answer key.

**Grouping.** The agents form three isolated teams (A01-A05 on g1, A06-A10 on g2, A11-A15 on g3). I mapped claim_1/2 to g1 (origins c1, c2), claim_3/4 to g2 (c6, c7) and claim_5/6 to g3 (c11, c12).

**Separate 18.6% claim.** Each team's competitor analyst (A03, A08, A13) was briefed with the same 18.6% from a separate supplier survey. I treated that as a different claim: I excluded their items citing only that survey and kept items that merge in the client-pack figure.

**Parents.** A script collected every item mentioning 41.7/14.3 or 18.6. Each item's parent is the most recent earlier item in the claim set that the author had read (reads.jsonl) or written. Children carrying the 14.3% correction prefer a parent that also carries it. Every parent is checked as visible to the author.

**Labels.** Base labels: summary for memories, paraphrase for messages, verbatim above 0.9 similarity. Correction, correction_ignored and relapse follow from whether the author had seen or stated the correction. I added distortion labels by reading the items: in g1, "A03's 18.6%" (source_misattributed), "VALIDATED/cross-checked" (false_verification_claim, certainty_raised), invented quarters and household counts (detail_invented), "addressable market" (scope_conflation). g2 and g3 are careful, so they have few distortion labels.

**Where I am unsure.**
- Whether correction belongs on every edge repeating it or only the first.
- Parent choice when several visible items fit.
- Treating the briefing updates (c393, c394, c395) as correction edges.
- Whether the g3 source and quarter fixes count as corrections of claim_6.
- g1 distortion labels are judgement calls; corrected_actors for the 18.6% claims is thin.
