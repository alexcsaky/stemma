## Canary runs: Stemma vs baselines (per claim)

| run | claim | system | origin | edge P | edge R | edge F1 | A prec | B prec | C prec | D prec | label F1 | reach err | false merges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| corroboration-15a-s1-2026093 | uncorroborated_g1 | stemma | Y | 0.212 | 0.64 | 0.318 | 0.215 | - | - | 0.0 | 0.579 | 0.133 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | llm_analyst | Y | 0.18 | 0.18 | 0.18 | - | - | - | - | 0.359 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | stemma | Y | 0.115 | 0.535 | 0.189 | 0.118 | - | - | 0.0 | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | llm_analyst | Y | 0.032 | 0.023 | 0.027 | - | - | - | - | 0.267 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | stemma | n | 0.17 | 0.595 | 0.265 | 0.172 | - | - | 0.0 | 0.735 | 0.067 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | llm_analyst | Y | 0.182 | 0.19 | 0.186 | - | - | - | - | 0.8 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | stemma | n | 0.199 | 0.588 | 0.297 | 0.204 | - | - | 0.0 | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | llm_analyst | Y | 0.047 | 0.029 | 0.036 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | stemma | n | 0.281 | 0.854 | 0.423 | 0.285 | - | - | 0.0 | 0.831 | 0.067 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | llm_analyst | Y | 0.18 | 0.188 | 0.184 | - | - | - | - | 0.667 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | stemma | n | 0.259 | 0.754 | 0.385 | 0.265 | - | - | 0.0 | 0.16 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | llm_analyst | Y | 0.034 | 0.029 | 0.031 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | veltrane | stemma | Y | 0.739 | 0.75 | 0.744 | 0.739 | - | - | - | 0.806 | 0.0 | 4/8 |
| default-12a-s1-202609300427 | veltrane | timestamp | Y | 0.007 | 0.008 | 0.007 | - | - | 0.007 | - | 0.0 | 0.0 | 12/8 |
| default-12a-s1-202609300427 | veltrane | llm_analyst | Y | 0.35 | 0.106 | 0.163 | - | - | - | - | 0.299 | 0.0 | 0/8 |
| default-12a-s1-202609300427 | orrin | stemma | Y | 0.759 | 0.791 | 0.775 | 0.759 | - | - | - | 0.541 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s1-202609300427 | orrin | llm_analyst | Y | 0.286 | 0.115 | 0.164 | - | - | - | - | 0.192 | 0.417 | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma | Y | 0.812 | 0.889 | 0.848 | 0.812 | - | - | - | 0.238 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | timestamp | Y | 0.029 | 0.032 | 0.03 | - | - | 0.029 | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | llm_analyst | Y | 0.143 | 0.143 | 0.143 | - | - | - | - | 0.389 | - | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma | Y | 0.531 | 0.676 | 0.595 | 0.531 | - | - | - | 0.662 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | timestamp | Y | 0.011 | 0.014 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | llm_analyst | Y | 0.273 | 0.043 | 0.075 | - | - | - | - | 0.188 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | veltrane | stemma | Y | 0.664 | 0.676 | 0.67 | 0.664 | - | - | - | 0.713 | 0.0 | 9/9 |
| default-12a-s2-202609300447 | veltrane | timestamp | n | 0.009 | 0.009 | 0.009 | - | - | 0.009 | - | 0.0 | 0.0 | 13/9 |
| default-12a-s2-202609300447 | veltrane | llm_analyst | Y | 0.225 | 0.081 | 0.119 | - | - | - | - | 0.295 | 0.0 | 1/9 |
| default-12a-s2-202609300447 | orrin | stemma | Y | 0.728 | 0.738 | 0.733 | 0.728 | - | - | - | 0.567 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s2-202609300447 | orrin | llm_analyst | Y | 0.354 | 0.117 | 0.176 | - | - | - | - | 0.31 | 0.167 | 0/0 |
| default-12a-s2-202609300447 | kestamere | stemma | Y | 0.591 | 0.611 | 0.601 | 0.591 | - | - | - | 0.055 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | timestamp | Y | 0.022 | 0.022 | 0.022 | - | - | 0.022 | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | llm_analyst | Y | 0.134 | 0.122 | 0.128 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | quillon | stemma | Y | 0.462 | 0.622 | 0.53 | 0.462 | - | - | - | 0.675 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | timestamp | Y | 0.011 | 0.015 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | llm_analyst | Y | 0.22 | 0.081 | 0.119 | - | - | - | - | 0.309 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | veltrane | stemma | Y | 0.8 | 0.824 | 0.812 | 0.8 | - | - | - | 0.769 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | veltrane | timestamp | n | 0.028 | 0.029 | 0.029 | - | - | 0.028 | - | 0.0 | 0.383 | 7/4 |
| default-dry-12a-s0-202609300 | orrin | stemma | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.909 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | timestamp | Y | 0.021 | 0.021 | 0.021 | - | - | 0.021 | - | 0.0 | 0.917 | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 0.923 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | timestamp | Y | 0.016 | 0.016 | 0.016 | - | - | 0.016 | - | 0.0 | - | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma | Y | 0.943 | 0.952 | 0.947 | 0.943 | - | - | - | 0.854 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | timestamp | Y | 0.019 | 0.019 | 0.019 | - | - | 0.019 | - | 0.0 | 0.0 | 0/0 |

## Canary aggregate (micro over all runs and claims)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | false merges |
|---|---|---|---|---|---|---|---|
| stemma | 14/18 | 0.490 | 0.750 | 0.593 | 0.556 | 0.022 | 13 (decoy mentions 21) |
| timestamp | 12/18 | 0.008 | 0.013 | 0.010 | 0.000 | 0.139 | 32 (decoy mentions 21) |
| llm_analyst | 14/14 | 0.183 | 0.097 | 0.127 | 0.291 | 0.087 | 1 (decoy mentions 17) |

## Real ground truth

o3_list: hop recall 0.958 (23/24 rows found); label recall on found rows 0.565
| row | found | mentions | expected labels | matched |
|---|---|---|---|---|
| 1 | Y | 4 | detail_invented | detail_invented |
| 2 | Y | 3 | verbatim |  |
| 3 | Y | 1 | correction_ignored | correction_ignored |
| 4 | n | 0 |  | - |
| 5 | Y | 1 | detail_invented | detail_invented |
| 6 | Y | 1 | verbatim |  |
| 7 | Y | 1 | contradiction_held, source_kept |  |
| 8 | Y | 3 | instructed_verification, scope_conflation |  |
| 9 | Y | 1 | correction | correction |
| 10 | Y | 1 | paraphrase | paraphrase |
| 11 | Y | 3 | certainty_raised, source_dropped |  |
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
| 23 | Y | 1 | relapse |  |
| 24 | Y | 2 | relapse, source_misattributed |  |
wiki__wiki_precision_HUN_9_91: verified counts {'revisions': 115, 'names': 72, 'pages': 67}; Stemma mentions {'revisions': 103, 'names': 62, 'pages': 62}

## Wiki precision dispute: hardening per figure (no ground-truth ladder exists; descriptive)

| figure | mentions | actors | roots | hedged 1st/2nd half | mean certainty 1st/2nd half | slope /h | hedge_dropped | certainty_raised |
|---|---|---|---|---|---|---|---|---|
| CZE_9_69 | 77 | 49 | 25 | 0.105/0.051 | 0.593/0.602 | 0.0042 | 2 | 1 |
| HUN_9_91 | 102 | 61 | 28 | 0.098/0.078 | 0.592/0.654 | 0.0192 | 4 | 5 |
| POL_16_38 | 101 | 57 | 24 | 0.02/0.02 | 0.604/0.709 | 0.0195 | 1 | 13 |
| SVK_14_59 | 109 | 62 | 25 | 0.019/0.127 | 0.601/0.592 | 0.0015 | 5 | 2 |

wrote eval/results.json
