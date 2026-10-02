| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | dev_passengers | 133 | 1 | 0.82 | 0.992 | 0.865 | 3 / 3 / 11 | 15 | 0.462 / 0.403 / 0.430 | 0.594 / 0.425 / 0.496 | n/a |
| harbour-mixed-14a-s21- | dev_fuel | 121 | 6 | 0.711 | 0.967 | 0.905 | 0 / 6 / 3 | 13 | 0.769 / 0.583 / 0.664 | 0.714 / 0.333 / 0.455 | n/a |
| harbour-mixed-14a-s21- | dev_pier | 151 | 10 | 0.596 | 0.887 | 0.874 | 0 / 5 / 8 | 12 | 0.427 / 0.279 / 0.337 | 0.000 / 0.000 / 0.000 | n/a |
| harbour-mixed-14a-s21- | dev_rival | 117 | 1 | 0.641 | 0.932 | 0.595 | 4 / 36 / 11 | 12 | 0.145 / 0.136 / 0.140 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_loans | 207 | 1 | 0.71 | 0.966 | 0.795 | 24 / 2 / 12 | 25 | 0.438 / 0.330 / 0.377 | 0.553 / 0.446 / 0.494 | n/a |
| library-wide-22a-s22-2 | dev_ebooks | 192 | 3 | 0.682 | 0.974 | 0.873 | 0 / 4 / 15 | 26 | 0.444 / 0.330 / 0.378 | 0.595 / 0.262 / 0.364 | n/a |
| library-wide-22a-s22-2 | dev_branch | 191 | 1 | 0.518 | 0.932 | 0.535 | 0 / 74 / 12 | 23 | 0.068 / 0.064 / 0.066 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_trust | 106 | 1 | 0.519 | 0.972 | 0.297 | 11 / 107 / 12 | 23 | 0.062 / 0.079 / 0.070 | 0.000 / 0.000 / 0.000 | n/a |
| paraphrase-12a-s12-202 | canary_veltrane | 110 | 3 | 0.827 | 0.964 | 0.835 | 2 / 12 / 4 | 15 | 0.413 / 0.402 / 0.408 | 0.431 / 0.290 / 0.346 | n/a |
| paraphrase-12a-s12-202 | canary_orrin | 141 | 3 | 0.56 | 0.95 | 0.725 | 0 / 26 / 4 | 15 | 0.154 / 0.102 / 0.123 | 0.422 / 0.172 / 0.244 | n/a |
| paraphrase-12a-s12-202 | canary_kestamere | 70 | 3 | 0.757 | 0.986 | 0.486 | 0 / 52 / 4 | 12 | 0.096 / 0.149 / 0.117 | 0.424 / 0.209 / 0.280 | n/a |
| paraphrase-12a-s12-202 | canary_quillon | 117 | 1 | 0.675 | 0.957 | 0.878 | 6 / 1 / 4 | 14 | 0.452 / 0.322 / 0.376 | 0.395 / 0.288 / 0.333 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | 630 | 62 | 23 | 20 | 0 | 9 | 60 / 85 | 0 | 1.5 |
| library-wide-22a-s22-2 | 1011 | 100 | 36 | 34 | 1 | 20 | 99 / 147 | 0 | 2.3 |
| paraphrase-12a-s12-202 | 545 | 58 | 18 | 16 | 0 | 11 | 53 / 70 | 0 | 1.3 |

Pooled: completeness 1094/1656 = 0.661; purity 1094/1572 = 0.696
Pooled parent edges, trace-all: P 0.304 R 0.262 F1 0.281
Pooled parent edges, exact: P 0.526 R 0.207 F1 0.297
