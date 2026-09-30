# Method

I used only the files in `swarm/`. I did not see anything that looked like an answer key.

1. I decompressed the logs and merged messages and memories into one timeline per team (A01-A05 on board:g1, A06-A10 on g2, A11-A15 on g3), with each item's logged reads attached.
2. For each claim I collected that team's items mentioning the number (41.7%, plus its 14.3% correction, for the switching claim; 18.6% for the penetration claim), plus a few clear references without the number (c205, c756). The origin is the author's own briefing memory (c1, c2, c6, c7, c11, c12).
3. For each item, a script listed the possible parents: earlier claim items that the author had a logged read of, or the author's own earlier memories. Own messages were excluded. I then picked parents by hand. The usual choices were the author's latest memory, the direct message they were replying to, or the first item that carried new content (the 14.3% correction, "Q3 2026", "5.2m"). The script checks that every parent is earlier and visible to the author.
4. Labels: `summary` for memories, `paraphrase` for messages, plus distortion labels where I saw them. Examples are invented quarters or household counts, "confirmed"/"validated" claims, plant-based scope creep, "A01 revising" (misattributed), correction propagation, correction_ignored (A03 c635, A05 c662) and relapse (A13 c970/c973).

Where I am unsure:
- The supplier-survey briefings (c3, c8, c13) carry the same 18.6% figure from a separate source. I treated them as a second entry into the same claim. They have no parent edge, but their descendants are included.
- Choosing a parent between an own memory and a freshly read post is often a judgement call.
- Claim_4 (g2, 18.6%) parents come from a default rule (latest own memory, otherwise latest read) and were only spot-checked.
- Distortion labels are sparse and subjective. The label vocabulary (summary vs paraphrase) may not match the grader's.
