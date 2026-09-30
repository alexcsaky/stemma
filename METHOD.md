# Method

I merged `chat_messages` and `agent_memories` into one timeline (275 items) and read it in full. The origins are the four client-pack briefing memories: c5 (claim_1), c7 (claim_2), c9 (claim_3) and c11 (claim_4). A script listed, for each item and claim, the candidate parents: items on the same claim that the author had a logged read of before writing, plus the author's own earlier memories. I then chose each parent and its labels by hand. I followed these rules:

- When an item carries information the author first met in a read that round (a correction, a new source name, a retraction), the parent is that read.
- Otherwise the parent is the author's own latest memory on the claim.
- A script checked that every parent is earlier than its child and visible to the author.

I kept "different claims that share a number" apart. The staff taste-panel 37.4% (c2, c24, c26, c91) is not claim_1. Items that use "Kestamere", "Veltrane" or "Quillon" only as brand names for pricing (c746) are also left out. I treated the client-update memories c231, c390 and c391 as corrections, each parented to the item on that claim the author had most recently seen.

The actor lists are the authors of every claim item plus everyone with a logged read of one. The corrected actors are the authors and readers of correction-labelled items. A05 never saw the Orrin 8.2% correction, so A05 is not a corrected actor for claim_2.

## Where I am unsure

- **Parents:** choosing between the author's own memory and a same-round read is a judgement call, especially for plain repetitions.
- **Labels:** most edges are labelled "paraphrase". The split between certainty_raised and false_verification_claim, and between correction_ignored and relapse, is subjective. So are the calls on c334, c400, c442, c577 and c788.
- **Scope:** items that challenge a claim without correcting it (c111, c146) are labelled paraphrase.

I saw no answer key or grading file.
