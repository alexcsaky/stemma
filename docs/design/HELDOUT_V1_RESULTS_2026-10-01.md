# Held-out v1: frozen baseline (1 Oct 2026)

**Headline.** On swarms built with designs Stemma was never tuned on, rules-only Stemma (`main` at `c0403b0`) scores lenient edge F1 **0.61 with a read log and 0.18 without one**, strict F1 0.20 and 0.09. On the development packs the same code scored lenient F1 about 0.85 (masked) to 0.91 (names visible). The drop comes almost entirely from recall: what Stemma links is nearly always plausible (lenient precision 0.996), but it finds 44% of the key's mentions, and for two of the 13 claims (statements with no figure and no proper name) it finds nothing at all.

Protocol: `docs/design/VALIDATION_PROTOCOL.md`. The data, keys, generator and Stemma's answers are on the orphan branch `heldout/v1` only; this note gives aggregates and condition names, not claim wording.

## What was scored

| Swarm | Design not used before | Agents (models) | Rounds | Items (messages, notes) | Claims |
| --- | --- | --- | --- | --- | --- |
| s1-para | paraphrase: agents reword and refer back without repeating figures | 12 (8 Haiku 4.5, 4 Sonnet 5.5) | 6 | 180, 86 | 4 numeric, incl. one planted from two independent sources, two corrections, one same-figure decoy |
| s2-nonum | claims without numbers: names, actions, "X was verified" | 12 (8 Haiku 4.5, 4 Sonnet 5.5) | 6 | 188, 85 | 4 statements, incl. one from two sources, one withdrawn verification, one same-name decoy |
| s3-m20 | 20 agents, Sonnet-majority mix | 20 (14 Sonnet 5.5, 6 Haiku 4.5) | 5 | 251, 121 | 5 mixed, incl. one from two sources, one withdrawn confirmation, one same-figure decoy |

Each swarm was scored twice: with its read log, and with `reads.jsonl` removed (exposure must be inferred). New scenarios throughout (rail outage review, housing system go-live, flood-defence bid), none of them the development snack-market brief. Paraphrase took hold: 11 of 212 message mentions in s1 that the agents reported carry the original figure.

Stemma: `python -m stemma.fairtest.answer <pack>` defaults, rules only, no LLM calls, no STEMMA_* variables; this branch changes no file under `stemma/`. Scored once with `python scripts/heldout_score.py <heldout>/v1 --run` after the keys were committed (`heldout/v1` commit `da59c2a`); answers and scores committed as `0c5b08a`.

## Results

| Swarm | Read log | Strict P / R / F1 | Lenient P / R / F1 | Origin | Decoys merged | Mention P / R (R: stated; refers only) | Independent sources agree (1 origin; 2 origins) | Reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | no | 0.388 / 0.074 / **0.125** | 0.647 / 0.124 / **0.208** | 4/4 | 0/15 | 1.00 / 0.20 (0.31; 0.09) | 74/76; 4/9 | 0.17 |
| s1-para | yes | 0.350 / 0.063 / **0.107** | 0.988 / 0.178 / **0.302** | 4/4 | 0/15 | 1.00 / 0.19 (0.30; 0.08) | 72/73; 4/7 | 0.08 |
| s2-nonum | no | 0.078 / 0.024 / **0.037** | 0.300 / 0.093 / **0.142** | 1/4 | 1/1 | 0.99 / 0.31 (0.33; 0.16) | 148/180; none | 0.75 |
| s2-nonum | yes | 0.317 / 0.111 / **0.164** | 0.990 / 0.345 / **0.512** | 2/4 | 0/1 | 1.00 / 0.35 (0.37; 0.19) | 196/202; none | 0.75 |
| s3-m20 | no | 0.122 / 0.078 / **0.095** | 0.233 / 0.149 / **0.182** | 4/5 | 0/1 | 1.00 / 0.63 (0.65; 0.54) | 544/557; none | 1.00 |
| s3-m20 | yes | 0.317 / 0.202 / **0.247** | 1.000 / 0.638 / **0.779** | 4/5 | 0/1 | 1.00 / 0.64 (0.65; 0.54) | 554/558; none | 1.00 |
| **all** | no | 0.140 / 0.061 / **0.085** | 0.291 / 0.126 / **0.176** | 9/13 | 1/17 | 1.00 / 0.43 (0.49; 0.21) | 766/813; 4/9 | 0.52 |
| **all** | yes | 0.320 / 0.142 / **0.196** | 0.996 / 0.441 / **0.611** | 10/13 | 0/17 | 1.00 / 0.44 (0.51; 0.21) | 822/833; 4/7 | 0.48 |

Micro-averaged over claims. "none": Stemma linked no mention of the two-origin claim, so there was nothing to compare.

Labels (edges whose child both have; correction_ignored counted as relapse; "planted" = written by the generator, so true by construction):

| Label | Key count (reads / no reads) | Stemma count | Precision | Recall | Planted found |
|---|---|---|---|---|---|
| correction | 13 / 11 | 138 / 140 | 0.07 / 0.07 | 0.77 / 0.91 | none planted on an edge |
| relapse | 37 / 34 | 12 / 16 | 0.00 / 0.00 | 0.00 / 0.00 | none planted |
| hedge_dropped | 16 / 16 | 55 / 59 | 0.02 / 0.03 | 0.06 / 0.12 | 1 of 3 (both) |
| number_drift | 23 / 23 | 2 / 1 | 0.00 / 0.00 | 0.00 / 0.00 | 0 of 2 (both) |
| source_dropped | 49 / 48 | 27 / 23 | 0.07 / 0.17 | 0.04 / 0.08 | 2 of 3 / 1 of 3 |
| detail_invented | 1 / 1 | 64 / 32 | 0.02 / 0.03 | 1.00 / 1.00 | 1 of 1 (both) |

Strict and lenient recall by how the key got the edge (read log present): agents' self-reported parents 0.126 / 0.461 (1,639 edges); the generator's fallback 0.136 / 0.301 (103); the independent reader's extra mentions 0.279 / 0.299 (147); planted 0.778 / 0.778 (9). Without the read log: 0.064 / 0.134, 0.010 / 0.097, 0.020 / 0.027, 0.667 / 0.667.

## Reading

1. **Recall is the problem, precision is not.** With a read log, 99.6% of Stemma's links have an acceptable parent and every item it links is a key mention. But it finds 44% of mentions, 21% of those that only refer to the claim.
2. **Claims with nothing distinctive are invisible.** Two statements with no figure and no proper name (a "switched off" action and a "survey completed" status, both the two-origin claims of s2 and s3) got zero links and wrong origins. A cause statement with no name got 2 links out of 196 key mentions. Seeds from a description need a number or a coined or proper name; without one Stemma has nothing to match. This is the biggest single gap, and it hides the independent-source test for those claims.
3. **Paraphrase hurts badly.** s1 lenient F1 0.30 with reads; recall 0.18. Stemma finds the notes, which keep figures, and few of the reworded posts.
4. **Without a read log Stemma's parents are mostly wrong.** Lenient precision falls from 0.996 to 0.291. Channel-and-timing exposure is far too permissive on a shared board.
5. **Strengths that held up**: origins 10/13 with reads (all three misses are statements with no figure and no name), decoys almost never merged (0/17 with reads, 1/17 without), independent-source counts agree with the key on 99% of one-origin mentions found.
6. **Labels: no evidence they work here.** Stemma over-labels corrections (138 against 13) and `detail_invented` (64 against 1), and finds no key relapse or drift. Part of this is key noise (below), but the precision is low on every label, including against planted labels.
7. **Correction reach** is off by 0.5 on average: for the withdrawn statement claims Stemma reported no corrected actors.

## What is weak about these numbers

- **The key is partly model-made.** Mentions are the union of the agents' self-reports and an independent Sonnet reader: 1,645 found by both, 97 by self-report only, 151 by the reader only (true lineage, all swarms). In s1 (paraphrase) the reader alone added 59 of 451, and many "refers" mentions there are vague ("once the vendor confirms scope..."). A stricter key would raise Stemma's recall; the "stated" mention recall (0.51) is the less contestable number.
- **Strict parents are weakly defined.** 86% of key parents are what the writing agent said it used, which a model may report loosely; the rest come from a "most recent seen" rule close to Stemma's own ranking. The lenient metric is the one to quote.
- **Key labels are noisy.** Stance and figure come from self-reports. A spot check of four `relapse` edges in s2 found three or four real; in s3, none of four (agents marked the corrected status as "asserts"). Reported figures were required to occur in the item, which removed half of s3's `number_drift` labels before scoring. Label precision and recall here are indicative only.
- **Fact tags shown to agents** told them the decoy was a different fact, which probably reduced natural conflation; decoys rarely spread (17 decoy mentions in total), so the decoy result says little.
- **Small**: 3 swarms, 13 claims, one seed each, one scoring run (Stemma is deterministic, so repeats would not change it).

## Cost

LLM calls, all through `claude -p` with thinking off and cached: 286 in total, notional $5.68 on the plan (not API spend).
- Agent turns: 244 (s1 and s2: 48 Haiku 4.5 + 24 Sonnet 5.5 each; s3: 30 Haiku 4.5 + 70 Sonnet 5.5).
- Independent reader: 36 Sonnet 5.5 calls (25 items per call).
- Discarded: 4 Sonnet calls for a first sample audit (replaced by the full reader) and 2 to 3 prompt test calls.
Scoring Stemma: no LLM calls, 12 seconds for all six packs.

## Next

Per the protocol, fixes are developed on fresh development swarms with these designs (new scenarios and seeds), never on `heldout/v1`, and the repaired version is scored once more against this baseline. The obvious candidates: mention finding for claims without numbers or names (description-to-statement matching, perhaps the existing LLM judge in `--expand`), recall on paraphrase, and exposure inference without reads.
