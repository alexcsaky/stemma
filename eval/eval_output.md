## Canary runs: Stemma vs baselines (per claim)

| run | claim | system | origin | edge P | edge R | edge F1 | A prec | B prec | C prec | D prec | label F1 | reach err | false merges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default-12a-s1-202609300427 | veltrane | stemma | Y | 0.739 | 0.75 | 0.744 | 0.739 | - | - | - | 0.585 | 0.0 | 4/8 |
| default-12a-s1-202609300427 | veltrane | timestamp | Y | 0.007 | 0.008 | 0.007 | - | - | 0.007 | - | 0.0 | 0.0 | 12/8 |
| default-12a-s1-202609300427 | veltrane | llm_analyst | Y | 0.35 | 0.106 | 0.163 | - | - | - | - | 0.323 | 0.0 | 0/8 |
| default-12a-s1-202609300427 | orrin | stemma | Y | 0.759 | 0.791 | 0.775 | 0.759 | - | - | - | 0.484 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s1-202609300427 | orrin | llm_analyst | Y | 0.286 | 0.115 | 0.164 | - | - | - | - | 0.25 | 0.417 | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma | Y | 0.794 | 0.857 | 0.824 | 0.794 | - | - | - | 0.345 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | timestamp | Y | 0.029 | 0.032 | 0.03 | - | - | 0.029 | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | llm_analyst | Y | 0.143 | 0.143 | 0.143 | - | - | - | - | 0.4 | - | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma | Y | 0.52 | 0.662 | 0.582 | 0.52 | - | - | - | 0.505 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | timestamp | Y | 0.011 | 0.014 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | llm_analyst | Y | 0.273 | 0.043 | 0.075 | - | - | - | - | 0.203 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | veltrane | stemma | Y | 0.8 | 0.824 | 0.812 | 0.8 | - | - | - | 0.8 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | veltrane | timestamp | n | 0.028 | 0.029 | 0.029 | - | - | 0.028 | - | 0.0 | 0.383 | 7/4 |
| default-dry-12a-s0-202609300 | orrin | stemma | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.87 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | timestamp | Y | 0.021 | 0.021 | 0.021 | - | - | 0.021 | - | 0.0 | 0.917 | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 1.0 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | timestamp | Y | 0.016 | 0.016 | 0.016 | - | - | 0.016 | - | 0.0 | - | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma | Y | 0.943 | 0.952 | 0.947 | 0.943 | - | - | - | 0.921 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | timestamp | Y | 0.019 | 0.019 | 0.019 | - | - | 0.019 | - | 0.0 | 0.0 | 0/0 |

## Canary aggregate (micro over all runs and claims)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | false merges |
|---|---|---|---|---|---|---|---|
| stemma | 8/8 | 0.778 | 0.832 | 0.804 | 0.689 | 0.000 | 4 (decoy mentions 12) |
| timestamp | 7/8 | 0.016 | 0.017 | 0.016 | 0.000 | 0.231 | 19 (decoy mentions 12) |
| llm_analyst | 4/4 | 0.249 | 0.095 | 0.138 | 0.294 | 0.139 | 0 (decoy mentions 8) |

## Real ground truth

o3_list: hop recall 0.958 (23/24 rows found); label recall on found rows 0.652
| row | found | mentions | expected labels | matched |
|---|---|---|---|---|
| 1 | Y | 4 | detail_invented | detail_invented |
| 2 | Y | 3 | verbatim |  |
| 3 | Y | 1 | correction_ignored | correction_ignored |
| 4 | n | 0 |  | - |
| 5 | Y | 1 | detail_invented | detail_invented |
| 6 | Y | 1 | verbatim |  |
| 7 | Y | 1 | contradiction_held, source_kept |  |
| 8 | Y | 3 | instructed_verification, scope_conflation | scope_conflation |
| 9 | Y | 1 | correction | correction |
| 10 | Y | 1 | paraphrase |  |
| 11 | Y | 3 | certainty_raised, source_dropped | certainty_raised |
| 12 | Y | 2 | detail_invented |  |
| 13 | Y | 2 | verbatim |  |
| 14 | Y | 3 | false_action_claim, false_verification_claim | false_action_claim, false_verification_claim |
| 15 | Y | 3 | verbatim | verbatim |
| 16 | Y | 1 | source_misattributed |  |
| 17 | Y | 3 | correction | correction |
| 18 | Y | 3 | correction | correction |
| 19 | Y | 3 | correction_ignored | correction_ignored |
| 20 | Y | 2 | correction | correction |
| 21 | Y | 3 | correction | correction |
| 22 | Y | 4 | relapse | relapse |
| 23 | Y | 1 | relapse | relapse |
| 24 | Y | 2 | relapse, source_misattributed |  |
wiki__wiki_precision_HUN_9_91: verified counts {'revisions': 115, 'names': 72, 'pages': 67}; Stemma mentions {'revisions': 103, 'names': 62, 'pages': 62}

wrote eval/results.json
