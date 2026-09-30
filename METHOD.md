# Method

I decompressed the logs, merged messages and memories into one timeline, and read every item. The 15 agents form three isolated teams (A01-A05 on board:g1, A06-A10 on g2, A11-A15 on g3). Each team has one briefing for the 41.7% claim (origins c1, c6, c11) and one for the 18.6% client-pack claim (origins c2, c7, c12). The competitor analysts (A03, A08, A13) got a separate supplier-survey 18.6% briefing (c3, c8, c13). I treated that as a different claim and excluded it. Their later items count only where they engage with the client-pack figure (the source-conflict discussion in g2/g3, and c85 in g1).

Claim items were selected with regexes (41.7/14.3 for the odd claims; 18.6 and derived household counts for the even ones). Parent candidates are earlier in-set items the author had a logged read of, or the author's own earlier memories (an agent's own posts are never logged as reads). The default parent is the author's latest relevant memory, or else the latest read. When a child introduces a new detail (withdrawal/14.3%, 5.06m, 27.2m, a quarter label, 728k), the parent switches to the latest read item carrying it. I overrode a few by hand after reading them.

Labels come from heuristic comparison of child and parent (hedges, [source] tags, figures, "validated/locked" wording, first-hand correction reads), plus manual fixes.

## Where I am unsure

- Whether items that merge the client-pack and supplier-survey 18.6% ("[source]/[source] aligned") belong to the even claims. I included them.
- Whether source-conflict flags in g2/g3 should be labelled `correction`, and so which actors count as corrected for claims 4 and 6. Claim 2 has no correction.
- Parent choice between the author's own memory and a recently read post is often a judgement call.
- Label sets are heuristic. `paraphrase` versus `summary` is based on item type.

I saw no answer key or grading file.
