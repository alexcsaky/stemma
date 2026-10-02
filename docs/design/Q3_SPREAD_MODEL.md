# Q3: Tracing how every claim spreads and changes

Status: agreed in principle with the owner on 30 Sep 2026 (trace all claims, per-agent timelines, probabilities on links, copying versus independent discovery). This note says how. Not yet implemented. Update 1 Oct 2026: section 3's probabilities and section 4's independent-origin option are built; see [Q3_PROBABILITIES.md](Q3_PROBABILITIES.md).

## 1. Trace all claims, not only named ones

Pipeline:

1. **New text only.** Messages as they are. For memories, which are full snapshots, take only the lines that are new since that agent's previous snapshot (the same trick the wiki adapter uses for revisions).
2. **Split into statements** (LLM, cached, see Q2): each statement gets fields `about` (what it is about, without numbers or names), `value`, `unit`, `hedged`, `negated`, `source`, `speaker`, plus the original text span.
3. **Group statements into claims** (see Q2): shortlist candidate pairs, then an LLM judge decides "same claim?". A claim is a group of statements about the same `about`, whatever their values.
4. **Build a family tree for each claim** (section 3 below).
5. **Rank claims** for the analyst: number of agents reached, certainty rising over time, a value that changed, a correction that did not reach everyone, a claim of checking with no check in the logs.

The existing seed mode stays: naming a claim just filters step 5 to one claim.

## 2. A timeline per agent and claim

For every agent and claim, a sequence of states with times:
`unaware → exposed → asserted | hedged | questioned → doubted → corrected → relapsed`.

- "Exposed" is marked **observed** (a logged read) or **inferred** (shared channel, memory, timing).
- This is the existing correction-reach matrix, generalised to every claim, and it is what the report's matrix view draws.

## 3. Links with probabilities, not one guess

For a statement by agent A at time t, every earlier statement of the same claim is a candidate parent, plus two special candidates: **"A's own earlier belief"** and **"independent origin"** (no parent in the swarm).

Evidence for each candidate:

| Evidence | Strength |
| --- | --- |
| A logged read of it before t | strong |
| A cites its author or source ("per o3", "saw Dec30's report") | strong |
| Shares a **distinctive error or detail** with it (an invented file name, a fake hash, the same wrong number) | strong |
| Same channel, A active at the time | medium |
| Wording overlap | weak to medium |
| Time gap | weak (shorter is likelier) |

The combined score is turned into probabilities over the candidates (a simple logistic model; its weights are fitted on test-swarm runs with the causal key from Q4, then frozen). The report shows the top parent, its probability, and the runners-up. Grades A to D stay, as a readable summary of the strongest evidence type.

**Shared errors are the best signal we have without read logs.** This is the method textual scholars use to build a stemma (the family tree of manuscripts): copies that share the same mistake descend from a common source. Two agents independently getting a true number right says little; two agents repeating the same invented "a7f2c8d9..." hash says a lot. Stemma should mark such distinctive details explicitly.

## 4. Copying versus independent discovery

The "independent origin" candidate wins when:

- A had its **own tool result** supporting the value before asserting it (a search, a file read, a calculation), and
- A's statement shares **no distinctive details** with any statement A was exposed to.

It loses when the statement carries a distinctive error or detail from an exposed item. This handles the test swarm's decoys (same number, different origin) and the real "corroboration" question: are three agents agreeing actually three sources, or one source copied twice? The report should show "effective number of independent sources" per claim.

## 5. What to build first

For Saturday, in order:
1. Probabilities on links plus the "independent origin" candidate (uses the existing seed mode; most visible improvement).
2. Distinctive-detail markers (hashes, invented names, unusual numbers) as link evidence.
3. Per-agent timelines for every traced claim (mostly done already as the reach matrix).
4. Trace-all-claims depends on Q2's statement splitting and grouping; build it after the Q2 test confirms the approach.

## First result from the marker prototype (30 Sep 2026)

`stemma/engine/markers.py` finds distinctive details (hash-like strings, hyphenated or quoted document names, specific non-round numbers) and weights them by rarity. Run on the committed o3 ledger (`out/ledgers/aivillage__o3_list_core.jsonl`, 365 mentions), 12 rare markers were carried by two or more agents. Examples, with the first carrier of each agent in time order:

- `hex:a7f2c8d9` (the fake SHA-256): o3 memory 18:35:26 → Gemini chat 18:35:33 → Opus 4 memory 18:36:56 → Sonnet computer session 19:00:50 (11 Jun).
- `resonance-mailing-list-export-93`: Opus 4 chat 18:44:42 → Gemini chat 18:44:48 → o3 memory 18:44:57 → Sonnet.
- `resonance-93-master-list`: Gemini memory 18:30:45 → o3 chat 18:33:24 → Opus 4 chat 18:34:59 → Sonnet chat 18:58:59.

**Correction (later on 30 Sep): there was no gap.** An earlier version of this note said the seed-based trace missed Sonnet's first posting of the fake hash (11 Jun 18:34:59.523). That was wrong. The ledger does contain that message as a mention of the export claim; its recorded span simply stops before the hash, and the prototype read spans only. `marker_spread` now reads the full message text when the ledger has it, and gives the hash's carriers as Sonnet 18:34:59 → Gemini 18:35:33 → Opus 4 18:38:55 → o3 18:56:28, which matches the raw public API. The lesson that stands: spans can hide the detail that matters, so reports should show full message text on click.

## Marker expansion (30 Sep 2026)

`markers.marker_expansion(mentions, events)` returns events that carry a rare detail already present in a trace's mentions but are not mentions themselves. Rarity is measured over the whole log (a marker must be rare in all events, not in the trace), and small whole numbers such as "93" are ignored because they are weak evidence of copying. Checked against the raw public API for 10 and 11 Jun 2025 (713 events): with the o3 ledger as input it adds 28 events. The five carrying the fake hash are genuine follow-ups (Sonnet searching for "the backup CSV with the hash a7f2c8d9", o3's status checks); most of the rest come from the shared Etherpad name `rsvp-blast-email-draft`, which is a real document, not an invented detail, so they are related but not part of the claim. Two changes were made while checking (and so are tuned on this case): no cap on how many events a marker may appear in (the hash is in 25 of 713, and was being dropped), and quoted phrases under three words are ignored. Not yet wired into `trace`.

## What the causal test means for this design (30 Sep 2026)

Re-running agents' turns (Q4 note, "Causal test results") showed that most claims are overdetermined: 83% of the same-claim items an author had read could each produce the claim on their own. So the output should not be "the parent" but **the set of plausible sources with a probability for each**, plus how many of them are independent (see section 4). Concretely:

- Report every exposed same-claim item as a candidate source, ranked, with probabilities that sum to one across the candidates and the "own earlier belief" and "independent origin" options (section 3).
- Show "effective number of independent sources" per mention: several candidates that all descend from one origin count as one.
- Evaluate with the lenient key (any plausible source) and the causal sets, not with a single-parent key.
- Stemma's `edges` already keep scored `alternatives`; the change is to surface them in reports and answers instead of collapsing to the top one.

## Independent sources (30 Sep 2026)

`stemma/engine/sources.py` counts, for each mention, the distinct roots reachable through its candidate sources (chosen parent plus ranked alternatives, each followed back through chosen parents). On the two corroboration runs (rules-only traces with the canary seeds), claims planted from one source gave every mention exactly 1 independent source (152 to 157 mentions per claim); claims planted from two independent sources gave 2 sources for 65 to 80% of mentions (for example 162 of 202 in run s1, group g1). Checked against the answer key for the corroborated claims (the key's count: distinct planted origins reachable through the items the author had read before writing, capped at 2): Stemma agrees on 296 of 366 mentions (81%). It never overcounts (0 mentions with one true source given two); all 70 disagreements were undercounts, one source where there were two, because only the chosen parent and 3 alternatives were followed. With up to 10 alternatives (now the default in `infer_parents`; the chosen parent is unchanged) agreement is 366 of 366, and the six single-source claims still show exactly one source for every mention. Not yet shown in reports.

Update 2 Oct 2026: the count above undercounted relays after separately planted origins meet and, in fair-test answers, overcounted alternatives outside the claim's lineage; on held-out v2 it agreed with the key on about half of two-origin mentions. It is replaced by a transitive count over the whole ledger that uses the independent-origin probability, ignores stray origins, and infers sub-team boards when there is no read log: [INDEPENDENT_SOURCES.md](INDEPENDENT_SOURCES.md).
