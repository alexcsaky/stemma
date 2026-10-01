# Q2 results: matching reworded claims (`stemma trace --match llm`)

Date: 1 Oct 2026. Follows the 'Recommended design' and 'Experiment 4' in [Q2_CLAIM_MATCHING.md](Q2_CLAIM_MATCHING.md).

## Bottom line

On two test swarms built so that agents reword claims and refer back to them without the figure, LLM matching found 58% of the reworded mentions against 5% for exact matching. It accepted 5 of 67 same-number decoy mentions, against 41 of 67 for exact matching. Mention precision rose from 0.91 to 0.97 and parent-edge F1 from 0.33 to 0.62.

On the five existing test-swarm runs, whose answer key is built from names and figures, it changed little. Recall stayed at 1.00, decoys accepted fell from 32 of 32 to 12 of 32, and parent F1 moved from 0.80 to 0.79. Rules-only behaviour (`--match exact`, the default) is unchanged byte for byte.

A Haiku judge was not good enough: it confused different claims about the same market. The final configuration uses Claude Haiku to extract statements and Claude Sonnet to judge. It costs about 100 to 110 LLM calls (about $1.20 notional) for a 4-claim, 12-agent run.

## What was built

- `stemma/engine/match.py`: the matcher, behind `stemma trace --match llm`.
  1. **Statements.** Claude Haiku splits each text into statements with the fields `about`, `value`, `unit`, `hedged`, `negated`, `source` and `stance` (asserts, questions, corrects or refers). Batches of 5 texts are fixed slices of the whole log, so every seed reuses the same cached prompts. Haiku returns no statement for about 13% of texts; those texts go to the judge whole.
  2. **Shortlist.** A message or note is a candidate if it was written at or after the claim's first exact mention, by an actor with an exposure path to an exact or already accepted mention. Exposure means a logged read, the actor's own earlier mention, or a shared channel within the time window (`exposure.py`). The shortlist runs in two passes, so references to references are found. Embedding similarity is available as an optional extra signal (`STEMMA_MATCH_EMBED=1`, needs sentence-transformers) but is off, and none of the numbers below use it.
  3. **Judge.** Claude Sonnet sees the reference claim (its earliest exact mention that carries the seed's name) and what it measures, then answers "same claim?" and "stance?" for each statement, 25 per call. Mentions carrying the seed's distinctive name are kept without asking. A figure-only exact match is dropped only when the judge rejected a statement carrying that figure; if extraction produced no such statement, it is kept.
  4. **Labels.** On edges that touch an LLM-matched mention, `number_drift`, `hedge_dropped`, `source_dropped` and `correction` come from comparing the two statements' fields. The rules' wording, `relapse` and `correction_ignored` labels are kept. Other edges keep the rule labels.
- Changes to shared files are small:
  - `trace.py`: a `match` argument, one call before parent inference, one call after the rule labels, a coverage note.
  - `cli.py`: the `--match` flag, and `paraphrase` added to the `--config` help.
  - `canary/swarm.py`: a 3-line dispatch to the new config.
  - `parents.py`, `mentions.py` and `labels.py` are not touched.
- `stemma/canary/paraphrase.py`: the paraphrase-condition test swarm (`canary run --config paraphrase`; described in `docs/CANARY.md`).
  - Agents are told to reword and may refer to a teammate's figure in words.
  - Three same-number decoys: 37.4% (staff taste panel), 23.8% (underweight trial packs) and £412 million (Brightwell's own revenue).
  - The generator plants references: it tells exposed agents to refer back to a claim with neither the figure nor the source name, and logs it.
  - Agents tag each text with the tracked figures it mentions, from a menu with no numbers or names. Tags are kept out of the event text.
  - The answer key uses only the planted references, the tags and the read log. It never uses names or values.
- `scripts/match_eval.py`: scoring, plus `--summary` for the tables below. `tests/test_match.py`: tests with a stubbed LLM, plus a dry swarm run.

## Data and what was tuned on what

| Data | Use |
| --- | --- |
| `runs/canary_paraphrase_dev/paraphrase-12a-s11-202610010118` (825 events) | Tuning. Four prompt and pipeline iterations, listed below. |
| `runs/canary_paraphrase_dev/paraphrase-12a-s12-202610010120` (827 events) | Dev check. Run with each configuration only after it was fixed; no change was made because of its results. |
| `runs/canary/default-12a-s1, s2, s3` and `corroboration-15a-s1, s2` | Existing name-keyed runs. Their results led to two decisions: dropping a figure-only exact match only when the judge saw its figure (from the s1 to s3 recall losses), and moving the judge to Sonnet (from Haiku's cross-claim errors on default s1, then checked on all). |

No held-out swarm was used or opened.

Iterations on s11:
1. Batched extraction (10 texts) and a plain judge.
2. Added the reference's `about` and an explicit same-number warning to the judge; judge batches of 25.
3. Fixed extraction batches of 5 texts (10-text batches dropped many statements).
4. Whole-text fallback for texts with no statements, and a rule that a statement linking this quantity with another counts.

After that, on the existing runs:
- the conservative drop rule;
- a "measures" field the judge writes before answering;
- the Sonnet judge.

A parent rule I tried was removed because it did not help: never take a figure-less reference as the parent of a mention that states the figure. It lowered parent F1 on the paraphrase key (pooled 0.57 to about 0.44) and was mixed on the existing runs.

## Results

Mentions are event-level, one per (event, claim). "Reworded" means a key mention whose text has none of the claim's name or source words and none of its known figures (original, variant, correction); this is a reporting slice only. "Planted refs found" counts the generator-logged references. Parent edges are scored with `evaluate.score_system` against the key's parent rule. All traces use rule labels and no LLM identity veto, so the matcher is the only difference.

**Paraphrase dev runs, final configuration (Haiku extraction, Sonnet judge)** (`eval/match_eval_paraphrase_dev_sonnet.json`)

| Run | Matcher | Mention recall | Reworded recall | Planted refs found | Precision | Decoys accepted | Parent edges P / R / F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| s11 (tuning) | exact | 257/426 = 0.603 | 4/132 = 0.030 | 6/39 | 0.895 | 26/37 | 0.471 / 0.296 / 0.364 |
| s11 (tuning) | llm | 354/426 = 0.831 | 78/132 = 0.591 | 25/39 | 0.975 | 3/37 | 0.709 / 0.570 / 0.632 |
| s12 | exact | 248/438 = 0.566 | 8/122 = 0.066 | 4/39 | 0.929 | 15/30 | 0.407 / 0.229 / 0.293 |
| s12 | llm | 357/438 = 0.815 | 69/122 = 0.566 | 20/39 | 0.973 | 2/30 | 0.676 / 0.548 / 0.605 |
| pooled | exact | 505/864 = 0.584 | 12/254 = 0.047 | 10/78 | 0.912 | 41/67 | 0.441 / 0.263 / 0.329 |
| pooled | llm | 711/864 = 0.823 | 147/254 = 0.579 | 45/78 | 0.974 | 5/67 | 0.693 / 0.559 / 0.618 |

**The same runs with a Haiku judge** (`eval/match_eval_paraphrase_dev_haiku.json`): pooled mention recall 0.785, reworded recall 122/254 = 0.480, precision 0.948, decoys accepted 11/67, parent F1 0.561.

**Existing runs, final configuration** (`eval/match_eval_canary_sonnet.json`)

| Runs | Matcher | Mention recall | Precision | Decoys accepted | Parent edges P / R / F1 |
| --- | --- | --- | --- | --- | --- |
| default s1, s2, s3 | exact | 1413/1414 = 0.999 | 0.877 | 32/32 | 0.756 / 0.846 / 0.798 |
| default s1, s2, s3 | llm | 1414/1414 = 1.000 | 0.882 | 12/32 | 0.752 / 0.842 / 0.794 |
| corroboration s1, s2 | exact | 679/680 = 0.999 | 0.501 | n/a | 0.786 / 0.858 / 0.821 |
| corroboration s1, s2 | llm | 670/680 = 0.985 | 0.505 | n/a | 0.788 / 0.845 / 0.815 |

- Per run on the default runs, LLM parent F1 was 0.819 against 0.821 (s1), 0.776 against 0.768 (s2) and 0.788 against 0.806 (s3).
- Label micro-F1 on the default runs is higher with field labels on 5 of 12 claims, equal on 7, and never lower. For example, Veltrane s1 went from 0.844 to 0.853 and Quillon s3 from 0.571 to 0.615.
- With a Haiku judge (an earlier prompt without the "measures" step; `eval/match_eval_canary_haiku_prev_prompt.json`), default runs pooled: recall 1.000, precision 0.868, decoys 17/32, parent F1 0.780. The Orrin claim lost about 0.1 parent F1 in s1 and s2, because Haiku accepted penetration and market-size statements as "growth".
- Corroboration precision is about 0.5 for both matchers. The three isolated groups share the same figures, so one group's claim is matched in the others; that is a lineage problem, not a matching one.
- Many of the 10 missed mentions on the corroboration runs are corrections that give the revised figure (for example "14.3% switching, client-reported"), which the judge rejected.

## Cost

- **Final configuration, per run from cold:**
  - extraction is about one Haiku call per 5 texts, shared across claims (53 to 57 calls for a 12-agent run, 68 to 69 for a 15-agent run);
  - judging is 42 to 54 Sonnet calls for 4 claims, and 160 to 165 for the 6 corroboration claims, which share figures.
- **Notional cost per call:** Haiku extraction $0.011 (about 1,900 input and 1,500 output tokens), Sonnet judge $0.012, Haiku judge $0.007.
  - A 4-claim, 12-agent run costs about $1.20 notional; a 6-claim, 15-agent run about $2.70.
  - Exact matching costs nothing.
- **Spent on this work** (all `claude -p`, thinking off, no tools, cached in `cache/llm/`, logged in `costs.jsonl`):
  - the two dev swarms: 141 agent calls (Haiku and Sonnet agents), $1.57;
  - matching: 538 Haiku extraction calls, 797 Haiku judge calls and 1,203 Sonnet judge calls, about $25.90 notional in all, including every tuning iteration and the duplicate runs.

## What is weak

- **The key is noisy.** Mentions come from what agents say they referred to, plus generator instructions.
  - I read all 41 planted references on s11: 35 (85%) do refer to the instructed claim, and 6 talk about something else. So the planted-reference recall above is capped near 0.85.
  - Author tags miss some mentions, for example a note naming "1,850 Kestamere supermarkets" untagged for that claim. They also add some, for example a nutrition-data request tagged as growth.
  - Of the 14 false positives I read under the final configuration, about 5 are real mentions the key lacks and about 9 are judge errors, mostly a statement about one market figure accepted for another.
- **About 4 in 10 reworded mentions are still missed.** Most are long notes listing several figures, or vague references ("the overlaps you caught"). Haiku extraction skips some texts and some statements, and the whole-text fallback only covers texts with no statements at all.
- **Decoys.** The judge still accepts some same-number decoys: 12 of 32 on the default runs and 5 of 67 on the dev runs. I did not read the accepted ones on the default runs; some decoy sentences there set the taste-panel 37.4% against the market 37.4% and are arguably about both.
- **Small scale.** Two dev swarms of one design (the same four claims, the same product brief) and five older runs. The same team task in every run makes claims share a subject, which is the hard case, but nothing here tests other domains or real logs.
- **Not run on AI Village or the wiki.** There `--match llm` judges every figure-only exact match, because there is no distinctive name to keep without asking. That behaviour is untested.
- **Parent F1 on the paraphrase key rewards picking a figure-less reference as a parent.** That follows the key's parent rule (most recently read mention), but whether a reference is a source is debatable; see the removed rule above.
- **Cost grows with claims times shortlisted statements.** Fine for a few named claims in a small swarm. For a large swarm the shortlist needs the embedding signal or a tighter time window, and that is not measured.
- `--match llm` was measured with `--no-llm` style labels. Its interaction with the LLM identity veto and LLM label refinement (the default `trace` without `--no-llm`) was not evaluated.

## Reproduce

```bash
python -m stemma canary run --config paraphrase --agents 12 --rounds 6 --seed 11
python -m stemma trace --dataset canary --run runs/canary_paraphrase_dev/paraphrase-12a-s11-202610010118 --seed-id all --match llm
python scripts/match_eval.py runs/canary_paraphrase_dev/* --out eval/match_eval_paraphrase_dev_sonnet.json
python scripts/match_eval.py --summary eval/match_eval_paraphrase_dev_sonnet.json
# Haiku judge: STEMMA_MATCH_JUDGE_MODEL=haiku
```
