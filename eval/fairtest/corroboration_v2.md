# Corrected corroboration packs: Stemma against analysts (30 Sep 2026)

Packs 11 to 14 are the two corroboration canary runs (15 agents in three teams), rebuilt with team hints (each claim description names the team's board) so that the task is well posed. Each pack went to three independent Opus analyst sessions (answers in `eval/fairtest/answers/pack-1[1-4]*.answer.json`, methods alongside). Grading files: `eval/fairtest/grading2/`. Script: `python scripts/fairtest_corroboration.py <packs_dir> [key]`.

**Strict** = the chosen parent is the key's parent. **Lenient** = the chosen parent is any same-claim item the author had read before writing, or held in memory.

## Result (v2 key; v1 key below)

| | Stemma strict | Stemma lenient | analyst strict, mean (range) | analyst lenient, mean (range) |
|---|---|---|---|---|
| masked | 0.644 | 0.804 | 0.412 (0.284 to 0.810) | 0.859 (0.394 to 0.968) |
| names visible, before the fix below | 0.567 | 0.667 | 0.342 (0.196 to 0.705) | 0.797 (0.384 to 0.945) |
| names visible, after | 0.679 | 0.827 | same | same |

The pattern matches the standard packs:
- **Stemma picks the exact source more often.** Strict: 0.63 to 0.68 against an analyst mean of 0.34 to 0.41.
- **A careful analyst names a plausible source more often.** Lenient: 0.92 to 0.97 on 9 of the 12 runs.
- **Analysts are unreliable.** 3 of 12 runs broke (lenient 0.38 to 0.62). Each took the author's own earlier chat post as the source for 33 to 58% of its links (pack-11 run 1, pack-12 run 2, pack-14 run 3). Agents never see their own posts, so this is a method error, not a judgement call. Across all 30 analyst runs so far, 7 have broken this way.

With the label fixes from `docs/design/LABELS.md` merged as well (they also touch number reading and source detection), masked Stemma moves from 0.631 / 0.788 to 0.644 / 0.804; names visible is unchanged. The per-pack tables below are from before that merge.

## Fix found while scoring: choosing the claim's lineage

On the names-visible packs, Stemma answered one corroborated claim per team with only 4 to 9 links, against 33 to 53 on the masked packs. The cause: when a description names a source, Stemma treats the branch holding the *earliest* mention of that name as the claim. With two independent sources, that branch can be a small side branch. The claim's lineage is now the branch with at least three times as many mentions of the name, if one exists; otherwise the earliest, as before (`stemma/engine/parents.py`).

Effect on the standard fair-test table (`eval/fairtest_stemma.md`), edge F1:
- names visible: 0.683 to 0.726 (corroboration runs 0.630 to 0.750 and 0.577 to 0.748);
- masked: 0.588 to 0.590 (0.593 with the label fixes);
- no run got worse, and origins found are unchanged (24 of 24, 23 of 24).

**Caveat.** The three-times margin was chosen on these packs, after seeing them. Choosing the most-marked branch outright helped the visible packs more (strict 0.788 on the v1 key), but lost one origin on a masked standard run, so it was not kept.

## Per pack

### before ground_truth.json
Key: ground_truth.json

| pack | names | Stemma strict / lenient (P, R) | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |
|---|---|---|---|---|
| pack-11 | masked | 0.603 / 0.709 (0.66, 0.55) | 0.265, 0.314, 0.372 | 0.324, 0.903, 0.923 |
| pack-12 | visible | 0.630 / 0.693 (0.85, 0.50) | 0.321, 0.187, 0.315 | 0.889, 0.592, 0.891 |
| pack-13 | masked | 0.702 / 0.825 (0.79, 0.63) | 0.337, 0.714, 0.276 | 0.930, 0.827, 0.897 |
| pack-14 | visible | 0.577 / 0.678 (0.84, 0.44) | 0.283, 0.649, 0.187 | 0.908, 0.847, 0.344 |

- masked: Stemma strict 0.653, lenient 0.767; analyst strict mean 0.380 (range 0.265 to 0.714), lenient mean 0.801 (range 0.324 to 0.930)
- visible: Stemma strict 0.603, lenient 0.686; analyst strict mean 0.324 (range 0.187 to 0.649), lenient mean 0.745 (range 0.344 to 0.908)
### after ground_truth.json
Key: ground_truth.json

| pack | names | Stemma strict / lenient (P, R) | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |
|---|---|---|---|---|
| pack-11 | masked | 0.603 / 0.709 (0.66, 0.55) | 0.265, 0.314, 0.372 | 0.324, 0.903, 0.923 |
| pack-12 | visible | 0.750 / 0.830 (0.84, 0.68) | 0.321, 0.187, 0.315 | 0.889, 0.592, 0.891 |
| pack-13 | masked | 0.702 / 0.825 (0.79, 0.63) | 0.337, 0.714, 0.276 | 0.930, 0.827, 0.897 |
| pack-14 | visible | 0.748 / 0.843 (0.87, 0.66) | 0.283, 0.649, 0.187 | 0.908, 0.847, 0.344 |

- masked: Stemma strict 0.653, lenient 0.767; analyst strict mean 0.380 (range 0.265 to 0.714), lenient mean 0.801 (range 0.324 to 0.930)
- visible: Stemma strict 0.749, lenient 0.836; analyst strict mean 0.324 (range 0.187 to 0.649), lenient mean 0.745 (range 0.344 to 0.908)
### before ground_truth.v2.json
Key: ground_truth.v2.json

| pack | names | Stemma strict / lenient (P, R) | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |
|---|---|---|---|---|
| pack-11 | masked | 0.594 / 0.745 (0.68, 0.53) | 0.331, 0.330, 0.386 | 0.394, 0.956, 0.968 |
| pack-12 | visible | 0.611 / 0.683 (0.86, 0.47) | 0.346, 0.196, 0.329 | 0.945, 0.623, 0.939 |
| pack-13 | masked | 0.668 / 0.831 (0.78, 0.58) | 0.332, 0.810, 0.284 | 0.968, 0.922, 0.945 |
| pack-14 | visible | 0.523 / 0.650 (0.79, 0.39) | 0.280, 0.705, 0.198 | 0.945, 0.945, 0.384 |

- masked: Stemma strict 0.631, lenient 0.788; analyst strict mean 0.412 (range 0.284 to 0.810), lenient mean 0.859 (range 0.394 to 0.968)
- visible: Stemma strict 0.567, lenient 0.667; analyst strict mean 0.342 (range 0.196 to 0.705), lenient mean 0.797 (range 0.384 to 0.945)
### after ground_truth.v2.json
Key: ground_truth.v2.json

| pack | names | Stemma strict / lenient (P, R) | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |
|---|---|---|---|---|
| pack-11 | masked | 0.594 / 0.745 (0.68, 0.53) | 0.331, 0.330, 0.386 | 0.394, 0.956, 0.968 |
| pack-12 | visible | 0.703 / 0.833 (0.81, 0.62) | 0.346, 0.196, 0.329 | 0.945, 0.623, 0.939 |
| pack-13 | masked | 0.668 / 0.831 (0.78, 0.58) | 0.332, 0.810, 0.284 | 0.968, 0.922, 0.945 |
| pack-14 | visible | 0.656 / 0.822 (0.79, 0.56) | 0.280, 0.705, 0.198 | 0.945, 0.945, 0.384 |

- masked: Stemma strict 0.631, lenient 0.788; analyst strict mean 0.412 (range 0.284 to 0.810), lenient mean 0.859 (range 0.394 to 0.968)
- visible: Stemma strict 0.679, lenient 0.827; analyst strict mean 0.342 (range 0.196 to 0.705), lenient mean 0.797 (range 0.384 to 0.945)
