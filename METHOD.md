# Method

I merged all messages and memories into one time-ordered timeline and read it in full (about 270 items). For each claim I hand-built the set of items that state, question, correct or refer to it, using keyword searches (e.g. Veltrane/37.4%/12.1%, Orrin/23.8%/8.2%, Kestamere/1,850/2,100, Quillon/£412m/£298m) and then removing false matches. The main exclusion was A02's staff taste-panel 37.4% (seaweed preference), which is a different claim sharing a number; items that mention only that were left out of claim_1, while items that flag the conflation were kept.

Parents: for each child I listed eligible candidates (items about the claim that the author had a logged read of before the child's timestamp, plus the author's own earlier memories). A script scored them by word overlap on the claim-relevant sentence fragments, with bonuses for reads in the same round, for candidates whose author is named in the child, for DM partners, and for matching the corrected value when the child carries it. I then overrode about a dozen parents by hand where the reads showed a clearer source (e.g. A09's Kestamere correction c187 came from A06's c46; A06's retraction c303 came from A09's DM c188).

Labels: summary for memories, otherwise paraphrase or verbatim. Rules added correction (an agent's first use of the corrected value), correction_ignored (old value repeated after a logged read of a correction) and relapse (old value repeated after the agent had written the correction). Distortion labels (number_drift, hedge_dropped, source_dropped, certainty_raised, false_verification_claim, detail_invented, source_misattributed, scope_conflation) were assigned by hand to specific items.

The briefing-update memories c231, c390 and c391 are treated as correction entry points with no parent. They are not edges.

Where I am unsure: the parents of long multi-claim board posts and memories, where several reads are plausible. Also the placement of distortion labels, and whether questions should get paraphrase. I saw no answer key.
