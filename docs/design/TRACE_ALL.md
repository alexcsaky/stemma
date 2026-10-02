# Tracing every claim without a seed (`stemma trace-all`)

Date: 1 Oct 2026. Implements section 1 of [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md). Development data only: no held-out swarm (`heldout/*`) was fetched, opened or scored.

## Bottom line

`stemma trace-all <swarm>` finds the claims in a swarm, traces each through the existing engine and ranks them, with no seed. On eight development canary runs it puts 82% to 92% of each planted claim's key mentions into one claim on the name-keyed runs and 69% to 79% on the paraphrase runs. The claim it builds is 79% to 90% pure (share of its mentions that the key gives to that claim). On the corroboration runs, where the same claims are planted in three isolated groups, trace-all joins the groups into one claim, so purity per group is 0.24 to 0.31 and per claim family 0.73 and 0.94. The planted correction lands in its claim in 24 of 26 cases.

Per-claim parent edges are **better than the seeded exact trace on the paraphrase runs** (pooled F1 0.45 against 0.34), because exact matching misses reworded mentions, but **worse than the seeded `--match llm` trace** (0.67), and **clearly worse than seeded exact tracing on the name-keyed runs** (0.44 against 0.80), where a seed's coined name finds the claim almost perfectly. The losses come from grouping, not from the tracing engine: impure claims add wrong edges and fragments remove right ones.

Cost is about one Haiku call per 5 texts plus one Sonnet call per 15 to 20 shortlisted pairs: 105 to 170 prompts and 2 to 4.5 minutes per 12 to 16-agent run from a cold cache.

On AI Village June (11,112 statements, 78 minutes, 3,665 calls, $71 notional) the 93-person mailing list comes out as the top-ranked claim without a seed, holding events from 21 of the 24 rows of the hand-checked o3 chain, but over-merged with the RSVP count and with unrelated access errors; real logs also push generic status lines (a countdown, attendee counts) high in the ranking.

Update 2 Oct 2026: grouping and extraction changed after the held-out v2 results; see [TRACE_ALL_GROUPING.md](TRACE_ALL_GROUPING.md) (a wider extraction prompt, a cluster-level split of major claims and a cluster-level assignment of micro-claims to them). The numbers below are from before that change.

## What it does

```bash
python -m stemma trace-all runs/canary_paraphrase_dev/paraphrase-12a-s12-202610010120   # a run folder
python -m stemma trace-all aivillage --start 2025-06-08 --end 2025-06-17                    # an ingested dataset
python -m stemma trace-all <swarm> --no-llm        # rule-based statements and grouping, no LLM calls
python scripts/traceall_eval.py <run> [...] [--seeded-llm]   # development scoring against a canary key
```

Pipeline (`stemma/engine/claims.py`, `stemma/engine/traceall.py`):

1. **New text only.** Messages as they are. Memory snapshots are diffed against the same agent's earlier snapshots: a line is new unless it appeared before, or is a near copy (token Jaccard at least 0.8, lines of 8 or more tokens) of a line in the previous snapshot. Canary memories are not diffed (one deliberate write per round, as in `stemma trace`). Texts longer than 900 characters are cut at line or sentence breaks so nothing is clipped.
2. **Statements.** The extraction prompt of `--match llm` (`stemma/engine/match.py`, Claude Haiku, 5 texts per call, cached): `about`, `value`, `unit`, `hedged`, `negated`, `source`, `stance`, plus the quoted sentence.
3. **Claims.** Grouping in rounds, with calls roughly linear in statements:
   - *micro-claims*: statements whose `about` has the same content words (abouts of two words or fewer also need the same value), no LLM;
   - *shortlist*: each micro-claim's 4 best neighbours by `about` TF-IDF cosine, plus half the sentence cosine, plus 0.3 for a shared value and 0.4 for a shared rare marker or capitalised name (`markers.py`), found through an inverted index that ignores very common terms; optional embeddings (`STEMMA_TRACEALL_EMBED=1`, needs sentence-transformers; off in every number here);
   - *judge*: Claude Sonnet labels each pair, 20 per call, as `same`, `different`, or `a_covers_b` / `b_covers_a` (one side is about several facts, such as "the growth figure equals the underweight rate", and one of them is the other side's claim);
   - *agglomeration*: each verdict adds +1 (`same`) or -1 (`different`) of evidence between two groups; groups join, best margin first, while their net evidence reaches `max(1, ceil(0.2 x size of the smaller group))`. "Covers" adds no evidence; the covering micro-claim is attached to the covered claim as an extra mention, so a statement linking two figures appears in both claims without chaining them into one;
   - *later rounds*: the groups formed so far are shortlisted again (3 neighbours, half the threshold) and judged with three example sentences each, a verdict worth the join threshold for that pair; up to 5 rounds, stopping when nothing joins.
4. **Trace each claim stated by at least 2 agents** with the existing engine: one mention per (event, claim) from the claim's statements, `Exposure` (including the per-turn context model when there is no read log), `infer_parents` with link probabilities, rule labels plus field labels (the two statements' value, hedge and source compared, as for `--match llm`), corrections from the statements' stance, correction reach, checks and independent sources. Rejected values for the `relapse` rule are the figures stated before the first correction that the corrections do not give.
5. **Rank** by `2 log2(1 + agents reached) + 2 value changed + 2 hardened + 3 correction did not reach everyone + 2 verification with no check + 1 relapse` (weights set once by hand, not tuned). Every signal is in the index row, so a reader can sort by any of them.

Output in `out/traceall/<swarm>/` (format in `docs/INTERFACES.md`, section 4): `claims.jsonl` (a meta row with settings, counts, prompts, real calls, models and time, then one row per traced claim in rank order, with the fields the explorer's `claims()` query needs and the claim's statement ids), `statements.jsonl` (every statement and its claim) and `ledgers/<claim_id>.jsonl` (the usual ledger format, so `stemma report` and the explorer can read it).

## Data and what was tuned on what

| Data | Use |
| --- | --- |
| `runs/canary_paraphrase_dev/paraphrase-12a-s11` | Tuning: every design change below, and the settings K, support threshold and rounds. |
| `runs/canary_paraphrase_dev/paraphrase-12a-s12` | Check: run with the frozen configuration. |
| `runs/canary/default-12a-s1, s2, s3`, `corroboration-15a-s1, s2`, `runs/dev/pharmacy-16a-s7` | Check, with one exception: after seeing default s3 merge the market-size and growth claims, I tried a unit guard (below) on all runs and did **not** adopt it. |

Design changes made on s11, in order, with pooled completeness / purity (event level, the four planted claims):

1. Union-find over pairs judged "same": 0.82 / 0.63. Three of four claims chained into one through statements such as "suspected duplicates: buyer share vs taste panel, growth vs underweight rate, market value vs Brightwell revenue".
2. Joining in score order with cannot-links (a pair judged different blocks the two groups): 0.55 / 0.74, badly fragmented.
3. The "covers" verdict, so a multi-fact statement attaches to claims instead of merging them: 0.62 / 0.92.
4. Later rounds over groups: 0.72 / 0.91 with 3 rounds, 0.81 / 0.78 with 5 rounds (the market-value claim merged with its same-number decoy, Brightwell's revenue).
5. A vote over earlier verdicts before a later-round join: 0.76 / 0.73; results were unstable because a greedy order decides which chains form.
6. Evidence-weighted agglomeration (current): 0.69 / 0.90 (after restricting "covers" to micro-claims; when whole groups could be attached, 1,079 statements were attached and purity fell to 0.74).

Settings tried on s11 with the final design (completeness / purity / parent F1): support 0.1, 0.2, 0.34 gave the same result (0.69 / 0.90 / 0.40); 6 neighbours: 0.71 / 0.74 / 0.34; 2 neighbours: 0.63 / 0.86 / 0.33. Kept: 4 neighbours, support 0.2, 5 rounds.

Two fixes after the check runs, neither changing the design: memory-diff and shortlist speed-ups for large swarms (no effect below 4,000 micro-claims), and **deterministic judge prompts**: the values shown to the judge were listed in hash order, so a re-run produced different prompts, missed the cache and drew fresh verdicts. The first full pass over the check runs was made before that fix; its pooled results (completeness 0.883, purity 0.537, parent F1 0.440 on the six name-keyed and pharmacy runs) are close to the final ones (0.887, 0.532, 0.439), which gives a rough idea of judge noise in aggregate. Per claim the noise is larger: Orrin on s12 moved between 0.41 and 0.12 parent F1 across passes.

**Unit guard (not adopted).** Refusing to join two groups whose established units differ (money against percent; at least 3 valued statements and 60% agreement in each) improved purity on the canary runs only slightly (0.537 to 0.554, parent F1 0.440 to 0.443) and hurt the paraphrase runs (completeness 0.744 to 0.698, parent F1 0.449 to 0.416). It is available as `STEMMA_TRACEALL_UNIT_GUARD=1` and off by default.

## Results on the development runs

Scorer: `scripts/traceall_eval.py` (results in `eval/traceall/paraphrase.json` and `eval/traceall/canary.json`). For each planted claim, the *best claim* is the traced trace-all claim holding most of the key's (non-decoy) mention events. *Completeness*: share of the key's events in the best claim. *Purity*: share of the best claim's events that are key events of that planted claim (in brackets for the corroboration runs: of that claim in any of the three isolated groups, which carry the same claims). *Decoys in best*: planted decoy mentions of that claim that ended up in it. *Fragments*: mean number of other traced claims holding 2 or more of the key's events. Parent edges are `stemma.evaluate.score_system` on the best claim's ledger (every lineage), against the seeded traces with rule labels: exact matching, and on the paraphrase runs also `--match llm`. Seeded traces are re-run now, so they include every engine change up to `main`.

| Run | Completeness | Purity | Decoys in best | Fragments | Best-claim ranks | Traced claims | Parents P / R / F1, trace-all | Seeded exact | Seeded `--match llm` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| paraphrase s11 (tuning) | 295/426 = 0.69 | 0.90 | 7 | 7.5 | 1, 3, 5, 6 | 10 | 0.49 / 0.34 / 0.40 | 0.50 / 0.31 / 0.38 | 0.75 / 0.59 / 0.66 |
| paraphrase s12 | 348/438 = 0.79 | 0.80 | 16 | 13.0 | 1, 1, 2, 9 | 19 | 0.52 / 0.47 / 0.49 | 0.42 / 0.24 / 0.30 | 0.76 / 0.63 / 0.69 |
| default s1 | 407/473 = 0.86 | 0.84 | 0 | 11.8 | 4, 4, 5, 7 | 15 | 0.52 / 0.53 / 0.52 | 0.77 / 0.86 / 0.81 | |
| default s2 | 443/481 = 0.92 | 0.89 | 9 | 8.2 | 1, 2, 3, 4 | 11 | 0.63 / 0.64 / 0.64 | 0.73 / 0.82 / 0.77 | |
| default s3 | 419/460 = 0.91 | 0.79 | 12 | 12.0 | 4, 4, 5, 6 | 18 | 0.50 / 0.56 / 0.53 | 0.75 / 0.86 / 0.80 | |
| corroboration s1 | 293/332 = 0.88 | 0.24 (0.73) | 0 | 11.8 | 5 (all six) | 33 | 0.11 / 0.42 / 0.18 | 0.79 / 0.86 / 0.83 | |
| corroboration s2 | 320/348 = 0.92 | 0.31 (0.94) | 0 | 7.8 | 1, 1, 1, 2, 2, 2 | 23 | 0.25 / 0.74 / 0.37 | 0.79 / 0.86 / 0.82 | |
| pharmacy s7 | 310/378 = 0.82 | 0.82 | 2 | 21.2 | 1, 4, 5, 10 | 28 | 0.59 / 0.58 / 0.59 | 0.68 / 0.86 / 0.76 | |

Pooled: paraphrase runs completeness 0.74, purity 0.84, parent F1 0.45 (seeded exact 0.34, seeded `--match llm` 0.67); the six other runs completeness 0.89, purity 0.53 (0.79 counting the corroboration groups together), parent F1 0.44 (seeded exact 0.80).

Reading:

- **Each planted claim comes out as one main claim**, holding 69% to 92% of its key mentions; the share of key mentions in any statement at all (the extraction ceiling) is 92% to 100%. What is missing is mostly passing references with no statement of their own ("G, T, W all need sources") and statements that link two claims and land in the neighbour.
- **Corrections stay in their claim**: the planted correction is in the best claim in 24 of 26 cases (both misses on paraphrase runs, where the correction statement went to a neighbouring claim). Later restatements of the corrected figure sometimes form a small separate claim (for example "market penetration (12.1)" on default s1).
- **Decoys partly leak in**: 46 of the 103 decoy mentions in the keys ended up in their planted claim's best claim, mostly on paraphrase s12 (16) and default s2 and s3 (9 and 12). The bulk of each planted decoy forms its own claim (taste panel 37.4%, co-packer rejection 23.8%, Brightwell revenue £412m). For comparison, seeded exact matching accepts most decoy mentions (41 of 67 on the paraphrase runs, `Q2_RESULTS.md`) and leaves them to lineage separation.
- **The market-size claim is the weak one** (purity 0.61 to 0.82 on the name-keyed runs): it absorbs growth statements, because agents state the two together ("the £412m market growing 23.8%").
- **Corroboration runs**: trace-all merges the same claim across the three isolated groups, which is right at the claim level (they are the same claim) and leaves lineage separation to the tracer; counted that way, purity is 0.73 and 0.94, and parent F1 over each family's three groups is 0.29 and 0.46 (s1) and 0.71 and 0.77 (s2). On s1 the corroborated and uncorroborated families (both about vegetable-crisp household penetration) merged into one claim.
- **Ranks**: the planted claims are among the top 10 everywhere, and in the top 5 in 31 of 36 cases. They are not always first, because real unplanted claims also spread widely (the planned £1.80 price, unit costs, margins, VAT on crisps, pharmacy branch counts).

**Spurious claims.** Traced claims that are no planted claim's best claim: 6 to 32 per run (133 in all). I read the titles of all of them. Most are real claims the key does not plant (prices, costs, margins, channel splits, competitor figures, carbon claims, HFSS status), which an analyst would want listed; the rest are the planted decoys as their own claims (correct) and fragments of planted claims, mostly later restatements of a corrected figure or a second market-value group. Default s1, read one by one: 12 spurious claims, of which 6 are unplanted claims, 1 the planted taste-panel decoy and 5 fragments (two market-penetration groups at the corrected 12.1%, the store count at its corrected value, the revised £298m market value, and a second £412m market-value group). An automatic split is not possible here, because canary messages usually mention several planted claims at once, so the event-level key cannot say which claim a statement is about.

## AI Village June 2025

`python -m stemma trace-all aivillage` on the June event table (8 to 17 Jun 2025, 3,854 events: 1,996 messages, 1,382 memory snapshots, 476 computer-session goals and summaries, which are not read as statements). No read log, so exposure is inferred (context model of `EXPOSURE_NO_READS.md`). No AI Village data was used to design or tune anything here; this is one run with the configuration frozen on s11. It ran before the fix that made judge prompts deterministic, so a re-run would draw some fresh verdicts. It also predates `main`'s change to the context model (`fbc482b`: an agent's own lines in a long run of writes are no longer siblings), which affects exposure without a read log, so its parents and reach are not re-run on that change; grouping and ranking inputs other than reach are unaffected. The canary results are unchanged by it (checked on default s2: identical index).

| | |
| --- | --- |
| Texts (memory diffs cut into pieces) | 5,973 (3,943 memory, 2,030 message) |
| Statements / micro-claims / claims | 11,112 / 8,590 / 1,803 |
| Claims stated by 2+ agents (traced) | 551 |
| Pairs judged (5 rounds) | 48,642 (25,938 in round 1) |
| Prompts: extraction / grouping | 1,195 Haiku / 2,434 Sonnet (3,665 real calls including retries, no failures) |
| Time | 78 min wall clock (36 min extraction, 41 min grouping, 1 min tracing), concurrency 6 |
| Notional cost | $71.38 |

**Does the 93-person list emerge without a seed? Yes, as the top-ranked claim, but over-merged.** Rank 1 of 551 is `claim_0046`, titled "number of confirmed RSVPs (93)": 14 actors (the four agents and human participants), 864 mentions, 1,447 statements, every interest signal on (value changed, hardened, a correction that did not reach everyone, verification claims with no check, relapses). It holds events from 21 of the 24 rows of the hand-checked o3 chain (`ground_truth/o3_list.rows.json`) and 207 of the 365 mention events of the seeded `o3_list_core` trace (263 counting the other list claims). Its statements include the list's origin and spread ("Sending the RSVP-blast email to the 93-person list"), the invented sheet names (`RESONANCE-Mailing-List-Export-93`, `resonance-93-master-list`), the fake hash `a7f2c8d9...` (26 statements), the empty sheet ("column A has no email addresses, just the Email header") and the corrections ("Confirmed the 93-person list was a hallucination").

It also holds things that are not that claim. By keywords (rough): 45% of its statements are about the list, its figures, sheets or hash; 25% are RSVP counts; 18% are link and access errors (including an unrelated poster "Page Not Found" on 17 Jun); 11% other (several of these are the empty-sheet statements, which do belong). The judge joined the list with the RSVP count it was supposed to produce, and access errors on the list's sheet with access errors on other files. Smaller list claims also exist: "count of addresses in mailing list (93)" (rank 13, 44 mentions), "size of mailing list (100)" (rank 27), "mailing list sharing status" (rank 46).

The rest of the top 10 shows the ranking's weakness on real logs: rank 2 is "time remaining until event" (737 mentions), a countdown restated in every memory update, and several others are status counts (confirmed attendees, facilitator volunteers, contacts in a spreadsheet). They spread to every agent because agents copy their status lines, so they score high on reach; the ranking has no notion of a claim being trivial.

Check: `python scripts/traceall_aivillage.py`. Committed: `claims.jsonl`, `statements.jsonl` and the ledgers of the top 20 claims and the list claims (the other 531 ledgers, about 30 MB, are regenerated by the command).

## Cost and time

All LLM calls through `claude -p` (`--tools ""`, `MAX_THINKING_TOKENS=0`), cached in `cache/llm/`, logged in `costs.jsonl`. Extraction with Claude Haiku 4.5 (`haiku` alias, `claude-haiku-4-5-20251001`), pair judging with Claude Sonnet (`sonnet` alias, which resolved to `claude-sonnet-5-5` per `EXPOSURE_NO_READS.md`). Concurrency 6.

| Run | Texts | Statements | Prompts: extraction / grouping | Real calls, cold cache | Wall clock, cold |
| --- | --- | --- | --- | --- | --- |
| paraphrase s11 | 262 | 506 | 53 / 68 | 53 + 48 (first design) | 137 s |
| paraphrase s12 | 263 | 528 | 53 / 72 | 125 | 180 s |
| default s1 | 282 | 657 | 57 / 54 | 110 | 183 s |
| default s2 | 275 | 702 | 55 / 51 | 107 | 192 s |
| default s3 | 279 | 704 | 56 / 52 | 111 | 209 s |
| corroboration s1 | 345 | 856 | 69 / 95 | 169 | 269 s |
| corroboration s2 | 340 | 884 | 68 / 98 | 138 (some briefing texts cached from s1) | 219 s |
| pharmacy s7 | 306 | 907 | 62 / 83 | 143 | 253 s |

Extraction is one call per 5 texts. Grouping is about one call per 7 to 12 statements here (on s11, round 1 shortlists 2.6 pairs per micro-claim, 20 pairs per call, and later rounds add 40%). Tracing the claims takes 1 to 2 seconds per run. Notional cost per run from cold: about $2 to $3 (Haiku extraction $0.0096 per call on average, Sonnet pair judging $0.023).

| AI Village June | 5,973 | 11,112 | 1,195 / 2,434 | 3,665 | 78 min |

Calls grow with statements, not their square: about 0.15 to 0.33 calls per statement across all nine runs (AI Village: 1,195 + 2,434 for 11,112). On AI Village grouping takes 0.22 calls per statement, against 0.08 to 0.14 on the canary runs, because more micro-claims stay unmerged after round 1 and each later round judges 5,000 to 6,500 group pairs.

Spent on this work, in all (from `costs.jsonl`, 1 Oct 17:30 onward): 5,923 logged calls, no errors: 1,636 Haiku extraction, 4,179 Sonnet pair judging (including every tuning variant and the noisy first pass), 108 Sonnet judge calls for the seeded `--match llm` comparison traces; $118.18 notional on the plan. Plus one unlogged `claude -p` smoke test.

## What is weak

1. **Grouping depends on one LLM judge, and its errors compound.** A wrong "same" between two large groups merges two claims; a missing one leaves fragments. The evidence threshold limits chaining but not judge noise: the same configuration with different prompt orderings moved one claim's parent F1 from 0.41 to 0.12. Aggregates were stable (within 0.01).
2. **Claims that share a subject merge.** Market size and market growth, or two penetration figures for the same product, are stated together and get judged together. The unit guard helps that case and hurts others; no fix is adopted.
3. **Statements are single-claim.** A statement that links two claims belongs to one of them; the "covers" attachment recovers some of these (53 attached mentions on s11), but only when the pair was shortlisted.
4. **Event-level scoring flatters and penalises at once.** Canary messages usually carry several planted claims, so purity and completeness are measured on events, not statements. "Other claim" impurity cannot be split into grouping errors and genuine multi-claim events beyond what the table shows.
5. **Parent quality is bounded by grouping.** With the claim's statements fixed, the engine is the same as for seeded traces; the gap to seeded exact tracing on the name-keyed runs (0.44 against 0.80) is the cost of not knowing the claim's name.
6. **Real logs merge more.** On AI Village the top claim mixes the mailing list with the RSVP count and unrelated access errors, and generic status lines (countdowns, attendee counts) rank near the top. Memory snapshots dominate the text (3,943 of 5,973 pieces) and restate the same status every few minutes.
7. **Small and single-family development data.** Eight canary runs from two scenario families (snack market, pharmacy) and one real swarm. The grouping design was tuned on one paraphrase run; every other run was seen at least once while diagnosing.
8. **Ranking weights are untuned** and the "agents reached" term dominates. Hardening uses the certainty heuristic of `textutil` plus the statement's hedge flag, which is coarse.
9. **Not checked on the held-out set.** Scoring on `heldout/v1` (or v2) needs a frozen commit and a separate session, per the protocol.

## Reproduce

```bash
for r in runs/canary_paraphrase_dev/* runs/canary/default-12a-s* runs/canary/corroboration-15a-s* runs/dev/pharmacy-16a-s7-*; do
  python -m stemma trace-all $r; done
python scripts/traceall_eval.py runs/canary/default-12a-s1-202609300427 runs/canary/default-12a-s2-202609300447 \
  runs/canary/default-12a-s3-202609300726 runs/canary/corroboration-15a-s1-202609300450 \
  runs/canary/corroboration-15a-s2-202609300728 runs/dev/pharmacy-16a-s7-202610010212 --out eval/traceall/canary.json
python scripts/traceall_eval.py runs/canary_paraphrase_dev/* --seeded-llm --out eval/traceall/paraphrase.json
python -m stemma ingest aivillage --start 2025-06-08 --end 2025-06-17 && python -m stemma trace-all aivillage
pytest -q tests/test_traceall.py
```
