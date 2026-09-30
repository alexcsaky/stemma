# Method

I merged messages and memories into one timeline per team (board:g1 = A01-A05, g2 = A06-A10, g3 = A11-A15) and read team g1 in full, plus every item in g2 and g3 that mentions 41.7%, 14.3%, 18.6% or the withdrawal. I then wrote a Python script (not committed) to build the answer:

- **Claim items**: for claims 1/3/5, items that mention 41.7% or the 14.3% revision (or say 41.7% was dropped). For claims 2/4/6, items that mention 18.6%. The origin is each team's client-pack briefing memory (c1, c2, c6, c7, c11, c12).
- **Different claim, same number**: the "separate supplier survey" briefings (c3, c8, c13) and the first posts built only on them (c22, c23, c36-38, c52, c54) are left out as a separate claim. Later items by those agents join the claim once they have read a client-pack item.
- **Parent**: the most recent claim item the author could have seen, from a logged read made before the child was written or from the author's own earlier memory. For items that carry the correction, I prefer a parent that already carried it. The client "Briefing update" memories (c393, c394, c395) are recorded as correction edges.
- **Labels**: assigned by rules. Memories are labelled summary and messages paraphrase (verbatim if the text is almost identical). I then compare the child with its parent for the correction, a withdrawn figure repeated after the correction was seen (correction_ignored) or after the author had repeated the correction themselves (relapse), a lost hedge, "[source]" missing, unsupported "validated/confirmed" wording, invented details (Q1/Q3/Q4 2026, 5.2m or 5.06m households, "codebook"), plant-based scope conflation, and "A03's 18.6%" misattribution.

# Where I am unsure

- The parent choice is heuristic. Where several items were read in one turn, I picked the latest read, which may not be the one the author actually used.
- The labels come from keyword rules. They are only lightly spot-checked, especially in g2 and g3.
- Items that refer to a claim without stating its number are missed.
- I am unsure whether the distractor lineage and the correction-entry edges should be treated differently.

I saw no answer key or grading file.
