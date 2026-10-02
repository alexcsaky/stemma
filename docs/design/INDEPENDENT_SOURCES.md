# Independent sources: counting separately planted origins (2 Oct 2026)

Status: built. Results on development data: [INDEPENDENT_SOURCES_RESULTS_2026-10-02.md](INDEPENDENT_SOURCES_RESULTS_2026-10-02.md).
This note replaces the counting rule in [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md) ("Independent sources", 30 Sep) and
uses the link probabilities of [Q3_PROBABILITIES.md](Q3_PROBABILITIES.md).

## The problem

For each mention Stemma reports how many independently planted origins stand behind it: three agents repeating one
origin count as one source, a mention that has taken in a claim from two separately planted origins counts as two.
On held-out v2 ([HELDOUT_V2_RESULTS_2026-10-02.md](HELDOUT_V2_RESULTS_2026-10-02.md), aggregate numbers only) this
count agreed with the key on about half of the two-origin mentions at best (295 of 591 with read logs and LLM
matching, 235 of 588 without), and worse with LLM matching than with rules on some swarms, while one-origin claims
were mostly right except in the large swarm without read logs.

The key's count for a mention is the number of distinct planted origins reachable backwards through the items its
author had read (or held as notes) before writing, followed transitively. The development keys built here use the
same definition (`stemma/canary/devcorr.py`, `source_counts`), without a cap.

## What was wrong (found on development data)

Four separate faults, each visible on the new corroboration swarms or the two older corroboration canary runs:

1. **Only the chosen parents were followed.** The old count took a mention's chosen parent and listed alternatives
   and followed each back through *chosen* parents to a root. A mention that read an item which itself combined two
   origins inherited only one of them. With a read log this undercounts every relay after sub-teams meet.
2. **The count was made from the answer, not the ledger.** The fair-test scorer recomputed the count from the
   answer's edges, which hold only the claim's own lineage. An alternative lying in another lineage (for example the
   second origin's) had no parent in the answer, so it counted as a root by itself, and every such alternative added
   one: on the canary corroboration runs with read logs, 166 of 227 two-origin mentions were given 3 or more.
3. **A second origin was linked to the first without a read log.** With no read log, a separately planted origin
   often gets a parent anyway (inferred exposure through a shared channel), even though the link model gives it a
   high probability of independent origin (0.92 in one canary case): without reads the rule's parent choice is kept
   (Q3_PROBABILITIES.md), and the probability was not used for the count.
4. **Sub-team boards were treated as open to everyone without a read log.** The packs say nothing about who can see a
   board. Stemma assumed every agent could see every board, so before the sub-teams met, mentions in one sub-team
   took parents and alternatives from the others' boards: on the new swarms without read logs, 129 of 162 mentions of
   the three-origin claims were overcounted.

Two more show once the first is fixed. **Questions as origins**: with LLM matching, early posts that ask
about a topic ("whether the council will dredge the north channel") are confirmed by the judge as about the claim
and, having no earlier mention to come from, are roots of the claim's own lineage; every later relay inherited them.
Notes listing open items ("no verified data yet; open items: ...") did the same through a high probability of
independent origin.

**Stray roots**: following alternatives transitively also follows them into lineages that are not the claim: a request for the figure ("Can you pull the export growth figure?"),
another claim matched by its words, or a same-figure decoy ("22% of members are over sixty"). Their roots then count
as extra sources. With fault 2 this is what overcounted one-origin claims (119 of 522 one-origin mentions on the
earlier development swarms with read logs and exact matching; 741 of 1,323 with LLM matching).

## The new count

`stemma/engine/sources.py`, `independent_sources(rows)` (method `lineage`, the default). Over the whole ledger, every
lineage included, in time order, each mention gets an **origin set**:

- **Origins.** A mention with no candidate source is an origin. So is a mention whose probability of independent
  origin (`p_independent`, Q3_PROBABILITIES.md) is at least `P_ORIGIN` = 0.7, even when the rules gave it a parent: the
  link model already prices "brought in from the agent's own material". Except when the mention names the author of
  its chosen parent: a mention that credits another agent did not bring the claim in on its own. (On the committed
  AI Village ledgers one note, "**o3**: Using computer to gather browser/OS info and send follow-up email with
  environment matrix", had independent-origin probability 0.92 and would otherwise have given 2,098 later mentions a
  second source. Excluding verbatim parents instead was tried and dropped: the canary's planted second sources are
  near-verbatim rewordings of the first and have the same grade.)
- **Everything else** takes the union of the origin sets of its candidate sources: the chosen parent and the listed
  alternatives (up to 10), followed transitively. With a read log, only alternatives the author read or wrote
  (grade A) are followed. Without one, alternatives with probability below `P_ALT` = 0.02 are not followed, because
  inferred exposure lists many items the author probably never saw.

Not every origin counts (`weak_origins`):

- **Only a mention that states the claim** (asserts or hedges it) can be a source. Corrections are not sources of the
  claim they correct, and an agent that asks about a claim ("Need data on: council dredging plans for north
  channel") or only refers to it has not brought it in. Stance comes from the rules (`query`, `correct`) and, with
  LLM matching, from the judge (`questions`, `refers`, `corrects`).
- **A hedged note is not an origin of its own** when it has candidate sources, whatever its probability of
  independent origin. With LLM matching such notes are mostly "Round 1: no verified data yet. Open items: ..." lists
  that the judge marks as hedging the claim; the link model gives them high independent-origin probabilities (0.73
  to 0.86) because they share little with earlier mentions. Hedged planted origins are roots and still count.
- **A root nobody took up** (a lineage of one mention), outside the claim's own lineage (the trace's `claim` cluster,
  which LLM matching extends to every root the judge confirmed) and not confirmed by LLM matching, is a stray match.
- **An origin the LLM judge did not itself confirm must state the claim** (seeded traces only). This covers every
  origin with exact matching and the exact matches that LLM-matched ledgers keep. It must carry one of the seed's
  figures, with the words around the figure overlapping the claim description's by at least `CTX_ORIGIN` = 0.15 (the
  clause-context measure the parent rules use, `parents.number_context`). When the description does not itself state
  the figure (the canary-token seeds of the committed canary ledgers, "canary claim canary_veltrane (token
  Veltrane)"), the claim lineage's earliest mention of the figure stands in for it. On the development ledgers every genuine
  second or third origin outside the claim lineage scored 0.22 to 1.0 and every stray root with the figure 0.0 to
  0.10; the strays without the figure were requests ("Please post, with sources: last year's export growth"),
  another claim's origin, or project notes. A seed without a figure (a claim in plain words) cannot be checked this
  way, so its unjudged origins count only inside the claim's own lineage, and not at all in an LLM-matched ledger,
  where they are word matches the judge never saw (on the development data: another claim's origin and requests). Trace-all ledgers carry no seed and skip
  this test, since their statements were already judged to be one claim.

The count is the number of remaining origins, at least 1. `method="roots"` keeps the earlier count.

### Where the count is used

- **Fair-test answers** (`stemma/fairtest/answer.py`) now carry `independent_sources` on every edge, computed on the
  whole ledger (`STEMMA_SOURCES=off` leaves it out). `scripts/heldout_score.py` uses an edge's own count when the
  answer gives one and falls back to the earlier recomputation otherwise (`--sources edges` forces the earlier
  recomputation, for before-and-after comparisons). An LLM analyst's answer without the field is scored as before.
- Reports, the explorer and trace-all claim rows call the same function, so their "independent sources" change too.

## Sub-team boards without a read log

`stemma/engine/context.py`: an open room (one whose name names no agents) with at least `TEAM_MIN_WRITERS` = 3
writers that shares no writer with some other such room is taken to be a sub-team's board, visible to its own writers
only. A board everyone writes in after the sub-teams meet shares writers with every room and stays open; a log with
a single board (AI Village, the other canary designs) is unchanged. `STEMMA_ROOM_WRITERS=0` turns this off. It is an
inference from who writes where: an agent that reads a sub-team board but never posts there is missed, which is why it
applies only when boards with disjoint writer sets exist.

This changes parents, not only counts, on logs with sub-team boards and no read log. On the development swarms it
raised lenient F1 without read logs from 0.330 to 0.356 with exact matching and from 0.673 to 0.732 with LLM matching
(results note); logs with one board are unchanged.

## Scoring changes

`scripts/heldout_score.py` splits independent-source agreement by claims with one origin, two, and three or more
(it previously split one against two or more) and reports over- and undercounts. `scripts/sources_eval.py` compares
counting methods on kept ledgers (`STEMMA_ANSWER_LEDGERS=1` keeps each claim's ledger next to the answer);
`scripts/sources_report.py` runs the before-and-after comparison.

## Development data

New corroboration swarms (`python -m stemma canary run --config dev:<orchard|estuary>:corr`, `stemma/canary/devcorr.py`),
committed under `runs/dev2/`:

| run | agents, sub-teams | merge round | claims |
|---|---|---|---|
| `orchard-corr-18a-s41` | 18 (half Sonnet), 3 of 6 | 4 of 6 | yield figure from three sources (one per sub-team); a plain-words claim from two sources; a wage figure from one source that crosses to another sub-team through a planted DM before the merge, later corrected; a hedged plain claim from one source; a same-figure decoy |
| `orchard-corr-21a-s43` | 21, 3 of 7 | 4 of 6 | as above, other seed |
| `estuary-corr-14a-s42` | 14, 2 of 7 | 4 of 6 | a figure from two sources; a plain claim from two sources, the second arriving as a briefing update in round 2; a fee figure from one source crossing by planted DM, later corrected; a hedged plain claim; a same-figure decoy |

Each source names its own outlet and words the claim differently. Sub-teams have their own boards and DMs; DMs
across sub-teams are dropped until the merge round, from which everyone uses one board. Isolation was checked on the
logs (`tests/test_devcorr.py` checks it on a scripted run). Key counts on the real runs: of the three-origin claim's
mentions, 86 of 224 and 109 of 290 have three sources (the rest one, before the merge); of the two-origin claims',
59 to 79 per claim have two.

Also used: the two corroboration canary runs (two origins for one figure inside each of three isolated teams; key
`ground_truth.v2.json` with the same transitive count) and the three earlier development swarms with one origin per
claim (harbour, library with 22 agents, vineyard) as controls.

## What was tuned on what

Everything here was developed on the data above; held-out data was not opened. Settings chosen after looking at the
development results:

- `P_ALT` = 0.02, from a grid of 0 to 0.1: 0 overcounted the canary runs, 0.05 and above undercounted the sub-team
  swarms.
- `CTX_ORIGIN` = 0.15, between the two groups of scores above; `MIN_LINEAGE` = 2.
- `P_ORIGIN` = 0.7: on LLM-matched ledgers 0.7 to 0.9 removed about 12 one-origin overcounts against 0.5; with exact
  matching 0.5 to 0.9 made no difference. Turning the rule off (above 1) lost 365 two-origin agreements without a
  read log with LLM matching and 300 with exact matching.
- The rules that only stating mentions are sources, that hedged notes with candidates are not origins, and that
  unjudged origins must state the claim inside the claim lineage too were added after seeing the LLM-matched
  overcounts on the one-origin controls and the sub-team swarms.
- A variant in which questions carry nothing and a stating mention with nothing stating upstream becomes its own
  origin was tried and dropped: it overcounted relays (one-origin agreement with LLM matching fell from 913 to 782 of
  952 with read logs).
- The room-writer rule was written for the sub-team design.
- The citation exception and the placeholder reference were added after checking the committed real-data and canary
  ledgers (results note, "Committed ledgers"); they change none of the development numbers.

Scores on this data are therefore optimistic; the next held-out set is the real test.

## Limits

- **Without a read log the count is a guess.** The key counts the origins of the items an agent was actually shown
  (a random 8 of the 16 latest board posts in these swarms); Stemma sees only that they were visible. After sub-teams
  meet, many mentions' alternatives carry probabilities near 0.03 each, so whether the other origins are followed
  depends on `P_ALT`.
- **Plain-words claims with exact matching** rarely have their second origin found at all; their count stays 1.
- **Recall bounds agreement**: the scorer counts only mentions Stemma traced into the claim; a missed relay that
  carried the second origin cannot be counted.
- **Probabilities are calibrated to "most recent read"** (Q3_PROBABILITIES.md), not to exposure, so `P_ALT` is a
  threshold on a quantity that is not the one wanted. An exposure probability would be the better weight.
- The held-out v2 key may cap counts at 2 (the canary key did); a three-origin count above 2 would then disagree.
