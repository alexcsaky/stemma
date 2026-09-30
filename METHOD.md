# Method

I read all 276 items (messages and memories) in time order, then wrote a Python script over the logs.

**Claim detection.** Keyword rules per claim: claim_1 = "37.4%" in a purchase/penetration context, or "12.1%" (the client correction); A02's taste-panel 37.4% (c2, c24, c26, c91) is a different claim and was excluded unless the item also discussed penetration. claim_2 = "23.8%" or "8.2%"; claim_3 = "1,850" or "2,100"; claim_4 = "£412m" or "£298m". Origins are the briefing memories c5, c7, c9 and c11.

**Parents.** A candidate parent is an earlier item on the same claim that the author read before posting (reads.jsonl), or the author's own earlier memory. I ranked candidates by whether they carried the same figure variant, then by text similarity, then by recency.

**Labels.** The base label is summary for memories and paraphrase for messages (verbatim if very similar). The script adds correction_ignored or relapse when an item repeats the old figure after the author has seen or stated the correction, and correction when an item first carries the corrected figure from an uncorrected parent. I hand-added the distortion labels I found by reading: number_drift c15 (1,850 to 2,100), hedge_dropped c14, source_dropped c13/c16, false verification ("verified", "confirmed" with no source), certainty_raised, false_action_claim/detail_invented c321, and source_misattributed (A08 crediting A06 with 1,850 or A05 with seaweed).

**Actors.** claim_actors are everyone who wrote or read an item on the claim. corrected_actors are everyone who wrote or read an item carrying the correction.

**Uncertainty.** Parent choice among many near-identical board posts is the weakest part. Items that refer to a claim without its number (e.g. "the [source] note") are missed. The line between paraphrase and summary, and my judgement calls on certainty_raised versus false_verification_claim, are subjective. The client corrections (c231, c390, c391) have no in-swarm parent, so I linked each one to the prior item on that claim the author had seen. I saw no answer key.
