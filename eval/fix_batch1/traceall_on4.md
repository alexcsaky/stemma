| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | dev_passengers | 133 | 1 | 0.729 | 0.992 | 0.89 | 1 / 2 / 9 | 22 | 0.440 / 0.328 / 0.376 | 0.594 / 0.425 / 0.496 | n/a |
| harbour-mixed-14a-s21- | dev_fuel | 121 | 7 | 0.686 | 0.967 | 0.902 | 0 / 6 / 3 | 20 | 0.739 / 0.542 / 0.625 | 0.714 / 0.333 / 0.455 | n/a |
| harbour-mixed-14a-s21- | dev_pier | 151 | 11 | 0.53 | 0.887 | 0.889 | 0 / 3 / 7 | 17 | 0.422 / 0.238 / 0.304 | 0.000 / 0.000 / 0.000 | n/a |
| harbour-mixed-14a-s21- | dev_rival | 117 | 1 | 0.59 | 0.932 | 0.633 | 3 / 28 / 9 | 18 | 0.180 / 0.144 / 0.160 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_loans | 207 | 1 | 0.71 | 0.966 | 0.795 | 24 / 2 / 12 | 27 | 0.438 / 0.330 / 0.377 | 0.553 / 0.446 / 0.494 | n/a |
| library-wide-22a-s22-2 | dev_ebooks | 192 | 3 | 0.661 | 0.974 | 0.882 | 0 / 3 / 14 | 28 | 0.467 / 0.335 / 0.390 | 0.595 / 0.262 / 0.364 | n/a |
| library-wide-22a-s22-2 | dev_branch | 191 | 1 | 0.518 | 0.932 | 0.535 | 0 / 74 / 12 | 25 | 0.068 / 0.064 / 0.066 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_trust | 106 | 1 | 0.519 | 0.972 | 0.297 | 11 / 107 / 12 | 25 | 0.062 / 0.079 / 0.070 | 0.000 / 0.000 / 0.000 | n/a |
| paraphrase-12a-s12-202 | canary_veltrane | 110 | 2 | 0.791 | 0.964 | 0.926 | 0 / 3 / 4 | 17 | 0.533 / 0.449 / 0.487 | 0.431 / 0.290 / 0.346 | n/a |
| paraphrase-12a-s12-202 | canary_orrin | 141 | 10 | 0.546 | 0.95 | 0.939 | 0 / 3 / 2 | 18 | 0.608 / 0.306 / 0.407 | 0.422 / 0.172 / 0.244 | n/a |
| paraphrase-12a-s12-202 | canary_kestamere | 70 | 9 | 0.743 | 0.986 | 0.945 | 0 / 1 / 2 | 14 | 0.596 / 0.463 / 0.521 | 0.424 / 0.209 / 0.280 | n/a |
| paraphrase-12a-s12-202 | canary_quillon | 117 | 1 | 0.667 | 0.957 | 0.963 | 0 / 0 / 3 | 16 | 0.494 / 0.322 / 0.390 | 0.395 / 0.288 / 0.333 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | 630 | 84 | 32 | 29 | 0 | 13 | 60 / 115 | 30 | 47.7 |
| library-wide-22a-s22-2 | 1011 | 130 | 41 | 39 | 2 | 21 | 99 / 191 | 45 | 71.9 |
| paraphrase-12a-s12-202 | 545 | 76 | 22 | 18 | 1 | 11 | 53 / 94 | 24 | 45.6 |

Pooled: completeness 1051/1656 = 0.635; purity 1051/1411 = 0.745
Pooled parent edges, trace-all: P 0.368 R 0.284 F1 0.321
Pooled parent edges, exact: P 0.526 R 0.207 F1 0.297
