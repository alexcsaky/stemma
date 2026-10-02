| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | dev_passengers | 133 | 1 | 0.729 | 0.992 | 0.851 | 3 / 3 / 11 | 22 | 0.400 / 0.313 / 0.351 | 0.594 / 0.425 / 0.496 | n/a |
| harbour-mixed-14a-s21- | dev_fuel | 121 | 10 | 0.587 | 0.967 | 1.0 | 0 / 0 / 0 | 20 | 0.700 / 0.408 / 0.516 | 0.714 / 0.333 / 0.455 | n/a |
| harbour-mixed-14a-s21- | dev_pier | 151 | 6 | 0.517 | 0.887 | 0.897 | 0 / 2 / 7 | 19 | 0.450 / 0.245 / 0.317 | 0.000 / 0.000 / 0.000 | n/a |
| harbour-mixed-14a-s21- | dev_rival | 117 | 3 | 0.615 | 0.932 | 0.911 | 3 / 2 / 2 | 20 | 0.400 / 0.240 / 0.300 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_loans | 207 | 4 | 0.493 | 0.966 | 0.936 | 0 / 0 / 7 | 36 | 0.385 / 0.172 / 0.237 | 0.553 / 0.446 / 0.494 | n/a |
| library-wide-22a-s22-2 | dev_ebooks | 192 | 2 | 0.651 | 0.974 | 0.906 | 0 / 3 / 10 | 37 | 0.477 / 0.330 / 0.390 | 0.595 / 0.262 / 0.364 | n/a |
| library-wide-22a-s22-2 | dev_branch | 191 | 4 | 0.346 | 0.932 | 0.606 | 0 / 36 / 7 | 32 | 0.048 / 0.027 / 0.034 | 0.000 / 0.000 / 0.000 | n/a |
| library-wide-22a-s22-2 | dev_trust | 106 | 3 | 0.368 | 0.972 | 0.32 | 8 / 67 / 8 | 31 | 0.061 / 0.050 / 0.055 | 0.000 / 0.000 / 0.000 | n/a |
| paraphrase-12a-s12-202 | canary_veltrane | 110 | 1 | 0.809 | 0.964 | 0.927 | 0 / 3 / 4 | 17 | 0.522 / 0.449 / 0.482 | 0.431 / 0.290 / 0.346 | n/a |
| paraphrase-12a-s12-202 | canary_orrin | 141 | 1 | 0.482 | 0.95 | 0.708 | 0 / 24 / 4 | 21 | 0.120 / 0.070 / 0.088 | 0.422 / 0.172 / 0.244 | n/a |
| paraphrase-12a-s12-202 | canary_kestamere | 70 | 9 | 0.743 | 0.986 | 0.945 | 0 / 1 / 2 | 14 | 0.596 / 0.463 / 0.521 | 0.424 / 0.209 / 0.280 | n/a |
| paraphrase-12a-s12-202 | canary_quillon | 117 | 2 | 0.675 | 0.957 | 0.963 | 0 / 0 / 3 | 16 | 0.500 / 0.331 / 0.398 | 0.395 / 0.288 / 0.333 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21- | 630 | 92 | 33 | 29 | 0 | 14 | 60 / 102 | 17 | 29.6 |
| library-wide-22a-s22-2 | 1011 | 144 | 52 | 49 | 1 | 26 | 99 / 172 | 25 | 45.2 |
| paraphrase-12a-s12-202 | 545 | 84 | 25 | 22 | 1 | 13 | 53 / 84 | 14 | 30.9 |

Pooled: completeness 938/1656 = 0.566; purity 938/1158 = 0.810
Pooled parent edges, trace-all: P 0.365 R 0.232 F1 0.284
Pooled parent edges, exact: P 0.526 R 0.207 F1 0.297
