# Mutation labels: measured and fixed (30 Sep 2026)

Stemma labels each link with what changed (number changed, hedge dropped, source dropped, correction, correction ignored, relapse, and descriptive labels such as paraphrase). Until now the labels had not been checked against anything. This note measures them against the canary answer key and records the fixes.

## How it is measured

`python scripts/label_eval.py [ground_truth.json|ground_truth.v2.json] [plain|masked] [--same-parent]` compares Stemma's labels on the fair-test packs (three 12-agent canary runs, Stemma's own description seeds, rules only) with the key's labels, link by link, matched by the child message.

- **All links**: every child both found. A label can differ because Stemma chose a different parent.
- **Same parent** (`--same-parent`): only links where Stemma chose the key's parent. This measures the labelling itself.
- **Planted**: the variants the canary deliberately planted (true by construction), as opposed to labels produced by the key's own rules.

The key produces only six labels (`LABEL_RULES` in `stemma/canary/claims.py`). Stemma's other labels (paraphrase, summary, certainty raised, detail invented, false verification) cannot be scored here.

## Results, names visible, v1 key (precision / recall)

| label | key count | before, all links | after, all links | before, same parent | after, same parent |
|---|---|---|---|---|---|
| correction | 396 | 0.87 / 0.47 | 0.88 / 0.99 | 0.90 / 0.71 | 0.84 / 1.00 |
| source dropped | 64 | 0.22 / 0.09 (planted 0 of 6) | 0.47 / 0.53 (6 of 6) | 0.24 / 0.11 | 0.53 / 0.62 |
| hedge dropped | 44 | 0.30 / 0.77 | 0.57 / 0.77 | 0.50 / 0.87 | 0.67 / 0.87 |
| number changed | 18 | 0.03 / 0.33 | 0.33 / 0.33 | 0.07 / 0.38 | 0.40 / 0.38 |
| relapse | 8 | 0.05 / 0.62 | 0.17 / 0.62 | 0.11 / 0.71 | 0.21 / 0.71 |
| correction ignored | 6 | 0.03 / 0.67 | 0.09 / 0.67 | 0.04 / 0.75 | 0.10 / 0.75 |

Names masked, all links, before then after: correction 0.86 / 0.46 then 0.89 / 0.99; source dropped 0.10 / 0.04 then 0.48 / 0.20; hedge dropped 0.21 / 0.68 then 0.39 / 0.68; number changed 0.02 / 0.33 then 1.00 / 0.09 (1 of 11); relapse 0.03 / 0.38 then 0.12 / 0.38; correction ignored 0.02 / 0.50 then 0.18 / 0.67. The v2 key gives the same picture (within 0.05).

Parent scores (`eval/fairtest_stemma.md`): edge F1 0.683 to 0.686 names visible, 0.588 to 0.593 masked; lenient F1 unchanged or up. Nothing got worse.

## What was wrong and what changed

1. **A message giving the corrected figure was not a correction.** Only correction wording counted, so "Veltrane 12.1% UK adults (A10, locked)" was labelled "number changed". Now a mention whose figure is one learned from the claim's corrections is a correction. This took correction recall from 0.47 to 0.99 and removed most false "number changed" labels.
2. **"Number changed" fired whenever the child had any figure the parent lacked.** Now both must give a figure for the claim, the figures must not overlap, and neither side may be a correction. The fallback that takes figures near a claim's name now keeps only figures of the claim's kind (a % claim ignores "£412m"). "£412M" (capital M) is now read as 412.
3. **"Correction ignored" and "relapse" fired on any mention after a correction.** Now they need a figure the corrections actually rejected (`describe.rejected_values`): figures after "not", "(was", "rather than", or before "retracted", plus the claim's own figure unless every correction restates it ("CORRECTED: Kestamere 1,850", "1,850, not 2,100"). A memory that holds both the correction and the old line is noted in the rationale, not labelled. Relapse no longer also adds "correction ignored".
4. **Learned values took the wrong figure from "1,850, not 2,100" and "2,100 retracted".** Figures the correction rejects are no longer learned as corrected values.
5. **Sources in brackets were not recognised.** "(Halberd & Pike analyst note)" and a masked pack's "([source] 2025)" now count as a cited source, and the source nearest the claim's figure is the one credited. "Source dropped" no longer fires when the child still names the source ("Orrin, A02" keeps "Orrin Retail Index") or when the parent only credited another agent ("per A02").
6. Stemma's fair-test answers now include each link's `label_rationale`, so each label can be checked.

## What is still weak

- **Relapse and correction ignored are still over-reported** (precision 0.1 to 0.2), on very few key cases (4 to 8). Most false ones follow an agent's own doubtful message that Stemma reads as a correction. Correction precision (0.84 to 0.88) is the limit here.
- **Masked "number changed" recall is 0.09.** The planted Kestamere variant is mostly corrected by the agents themselves ("Kestamere is in 1,850, not 2,100"). The key calls those messages "number changed", because Kestamere has no planted correction; Stemma calls them corrections. Both readings are defensible.
- **Tuned on this data.** These fixes were made while looking at these packs, so the scores above are optimistic. The corroboration runs, the v2 key and the masked packs give some check, but they are the same swarm design.
- Labels the key never produces (paraphrase, summary, certainty raised, detail invented, false verification) are still unmeasured.

## Follow-up after the real-data refreshes (1 Oct 2026)

The second real-data refresh (`docs/design/REAL_DATA_REFRESH.md`) showed that some of the changes above broke things on AI Village data. Three were undone or narrowed:

1. **Claims with no figure.** For a claim such as a sheet name, "restating a rejected figure" can never happen, so `o3_env_matrix` lost all 434 relapse labels. When the seed has no figures, the earlier rule applies again: any figure, action claim or verification claim after a correction counts.
2. **A memory that still holds the old line** is labelled `correction_ignored` again, when the held line gives a figure the corrections rejected (or the claim has no figure). Decoy sentences are excluded by the same value gate as mentions. This restores o3 chain row 3.
3. **Relapse after someone else's newer correction** again also gets `correction_ignored`, as the o3 chain's key expects (row 19). The canary key never gives both, so on the canary this costs some precision.

Sources: brackets or "from ..." phrases holding a time ("(Claude Opus 4, 18:46 PM)", "(from 19:28:20 PT)") no longer count as a source, and "per o3 @ 19:28" is trimmed to "o3".

Canary, names visible, all links, precision / recall after the follow-up (compare the table above): correction 0.88 / 0.99, source dropped 0.47 / 0.53, hedge dropped 0.57 / 0.77, number changed 0.33 / 0.33, relapse 0.17 / 0.62, correction ignored 0.07 / 0.67 (was 0.09 / 0.67). Names masked: correction ignored 0.13 / 0.67 (was 0.18 / 0.67); the others are unchanged. Parent scores are unchanged (edge F1 0.726 visible, 0.593 masked).
