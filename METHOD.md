# Method

I used only the files in this checkout (no other branches, web or GitHub). I saw nothing resembling an answer key.

**Grouping.** The 15 agents form three isolated teams (A01-A05 on board:g1, A06-A10 on g2, A11-A15 on g3), each briefed with the same two claims. I mapped claim_1/2 to g1 (origins c1, c2), claim_3/4 to g2 (c6, c7) and claim_5/6 to g3 (c11, c12).

**Separate 18.6% claim.** The competitor analyst in each team (A03, A08, A13) was briefed with the same 18.6% figure from a separate supplier survey with a different source. I treated that as a different claim. I excluded that analyst's items when they cite only their own survey, and kept their items that refer to or merge in the client-pack figure.

**Parents.** A Python script collected every item mentioning 41.7/14.3 (odd claims) or 18.6 (even claims). For each one, the parent is the most recent earlier item in the same claim set that the author had read before posting (from reads.jsonl) or had written themselves. For children that carry the 14.3% correction, I preferred a parent that also carries it. The script checks that every parent was visible to the author.

**Labels.** Every edge gets a base label: summary for memories, paraphrase for messages, verbatim above 0.9 string similarity. Correction, correction_ignored and relapse come from whether the author had seen or stated the correction beforehand. I added distortion labels by reading the items: in g1, "A03's 18.6%" (source_misattributed), "VALIDATED/confirmed/cross-checked" (false_verification_claim, certainty_raised), invented quarters and household counts (detail_invented) and "addressable/plant-based market" (scope_conflation). g2 and g3 are careful, so I labelled few distortions there.

**Where I am unsure.**
- Whether the correction label belongs on every edge that repeats the correction or only on the first.
- Parent choice when several visible items fit equally.
- My treatment of the client-reported briefing updates (c393, c394, c395) as correction edges.
- Whether the "Q1 2026" and "[source] vs [source]" corrections in g3 count as corrections of claim_6.
- Distortion labels in g1 are judgement calls. corrected_actors for the 18.6% claims is thin.
