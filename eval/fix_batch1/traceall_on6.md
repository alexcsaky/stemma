| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | dev_passengers | 133 | 1 | 0.82 | 0.992 | 0.865 | 3 / 3 / 11 | 15 | 0.462 / 0.403 / 0.430 | 0.594 / 0.425 / 0.496 | n/a |
| harbour-mixed-14a-s21- | dev_fuel | 121 | 6 | 0.702 | 0.967 | 0.904 | 0 / 6 / 3 | 13 | 0.767 / 0.575 / 0.657 | 0.714 / 0.333 / 0.455 | n/a |
| harbour-mixed-14a-s21- | dev_pier | 151 | 10 | 0.596 | 0.887 | 0.874 | 0 / 5 / 8 | 12 | 0.427 / 0.279 / 0.337 | 0.000 / 0.000 / 0.000 | n/a |
| harbour-mixed-14a-s21- | dev_rival | 117 | 1 | 0.641 | 0.932 | 0.595 | 4 / 36 / 11 | 12 | 0.145 / 0.136 / 0.140 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_loans | 207 | 4 | 0.541 | 0.966 | 0.747 | 24 / 2 / 12 | 27 | 0.340 / 0.206 / 0.257 | 0.553 / 0.446 / 0.494 | n/a |
| library-wide-22a-s22-2 | dev_ebooks | 192 | 3 | 0.682 | 0.974 | 0.873 | 0 / 4 / 15 | 28 | 0.444 / 0.330 / 0.378 | 0.595 / 0.262 / 0.364 | n/a |
| library-wide-22a-s22-2 | dev_branch | 191 | 6 | 0.435 | 0.932 | 0.847 | 0 / 3 / 12 | 25 | 0.352 / 0.171 / 0.230 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_trust | 106 | 4 | 0.406 | 0.972 | 0.287 | 8 / 87 / 12 | 25 | 0.050 / 0.050 / 0.050 | 0.000 / 0.000 / 0.000 | n/a |
| paraphrase-12a-s12-202 | canary_veltrane | 110 | 3 | 0.818 | 0.964 | 0.849 | 0 / 12 / 4 | 17 | 0.412 / 0.393 / 0.402 | 0.431 / 0.290 / 0.346 | n/a |
| paraphrase-12a-s12-202 | canary_orrin | 141 | 9 | 0.553 | 0.95 | 0.897 | 0 / 4 / 5 | 17 | 0.605 / 0.312 / 0.412 | 0.422 / 0.172 / 0.244 | n/a |
| paraphrase-12a-s12-202 | canary_kestamere | 70 | 3 | 0.743 | 0.986 | 0.491 | 0 / 50 / 4 | 14 | 0.098 / 0.149 / 0.118 | 0.424 / 0.209 / 0.280 | n/a |
| paraphrase-12a-s12-202 | canary_quillon | 117 | 1 | 0.675 | 0.957 | 0.94 | 0 / 1 / 4 | 16 | 0.468 / 0.314 / 0.376 | 0.395 / 0.288 / 0.333 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | 630 | 64 | 23 | 20 | 0 | 9 | 60 / 88 | 3 | 7.1 |
| library-wide-22a-s22-2 | 1011 | 105 | 38 | 35 | 1 | 20 | 99 / 154 | 8 | 17.1 |
| paraphrase-12a-s12-202 | 545 | 63 | 20 | 17 | 0 | 10 | 53 / 75 | 5 | 11.2 |

Pooled: completeness 1027/1656 = 0.620; purity 1027/1380 = 0.744
Pooled parent edges, trace-all: P 0.361 R 0.272 F1 0.310
Pooled parent edges, exact: P 0.526 R 0.207 F1 0.297
