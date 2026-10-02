| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | dev_passengers | 133 | 1 | 0.82 | 0.992 | 0.865 | 3 / 3 / 11 | 16 | 0.462 / 0.403 / 0.430 | 0.594 / 0.425 / 0.496 | n/a |
| harbour-mixed-14a-s21- | dev_fuel | 121 | 7 | 0.711 | 0.967 | 0.905 | 0 / 6 / 3 | 14 | 0.769 / 0.583 / 0.664 | 0.714 / 0.333 / 0.455 | n/a |
| harbour-mixed-14a-s21- | dev_pier | 151 | 6 | 0.556 | 0.887 | 0.884 | 0 / 4 / 7 | 13 | 0.432 / 0.259 / 0.323 | 0.000 / 0.000 / 0.000 | n/a |
| harbour-mixed-14a-s21- | dev_rival | 117 | 1 | 0.641 | 0.932 | 0.595 | 4 / 36 / 11 | 14 | 0.145 / 0.136 / 0.140 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_loans | 207 | 2 | 0.565 | 0.966 | 0.921 | 0 / 0 / 10 | 29 | 0.392 / 0.202 / 0.266 | 0.553 / 0.446 / 0.494 | n/a |
| library-wide-22a-s22-2 | dev_ebooks | 192 | 4 | 0.682 | 0.974 | 0.873 | 0 / 4 / 15 | 30 | 0.444 / 0.330 / 0.378 | 0.595 / 0.262 / 0.364 | n/a |
| library-wide-22a-s22-2 | dev_branch | 191 | 7 | 0.435 | 0.932 | 0.847 | 0 / 3 / 12 | 26 | 0.352 / 0.171 / 0.230 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_trust | 106 | 2 | 0.415 | 0.972 | 0.346 | 9 / 64 / 10 | 26 | 0.092 / 0.079 / 0.085 | 0.000 / 0.000 / 0.000 | n/a |
| paraphrase-12a-s12-202 | canary_veltrane | 110 | 3 | 0.818 | 0.964 | 0.849 | 2 / 12 / 2 | 20 | 0.422 / 0.402 / 0.411 | 0.431 / 0.290 / 0.346 | n/a |
| paraphrase-12a-s12-202 | canary_orrin | 141 | 3 | 0.56 | 0.95 | 0.745 | 0 / 25 / 2 | 20 | 0.157 / 0.102 / 0.124 | 0.422 / 0.172 / 0.244 | n/a |
| paraphrase-12a-s12-202 | canary_kestamere | 70 | 3 | 0.757 | 0.986 | 0.5 | 0 / 51 / 2 | 17 | 0.098 / 0.149 / 0.118 | 0.424 / 0.209 / 0.280 | n/a |
| paraphrase-12a-s12-202 | canary_quillon | 117 | 1 | 0.667 | 0.957 | 0.951 | 0 / 1 / 3 | 19 | 0.506 / 0.331 / 0.400 | 0.395 / 0.288 / 0.333 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | 630 | 65 | 25 | 22 | 0 | 10 | 60 / 99 | 16 | 32.1 |
| library-wide-22a-s22-2 | 1011 | 111 | 43 | 40 | 2 | 23 | 99 / 179 | 32 | 61.3 |
| paraphrase-12a-s12-202 | 545 | 64 | 23 | 21 | 0 | 15 | 53 / 94 | 24 | 47.6 |

Pooled: completeness 1029/1656 = 0.621; purity 1029/1344 = 0.766
Pooled parent edges, trace-all: P 0.347 R 0.255 F1 0.294
Pooled parent edges, exact: P 0.526 R 0.207 F1 0.297
