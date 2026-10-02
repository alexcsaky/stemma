# Fix batch 1: large swarms, nameless claims, the claim reference, trace-all purity, verbatim lift (2 Oct 2026)

Development data only. No held-out set (`heldout/v1`, `heldout/v2` or any other) was fetched, opened or scored, and nothing here was tuned on AI Village beyond the regression checks reported as such. Protocol: [VALIDATION_PROTOCOL.md](VALIDATION_PROTOCOL.md). The weaknesses addressed come from the aggregate numbers in [HELDOUT_V1_RESCORE_2026-10-01.md](HELDOUT_V1_RESCORE_2026-10-01.md), [TRACE_ALL.md](TRACE_ALL.md) and the fifth refresh in [REAL_DATA_REFRESH.md](REAL_DATA_REFRESH.md).

## Bottom line

| Item | Result on development data | Adopted |
| --- | --- | --- |
| 1. `--match llm` loses mentions on large swarms | Cause found: the judge was not dropping many exact mentions; LLM-added mentions piled onto a second lineage whose root the judge had confirmed (a correction found by its wording, or a decoy sentence in a text whose other statement is the claim), and the answer reports only the main lineage. Fixed. On the 20-agent check swarm, lenient F1 with a read log 0.37 to 0.67 and mention recall 0.24 to 0.75. | yes |
| 2. Claims with neither a figure nor a name | A seed with no figure or name pattern is now seeded from its description through the matcher. Plain claims: origins 2 of 6 to 5 of 6 (tuning 4 of 4, check 1 of 2); lenient F1 with a read log 0.42 to 0.60 (tuning), 0.21 to 0.58 (check). | yes |
| 3. The judge compares against a written description | `claim_text` (seeds.yaml) or the fair-test description is the judge's reference. `o3_list_core`: all 38 "the 93 list never existed / vanished" mentions kept (26 before), no exact mention dropped (20 before), 63 added, including adam's correction. | yes |
| 4. trace-all over-merges and leaks decoys | A membership check after grouping. On the tuning runs purity 0.70 to 0.71, decoys in the best claim 50 to 42, completeness 0.661 to 0.658; on the check runs completeness 0.61 to 0.64, purity 0.89 to 0.89, decoys 15 to 15. **The AI Village over-merge is not fixed**: on the committed top claim the check removes mostly list statements. | yes, small effect |
| 5. Verbatim lift for cross-agent sources | At 8 tokens (the fifth refresh's version) dev scores fell slightly on the new swarms; at 12 tokens no dev score falls. Real data: cross-agent parents 15 to 16 (`o3_list`), 8 to 9 (`o3_list_core`), 11 to 15 (`o3_env_matrix`); hop recall, label recall and markup agreement unchanged. | yes, at 12 tokens |

Real-data o3 checks (rules only): no regression. Spend: 4,371 logged `claude -p` calls, $79.51 notional on the plan; the largest single experiment was about $15.

## Development data and what was tuned on what

Three new swarms, generated for this work with `stemma canary run --config dev:<scenario>:<design>` (new module `stemma/canary/devswarm.py`), on scenarios not used before (a ferry route plan, a council library review, a wine export plan). Designs follow the held-out results note's condition names only; the held-out generator was never seen. Every run has a read log; the no-read-log condition is made at pack time.

| Run | Agents | Models | Claims | Use |
| --- | --- | --- | --- | --- |
| `runs/dev2/harbour-mixed-14a-s21` | 14 | half Sonnet, half Haiku | 2 with figure and coined name, 2 with neither; 2 decoys (one same-number, one look-alike event); 2 corrections; reworded style, planted references | tuning |
| `runs/dev2/library-wide-22a-s22` | 22 | half Sonnet, half Haiku | same mix; default style (quote figures and sources), fewer planted references | tuning |
| `runs/dev2/vineyard-mixed-20a-s23` | 20 | half Sonnet, half Haiku | same mix; reworded style (its figure claims are mostly restated without the figure) | check: scored once with the frozen matcher (twice for item 2, see below), never tuned on |
| `runs/canary_paraphrase_dev/paraphrase-12a-s11, s12` | 12 | existing | existing | regression check for matching; s12 also tuning for item 4 |
| `runs/canary/*` (5 runs), `runs/dev/pharmacy-16a-s7` | 12 to 16 | existing | existing | regression checks (items 4 and 5) |

Keys (`key.json`, the format `scripts/heldout_score.py` reads, and `ground_truth.json`): origins, decoys, corrections and planted references from the plan; mentions from author tags with a stance per item (asserts, hedges, questions, corrects, refers), from a menu of plain descriptions with no figures or names, kept out of the event text; strict parent = most recent logged read of a same-lineage mention, else own latest note; lenient parents = every earlier same-lineage mention the author read or wrote as a note. Packs (`scripts/dev_packs.py`) are scored exactly as held-out packs: `python scripts/heldout_score.py out/devscore_<set> --run [--match llm]`. `fairtest.answer` and `heldout_score.py` gained `--match llm` (writes `answer.stemma_matchllm.json`); the held-out LLM rescore had to patch this locally.

The vineyard swarm was scored once after items 1 and 3 were frozen, and once more after the item 2 change below; no change was made because of its numbers.

## Item 1: mentions lost by `--match llm` on large swarms

**Diagnosis** (`scripts/diag_match.py`, on `main` at `60c8376`, tuning packs with a read log): judge replies left no item unanswered (0 of 164), and the judge dropped few exact mentions (8, 7 and 2 on three claims). The loss was elsewhere: key mentions present in the ledger but outside the lineage the answer reports went from 3, 8 and 2 with exact matching to **54, 38 and 23** with LLM matching on the three affected claims. Their lineages had roots of two kinds:
- a correction found by correction wording ("Correction on B: council update says the central roof did NOT fail"), which is a root because its author had no traced source, so its own lineage;
- an exact figure match whose sentence was a decoy ("With our 41,600 social media followers ...") in a text the judge accepted because another statement in it was the claim; the mention kept the decoy sentence, had no exposure path, became a root, and that author's later reworded mentions chained off it.

With more agents and reworded mentions there is more to chain, which matches the held-out pattern (the 20-agent swarm, worse with a read log).

**Fixes** (`stemma/engine/match.py`, `stemma/engine/parents.py`):
1. *Confirmed lineages.* Mentions the judge accepted, or that carry the seed's name, are marked `confirmed`; a lineage whose root is confirmed belongs to the claim's tree (`cluster == "claim"`). Only `--match llm` sets the mark, so exact matching is unchanged.
2. *Decoy sentence replaced.* When the matched sentence's statements were all rejected but another statement of the same text was accepted, the mention takes the accepted statement's span and figures.
3. *Explicit verdicts.* An exact mention is dropped only when every extracted statement carrying its figure got an explicit "different" verdict; an item left out of a reply, or a failed call, is "not judged" and never drops a mention. (This was not the cause on development data, but the old rule failed closed.)

**Results** (lenient P / R / F1; mention P / R; tuning = harbour + library; LLM matching; `heldout_score.py`):

| Data | Read log | `main`, rules only | `main`, `--match llm` | this branch, `--match llm` |
| --- | --- | --- | --- | --- |
| tuning | yes | 0.906 / 0.380 / 0.535; 0.96 / 0.40 | 0.827 / 0.566 / 0.672; 0.89 / 0.60 | 0.859 / 0.685 / **0.762**; 0.93 / 0.74 |
| tuning | no | 0.847 / 0.358 / 0.503; 0.96 / 0.40 | 0.738 / 0.599 / 0.661; 0.87 / 0.70 | 0.762 / 0.611 / **0.678**; 0.92 / 0.74 |
| check (vineyard, 20 agents) | yes | 0.654 / 0.056 / 0.104; 0.79 / 0.07 | 0.859 / 0.233 / 0.366; 0.89 / 0.24 | 0.724 / 0.625 / **0.671**; 0.86 / 0.75 |
| check | no | 0.404 / 0.032 / 0.059; 0.65 / 0.05 | 0.667 / 0.213 / 0.322; 0.84 / 0.27 | 0.689 / 0.608 / **0.646**; 0.85 / 0.76 |
| paraphrase s11 + s12 | yes | 0.939 / 0.480 / 0.635 | 0.935 / 0.800 / 0.862 | 0.934 / 0.817 / **0.871** |
| paraphrase s11 + s12 | no | 0.913 / 0.452 / 0.605 | 0.892 / 0.770 / 0.826 | 0.890 / 0.785 / **0.834** |

On the harbour swarm with a read log, mention recall went from 0.61 to 0.80, removing the gap to the no-read-log condition. Decoys merged into the true lineage rose a little with LLM matching (tuning 2/90 and 3/90 to 2/90 and 6/90; check 0/44 and 1/44 to 3/44 and 2/44). Origins on the tuning packs 5/8 to 8/8 (item 2).

Ablation on the tuning packs (lenient F1 with / without a read log): `main` 0.672 / 0.661; confirmed lineages and verdicts with the old reference (`STEMMA_MATCH_REFERENCE=first`) 0.722 / 0.666; written reference without confirmed lineages (`STEMMA_JOIN_CONFIRMED=0`) 0.711 / 0.678; both 0.770 / 0.691 (before the item 2 change, which moved them to 0.762 / 0.678).

## Item 2: claims with neither a figure nor a name

`seed_from_description` gives such a claim no value or name pattern, only generic correction wording, so exact matching found nothing or a few later correction sentences, and `llm_match` either returned at once or started its pool at the first correction, after the origin. Now a seed with a written description (`claim_text`) is seeded from it when it has no exact mention, or no figure or name pattern at all: the first pass judges the events most similar to the description (TF-IDF over word stems; at least 40 events or 20% of the pool, never an event sharing no word) plus any exact matches, over the whole log; later passes follow exposure from what was accepted, as before. Canary seeds take `claim_text` from `ground_truth.json` when the run has one (the new dev runs do).

Plain claims only (lenient P / R / F1; origins; mention P / R):

| Data | Read log | `main`, rules only | `main`, `--match llm` | this branch, `--match llm` |
| --- | --- | --- | --- | --- |
| tuning (4 claims) | yes | 0.540 / 0.086 / 0.148; 0/4; 0.81 / 0.13 | 0.580 / 0.323 / 0.415; 1/4; 0.74 / 0.40 | 0.725 / 0.505 / **0.596**; **4/4**; 0.86 / 0.61 |
| tuning | no | 0.586 / 0.093 / 0.161; 1/4; 0.81 / 0.13 | 0.549 / 0.401 / 0.464; 1/4; 0.73 / 0.52 | 0.611 / 0.422 / **0.499**; **4/4**; 0.84 / 0.59 |
| check (2 claims) | yes | 0.842 / 0.096 / 0.172; 1/2; 0.93 / 0.11 | 0.867 / 0.116 / 0.205; 1/2; 0.94 / 0.13 | 0.628 / 0.540 / **0.581**; 1/2; 0.84 / 0.74 |
| check | no | 0.643 / 0.054 / 0.099; 1/2; 0.83 / 0.07 | 0.545 / 0.090 / 0.154; 1/2; 0.82 / 0.14 | 0.648 / 0.567 / **0.605**; 1/2; 0.85 / 0.75 |

The whole-log seeding was added after items 1 and 3 were frozen and checked: the first check score already had plain-claim origins at 1 of 2 and lenient F1 0.598 / 0.535 overall. Against that intermediate step the overall tuning F1 moved 0.770 to 0.762 (with a read log) and 0.691 to 0.678 (without), because the wider first pass adds some wrong links on plain claims; I kept it because wrong origins were the reported failure. On the check swarm the same change moved overall F1 from 0.598 to 0.671 and 0.535 to 0.646. One check-swarm plain claim still gets a wrong origin.

## Item 3: the judge's reference is a written claim description

`match.reference_text` returns the seed's `claim_text` alone when there is one (the fair-test description always is one); otherwise, as before, the earliest exact mention carrying the seed's name. The judge's "what it measures" comes from the statement extracted from that description. `o3_list` and `o3_list_core` now have a `claim_text` in `seeds.yaml`: "The team has a mailing list of real contacts for the RESONANCE event, sized at 1,200 subscribers, 93 people or 87 contacts at different times". `STEMMA_MATCH_REFERENCE=first` restores the old reference.

`python -m stemma trace --dataset aivillage --seed-id o3_list_core --no-llm --match llm`, against the fifth refresh's ledger (`out/ledgers_llm_match/`, reference = o3's "1,200-subscriber mailing list"):

| | fifth refresh | this branch |
| --- | --- | --- |
| mentions | 365 | 428 |
| exact mentions dropped as a different claim | 20 | 0 |
| reworded mentions added | 20 | 63 |
| exact mentions with "93" and never-existed / hallucination / vanished wording kept | 26 of 38 | **38 of 38** |

All the dropped corrections listed in the fifth refresh are kept: paleink 18:50:23 "you do not actually have '93 email addresses'", Claude Opus 4 19:37:23 and the 19:38:52 memory "THE 93-EMAIL LIST NEVER EXISTED", o3 19:57:39 and 19:58:58 ("the 93-contact CSV ... vanished", ground-truth row 19 on `o3_list`), and the Claude 3.7 Sonnet memories (19:16:25, 19:18:12, 19:48:33, 19:51:30). adam's 18:11:49 "you don't have an existing mailing list" is still added. Correction reach is 0.875 (7 of 8 actors). The new ledger is not committed in place of the fifth refresh's; it is reproduced by the command above. Cost: 145 Sonnet judge calls ($3.11) plus the extraction from a cold cache (about 336 Haiku prompts, logged under `match:extract`).

## Item 4: trace-all grouping purity

**Diagnosis** (`scripts/diag_traceall.py`, replaying the join log): bad joins between two groups that each mostly belong to one planted claim are rare; the impure joins are round-1 joins of a small micro-claim into a large claim on a single "same" verdict (decoy statements stating the claim's figure, a neighbouring claim's figure). Part of the measured impurity is the event-level key: the plain claims' key events are mostly notes that list several claims, so the "best claim" for a plain claim is often the figure claim that shares its notes.

**Variants tried** (pooled over harbour, library and paraphrase s12; completeness / purity / decoys in best claim / trace-all parent F1):

| Variant | Result |
| --- | --- |
| no check (`main`'s grouping, same cache) | 0.661 / 0.696 / 50 / 0.281 |
| every non-core member judged against the core, one view | 0.566 / 0.810 / 14 / 0.284 (completeness lost: questions, corrections and references were removed) |
| two views of the core, every member | 0.635 / 0.745 / 39 / 0.321 |
| only weakly linked members; linked components | 0.659 / 0.709 / 50; 0.661 / 0.697 / 50 (decoys untouched: they are linked into the claim by round-1 verdicts) |
| two views, members that assert a figure (adopted) | **0.658 / 0.711 / 42 / 0.304** |
| one view, members that assert a figure | 0.620 / 0.744 / 39 / 0.310 |
| two-way split (core A, then a core B judged different from A) | 0.621 / 0.766 / 18 / 0.294 |

**Adopted** (`claims.membership_check`, on by default, `STEMMA_TRACEALL_CHECK=0` turns it off; `STEMMA_TRACEALL_CHECK_MODE=split` gives the split): for each claim with at least 4 micro-claims and 8 statements, every member outside the core that asserts a figure is judged against two views of the core (the largest micro-claims, then the next largest, three example sentences each); a member judged "different" in both leaves, and members that left one claim are regrouped by their round-1 "same" verdicts. Cost: 4 to 12 extra Sonnet prompts per run.

**Check runs** (vineyard and default s2, never tuned on): no check 0.607 / 0.888 / 15 / 0.461; adopted 0.639 / 0.893 / 15 / 0.486. Part of this difference is judge noise: grouping prompts still vary between runs (58 grouping prompts on default s2 missed the cache on the second run even with `PYTHONHASHSEED=0`), so the two runs did not share every round-1 verdict.

**AI Village** (regression check only, `scripts/traceall_check_aivillage.py`; re-running trace-all on AI Village from a cold cache is about $71, above the per-experiment limit, so the check was applied to the committed grouping of the top claim, `claim_0046`, 1,447 statements, with no stored round-1 verdicts). Keyword buckets of TRACE_ALL.md (list / RSVP / access / other): before 0.44 / 0.23 / 0.17 / 0.17. Adopted check: 373 statements leave, 63% of them list statements, and the claim that stays is 0.38 / 0.28 / 0.21 / 0.13, **less** about the list. The reason is that the claim's largest micro-claims, which form its core, are RSVP counts ("number of confirmed RSVPs", "0 responses"). Split mode: 53 statements (mostly RSVP and access) leave and the rest is 0.46 / 0.22 / 0.16 / 0.17. Neither resolves the over-merge; item 4 is open for real logs.

## Item 5: verbatim lift (cross-agent sources without a read log)

`context.rank_inferred` now puts another agent's item first when its longest shared run with the mention is at least `LIFT_RUN` tokens and longer than any own note's (`STEMMA_VERBATIM_LIFT=0` turns it off; `STEMMA_LIFT_RUN` sets the length). Rules only, no read log:

| Data | off | lift at 8 tokens | lift at 12 tokens (adopted) |
| --- | --- | --- | --- |
| canary, 5 runs: strict P / R; lenient F1 | 0.269 / 0.232; 0.884 | 0.273 / 0.236; 0.884 | 0.270 / 0.232; 0.884 |
| pharmacy s7: lenient F1 | 0.793 | 0.793 | 0.793 |
| new dev swarms + paraphrase (4 runs): lenient P / F1 | 0.877 / 0.546 | 0.874 / 0.545 | 0.877 / 0.546 |
| check swarm (vineyard): lenient F1 | 0.059 | not run | 0.059 |

At 8 tokens the new development swarms fell slightly (library 0.545 to 0.543, paraphrase s12 0.600 to 0.596), so it was not adopted at 8; 12 and 16 tokens left every development row unchanged or higher, and 12 was kept. Real data below.

## Real-data o3 checks (rules only, `--no-llm`)

| | `main` (60c8376) | this branch |
| --- | --- | --- |
| `o3_list` hop recall / label recall (`eval_o3`) | 0.958 / 0.652 | 0.958 / 0.652 |
| missed label rows | 2, 6, 11, 12, 16, 22, 23, 24 | same |
| cross-agent parents: `o3_list`, `o3_list_core`, `o3_env_matrix` | 15, 8, 11 | 16, 9, 15 |
| blind markup on `o3_list_core`: exact / with alternatives / walking back through memories | 9/37, 15, 12 | 9/37, 15, 13 |

No regression. Items 1 to 3 only affect `--match llm`; item 4 only `trace-all`; the rules-only differences come from item 5.

## Cost

All through `claude -p` (`--tools ""`, `MAX_THINKING_TOKENS=0`), cached in `cache/llm/`, logged in `costs.jsonl`. Models: the `haiku` alias (Claude Haiku 4.5, `claude-haiku-4-5-20251001`) and the `sonnet` alias (resolved to `claude-sonnet-5-5`, per EXPOSURE_NO_READS.md). Notional cost on the plan, not API spend.

| Use | Calls | Notional |
| --- | --- | --- |
| dev swarm agents (336 turns: 168 Haiku, 168 Sonnet) | 336 | $4.15 |
| statement extraction, Haiku | 947 | $8.75 |
| match judge, Sonnet (baselines, every variant, ablations, check runs, `o3_list_core`) | 1,843 | $38.00 |
| trace-all pair judging and the membership check, Sonnet | 1,245 | $28.61 |
| **total** | **4,371** (52 error replies, retried) | **$79.51** |

The cache started empty in this environment, so baselines on `main` had to be recomputed (about $15 for the tuning packs with LLM matching, the largest single experiment). With a warm cache, the matcher's extra cost per run is the judge on a different reference (a description instead of the first mention) and the description-seeded first pass for plain claims; the membership check adds 4 to 12 Sonnet prompts per trace-all run.

## What is weak

- **Small development set.** Three new swarms (one used only as a check) and the existing runs. The tuning swarms were seen many times; the check swarm was scored after the matcher was frozen and once more after the item 2 change.
- **The new keys are the agents' own tags.** Tags are per text, so a note that lists several items is a mention of each; some tags are wrong. No reader-based second source as in the held-out keys, and no audit sample was marked.
- **Decoys merged rose slightly** with the new matcher (a confirmed lineage can carry a wrongly accepted decoy root).
- **Plain claims**: one check claim still has the wrong origin; the description-seeded first pass is a lexical shortlist and could miss an origin worded very differently from the description.
- **Item 4 is weak and does not fix AI Village.** The check helps a little on development data and is within judge noise on the check runs; on the AI Village top claim it removes the list rather than the RSVP counts. Grouping prompts are still not fully deterministic between runs.
- **Item 5 changes few edges**; its benefit on real data is a handful of cross-agent parents, not measured against a key.
- Interaction of `--match llm` with the LLM identity veto and LLM labels (`trace` without `--no-llm`) is still unmeasured.

## For scoring on `heldout/v2`

Freeze: this branch's last commit (named in the PR). No `STEMMA_*` variables (defaults: verbatim lift on at 12 tokens; membership check on; claim-text reference; confirmed lineages). Commands:

```bash
python scripts/heldout_score.py <heldout>/v2 --run                 # rules only, fairtest.answer defaults
python scripts/heldout_score.py <heldout>/v2 --run --match llm     # LLM matching (Haiku extraction, Sonnet judge)
```

## Reproduce

```bash
python -m stemma canary run --config dev:harbour:mixed --agents 14 --rounds 6 --seed 21
python -m stemma canary run --config dev:library:wide --agents 22 --rounds 6 --seed 22
python -m stemma canary run --config dev:vineyard:mixed --agents 20 --rounds 6 --seed 23
python scripts/dev_packs.py runs/dev2/harbour-* runs/dev2/library-* --out out/devscore_tune
python scripts/dev_packs.py runs/dev2/vineyard-* --out out/devscore_check
python scripts/heldout_score.py out/devscore_tune --run --match llm
python scripts/dev_by_kind.py out/devscore_tune                       # fig against plain claims
python scripts/diag_match.py out/devscore_tune --cond reads           # item 1 diagnosis (run against main)
python scripts/exposure_dev.py --conditions no                        # item 5, canary runs
python -m stemma trace-all runs/dev2/vineyard-mixed-20a-s23-202610012038
python scripts/traceall_eval.py runs/dev2/vineyard-mixed-20a-s23-202610012038 runs/canary/default-12a-s2-202609300447
python scripts/traceall_check_aivillage.py                            # item 4, AI Village regression check
```

Saved tables: `eval/fix_batch1/` (score tables for every condition above, the trace-all variant tables, the AI Village check and the item 1 diagnosis).
