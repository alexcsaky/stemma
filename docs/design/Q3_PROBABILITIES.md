# Q3: Link probabilities over candidate sources (1 Oct 2026)

Status: built and frozen. Each mention now gets a probability for every candidate source (each earlier mention of the claim its author was exposed to, the author's own earlier statements and memories among them) plus one extra option, **independent origin**. The probabilities sum to one. They are written into ledgers, fair-test answers and the report's edge panel. This implements sections 3 and 4 of [Q3_SPREAD_MODEL.md](Q3_SPREAD_MODEL.md).

## What the probability means

The probability that a candidate is the source **as the rebuilt answer key defines it**: the same-claim item the author read most recently before writing, or their own latest memory if they read none; independent origin for the key's roots. It is calibrated against that key. It is **not** the probability that the candidate alone would have caused the claim: the causal re-runs ([Q4_FAIR_TEST.md](Q4_FAIR_TEST.md)) show most claims are overdetermined (several items each sufficient), so "the" source is a convention and these numbers price that convention. A 94% on a canary edge means "almost certainly the item the key rule picks", not "the only cause".

## Model

`stemma/engine/probs.py`: a conditional logit (softmax over one mention's options). Each candidate gets a utility from its evidence features; independent origin gets a utility from features of the mention and its candidate set.

| Candidate feature | Brief's evidence type | Final weight |
| --- | --- | --- |
| `read` (logged read before t) | logged read | 2.55 |
| `cite` (mention names the candidate's author) | explicit citation | 2.94 |
| `own_memory`, `own_post`, `latest_own` | the actor's own earlier belief | -0.38, -3.26, 3.75 |
| `inferred` (shared channel or audience, no read log), `no_path` (grade D) | grade | 3.90, -4.39 |
| `same_channel` | same channel | -0.90 |
| `latest_read`, `read_rank`, `read_gap` | read recency | 4.02, 0.75, -5.10 |
| `markers` (log of summed rarity of shared distinctive details, `markers.py`) | shared distinctive markers | -0.61 |
| `overlap`, `run`, `ctx`, `shared_numbers` | wording overlap | -0.43, 3.45, -0.19, -0.13 |
| `time_gap` | time gap | -0.27 |
| `stance_match`, `correction_pair` | correction to correction | -1.15, 4.62 |
| `rule_choice` (the parent the existing rules pick) | all of the above as the rules combine them | 0.36 |

Independent origin: bias -1.36, read log present 1.68, log number of candidates 0.67, best context overlap -0.72, best wording overlap 0.58, best marker evidence -0.13, `lone_correction` (a correction with no correction among the candidates) 4.36, `no_cross_actor` (all candidates are the actor's own) -3.01.

Weights are in `stemma/engine/prob_weights.json` (fitted on all five runs; L2 penalty 1.0). `STEMMA_PROB_WEIGHTS=<file>` loads other weights; `STEMMA_PROB_WEIGHTS=off` disables the model, which restores the previous behaviour exactly.

## Training data and what was tuned on what

- **Runs**: the five non-dry canary runs in `runs/canary/` (default s1, s2, s3; corroboration s1, s2). The dry run is excluded (scripted, not a real swarm). No held-out swarms were seen: `runs/canary_heldout/` does not exist in this checkout and no `heldout/*` branch was used.
- **Candidates**: Stemma's own, generated rules-only in four settings per run: seeds from the answer key's tokens or from the claim description only, each with the read log kept or removed. Removing the reads mimics AI Village and the wiki, where exposure is only inferred. 8,355 labelled examples.
- **Targets**: the rebuilt key's parent (`ground_truth.v2.json`), or independent origin for a key root that has candidates; mentions the key does not hold, and those whose key parent is not among Stemma's candidates (9 per read-log view with key seeds, 194 with description seeds), are left out. Plus the causal re-run sets: target "any sufficient source" (the loss is minus the log of the probability mass on that set), weight 5, in the two read-log settings; "claim appears without any candidate" counts as independent origin.
- **Causal re-runs added today**: default s1 and corroboration s1 (15 mentions each, 2 samples per condition, same harness as s2 and s3): **434 `claude -p` calls** (276 Haiku, 158 Sonnet: the authors' own models in the swarm), no errors, cached in `cache/causal/`, logged in `costs.jsonl`. That gives 51 mentions with sufficient sets and 9 that appear without any candidate (was 25 and 5). No other LLM calls were made.
- **Cross-validation**: by swarm, five folds; every score below is on the held-out swarm with weights fitted on the other four.
- **Choices made after looking at held-out results** (so the scores below are slightly optimistic): the `rule_choice` feature was added after the first fair-test comparison (without it the probability choice changed 63 masked parents and cost 0.007 strict F1 on the visible packs); the choice policy for datasets without a read log (below) was set after seeing the o3 label recall. L2 and the causal weight were set once and not tuned.

## Calibration on held-out swarms (against the rebuilt key)

Baselines: **rule** gives Stemma's chosen parent a fixed probability (its accuracy on the training folds, per read-log setting) and spreads the rest evenly; **uniform** spreads evenly over all options. Full tables: `eval/probabilities/cv.md`.

| Setting | Mentions | Log loss: model / rule / uniform | Brier: model / rule / uniform | Top-1: model / rule | ECE |
| --- | --- | --- | --- | --- | --- |
| read log, key seeds | 2,264 | **0.393** / 0.505 / 2.596 | **0.139** / 0.153 / 0.883 | 0.926 / 0.921 | 0.008 |
| read log, description seeds | 1,839 | **0.488** / 0.832 / 2.444 | **0.201** / 0.261 / 0.868 | 0.867 / 0.861 | 0.008 |
| no read log, key seeds | 2,278 | **2.294** / 3.036 / 3.001 | **0.826** / 0.942 / 0.926 | 0.184 / 0.059 | 0.004 |
| no read log, description seeds | 1,854 | **2.185** / 2.856 / 2.818 | **0.810** / 0.932 / 0.913 | 0.220 / 0.073 | 0.007 |

Reliability with a read log (each option of each held-out mention is one forecast):

| Predicted | 0-0.05 | 0.05-0.1 | 0.1-0.2 | 0.2-0.3 | 0.3-0.4 | 0.4-0.5 | 0.5-0.6 | 0.6-0.7 | 0.7-0.8 | 0.8-0.9 | 0.9-1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Forecasts | 65,150 | 800 | 588 | 187 | 111 | 138 | 167 | 245 | 617 | 1,107 | 1,848 |
| Mean predicted | 0.006 | 0.068 | 0.139 | 0.245 | 0.348 | 0.448 | 0.552 | 0.659 | 0.757 | 0.853 | 0.964 |
| Observed | 0.002 | 0.058 | 0.228 | 0.283 | 0.234 | 0.406 | 0.563 | 0.763 | 0.883 | 0.940 | 0.964 |

Without a read log the table is close to the diagonal too (for example 0.137 predicted against 0.151 observed at 0.1-0.2; 0.744 against 0.671 at 0.7-0.8), but almost all forecasts are small: the model rarely knows which board post was the source.

Reading: with a read log the model is well calibrated and beats the rule-plus-constant baseline on log loss and Brier, while its top choice is right about as often as the rule's (the rule already implements the key's own definition). It is underconfident at 0.6 to 0.9 (observed 0.76 to 0.94). Without a read log it is calibrated but weak: top-1 is 18 to 22%, against 6 to 7% for the rule, and both are poor.

**Lenient key** (mass on any item the author had read or held in memory): 0.96 with a read log (rule baseline 0.94), 0.53 without (0.44).

**Causal sets** (held out, read-log settings; 51 mentions, each counted once per seed mode): mass on the sufficient sources 0.79 / 0.83 (key / description seeds) against 0.75 / 0.78 for the rule baseline and 0.34 / 0.36 uniform; the top option is sufficient in 41 and 43 of 51, the same as Stemma's chosen parent.

**Independent origin**: mean p(independent) 0.81 on the 30 held-out key roots with candidates (read log; 0.41 on 59 without), against 0.02 on other mentions. Where independent origin is the top option (78 mentions with a read log), 29 of the 43 that the key labels are key roots. The model does **not** detect the 9 causal "appears without any candidate" mentions (mean p 0.01): those come from the author's own knowledge or role prompt, which no feature sees.

## Chosen parent and argmax

- **With a read log** (canary, fair-test packs): the chosen parent is now the most probable candidate (`chosen_by: "probability"`), so the numbers never contradict the choice. The rule order breaks ties, and alternatives are listed by probability.
- **Without a read log** (AI Village, wiki): the rule's choice is kept (`chosen_by: "rule"`) and `p_rank` gives its rank by probability. This is the one place where the chosen parent is not the argmax. Reason: there the model is trained only on canary runs with the reads deleted, its top-1 is about 20%, its probabilities on AI Village are very diffuse (mean top probability 0.04 to 0.12 over hundreds of candidates), and choosing by probability (weights before the final refit) changed 83 to 89% of AI Village parents and 57 to 66% of wiki parents and lowered the o3 label recall from 0.652 to 0.522. `STEMMA_PARENT_CHOICE=probability` forces the argmax everywhere; `=rule` keeps the rule's choice everywhere.

### What changed in existing scores

Fair-test packs, rebuilt key, rules-only; each run answered with weights fitted without it (`scripts/prob_fairtest.py`, `eval/probabilities/fairtest.md`):

| Names | Choice | Edges | Strict F1 | Lenient F1 | Origins | Decoys merged | Causal: choice sufficient / tested | Causal: top 3 has a sufficient source / testable | Parents changed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| masked | rule (before) | 1,862 | 0.639 | 0.837 | 23/24 | 2/32 | 34 / 37 | 38 / 38 | |
| masked | probability | 1,907 | 0.644 | 0.834 | 23/24 | 3/32 | 34 / 37 | 39 / 39 | 45 of 1,857 |
| visible | rule (before) | 1,861 | 0.683 | 0.885 | 24/24 | 1/32 | 37 / 42 | 42 / 43 | |
| visible | probability | 1,863 | 0.682 | 0.885 | 24/24 | 1/32 | 37 / 42 | 43 / 44 | 23 of 1,856 |

Per run, strict F1 moves between -0.015 and +0.031 and lenient F1 between -0.022 and +0.005. The one extra decoy merge is in default s1, masked (lenient F1 there 0.853 to 0.831). The masked edge count rises because changed parents move a few mentions into the claim's main lineage.

Committed ledgers (regenerated rules-only, final weights, so in-sample for the canary): 88 of 3,696 canary parents changed; every AI Village and wiki ledger has identical mentions, parents, grades and labels to the previous commit (only the probability fields are new), and o3 hop recall and label recall are unchanged (0.958, 0.652). The dry-run canary ledgers were not regenerated (their labels came from an LLM pass with no local cache) and carry no probabilities.

Causal scoring of the four runs that have causal sets, now 51 mentions (`eval/probabilities/causal_eval.md`): Stemma's chosen parent is sufficient in 34 of 37 tested (masked) and 37 of 42 (visible); its top 3 contains a sufficient source in 39 of 39 and 43 of 44 testable cases; the blind analysts' parents in 43 of 45 and 30 of 32; the answer key's in 44 of 50.

## Where it is written

- Ledger edges: `p` (chosen parent), `p_rank`, `alternatives[].p`, `p_own` (the actor's own earlier belief: the sum over its own candidates), `p_independent`, `p_unlisted` (candidates beyond the 10 listed), `chosen_by`. Mentions: `p_independent` (1.0 for a root with no candidate). See `docs/INTERFACES.md`.
- Fair-test answers (`stemma fairtest answer`): `p`, `alternatives_p` (same order as `alternatives`), `p_own`, `p_independent`, `p_unlisted` on each edge.
- Reports: the edge panel shows the chosen parent's probability (and its rank when the rule chose it), a "Where it came from" block (this parent, own earlier belief, independent origin, other candidates) and each alternative's probability.

## What is weak

1. **The target is a convention.** Calibrated against "most recent read", which the causal test showed is arbitrary among several sufficient sources. Against the causal sets the model is only slightly better than the rule baseline (0.79 against 0.75 mass), on 51 mentions.
2. **No real read-log data.** Everything with a read log is synthetic canary swarms from one scenario family. Without a read log the weights come from canary runs with the reads deleted, which is not the same as AI Village (one chat room, memory snapshots, humans). That is why the choice there stays with the rule.
3. **Markers are untested.** Canary claims carry no invented details, so the marker weight is small and negative; the strongest signal in the Q3 design (shared errors) has no training signal yet. Same for citations, which are rare in the canary.
4. **Independent origin is learned from few cases**: 30 held-out key roots with a read log, mostly planted corrections; it misses the causal "own knowledge" cases entirely.
5. **Small slice of the candidates for AI Village**: probabilities are spread over hundreds of candidates; `p_unlisted` often holds most of the mass, so the listed alternatives' numbers are small and not very informative.
6. **Optimism from choices made after seeing held-out results** (the `rule_choice` feature, the no-read-log policy), described above.
7. Some feature weights are hard to read in isolation because features overlap (for example `inferred` is large and positive because it only competes with own candidates when there is no read log).

## Reproduce

```bash
pip install -e ".[dev]"                     # numpy is needed for fitting only
python -m stemma.fairtest.causal runs/canary/default-12a-s1-202609300427 --n-mentions 15 --samples 2   # cached
python -m stemma.fairtest.causal runs/canary/corroboration-15a-s1-202609300450 --n-mentions 15 --samples 2
python scripts/fit_probabilities.py         # CV tables (eval/probabilities/cv.md), fold weights, prob_weights.json
python scripts/prob_fairtest.py             # fair-test before/after (eval/probabilities/fairtest.md)
python scripts/causal_eval.py corroboration-15a-s1-202609300450 default-12a-s1-202609300427 default-12a-s2-202609300447 default-12a-s3-202609300726
pytest -q tests/test_probs.py
```
