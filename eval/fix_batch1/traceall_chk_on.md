| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23 | dev_exports | 122 | 1 | 0.648 | 0.984 | 0.898 | 2 / 2 / 5 | 27 | 0.735 / 0.396 / 0.515 | 0.276 / 0.052 / 0.087 | n/a |
| vineyard-mixed-20a-s23 | dev_harvest | 151 | 4 | 0.377 | 0.974 | 0.934 | 0 / 4 / 0 | 39 | 0.759 / 0.293 / 0.423 | 1.000 / 0.007 / 0.013 | n/a |
| vineyard-mixed-20a-s23 | dev_distributor | 145 | 2 | 0.428 | 0.979 | 0.912 | 0 / 2 / 4 | 32 | 0.333 / 0.149 / 0.206 | 0.000 / 0.000 / 0.000 | n/a |
| vineyard-mixed-20a-s23 | dev_glass | 197 | 9 | 0.355 | 0.959 | 0.787 | 5 / 6 / 8 | 38 | 0.427 / 0.176 / 0.249 | 0.000 / 0.000 / 0.000 | n/a |
| default-12a-s2-2026093 | canary_veltrane | 106 | 3 | 0.906 | 0.991 | 0.923 | 8 / 0 / 0 | 9 | 0.657 / 0.604 / 0.629 | 0.851 / 0.874 / 0.862 | n/a |
| default-12a-s2-2026093 | canary_orrin | 147 | 1 | 0.878 | 0.986 | 1.0 | 0 / 0 / 0 | 9 | 0.727 / 0.641 / 0.681 | 0.925 / 0.938 / 0.932 | n/a |
| default-12a-s2-2026093 | canary_kestamere | 91 | 2 | 0.978 | 0.989 | 0.967 | 0 / 0 / 3 | 9 | 0.791 / 0.800 / 0.796 | 0.688 / 0.711 / 0.699 | n/a |
| default-12a-s2-2026093 | canary_quillon | 137 | 6 | 0.861 | 0.978 | 0.771 | 0 / 27 / 8 | 9 | 0.428 / 0.481 / 0.453 | 0.527 / 0.711 / 0.606 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23 | 1008 | 176 | 50 | 46 | 2 | 35 | 86 / 221 | 4 | 11.6 |
| default-12a-s2-2026093 | 698 | 40 | 11 | 7 | 0 | 6 | 55 / 62 | 67 | 132.4 |

Pooled: completeness 700/1096 = 0.639; purity 700/784 = 0.893
Pooled parent edges, trace-all: P 0.603 R 0.407 F1 0.486
Pooled parent edges, exact: P 0.710 R 0.357 F1 0.475
