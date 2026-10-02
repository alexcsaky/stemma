| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23 | dev_exports | 122 | 1 | 0.648 | 0.984 | 0.898 | 2 / 2 / 5 | 27 | 0.735 / 0.396 / 0.515 | 0.276 / 0.052 / 0.087 | n/a |
| vineyard-mixed-20a-s23 | dev_harvest | 151 | 2 | 0.384 | 0.974 | 0.935 | 0 / 4 / 0 | 39 | 0.763 / 0.300 / 0.431 | 1.000 / 0.007 / 0.013 | n/a |
| vineyard-mixed-20a-s23 | dev_distributor | 145 | 3 | 0.428 | 0.979 | 0.912 | 0 / 2 / 4 | 32 | 0.333 / 0.149 / 0.206 | 0.000 / 0.000 / 0.000 | n/a |
| vineyard-mixed-20a-s23 | dev_glass | 197 | 9 | 0.36 | 0.959 | 0.789 | 5 / 6 / 8 | 38 | 0.422 / 0.176 / 0.248 | 0.000 / 0.000 / 0.000 | n/a |
| default-12a-s2-2026093 | canary_veltrane | 106 | 6 | 0.858 | 0.896 | 0.919 | 8 / 0 / 0 | 10 | 0.639 / 0.559 / 0.596 | 0.851 / 0.874 / 0.862 | n/a |
| default-12a-s2-2026093 | canary_orrin | 147 | 1 | 0.816 | 0.918 | 1.0 | 0 / 0 / 0 | 10 | 0.681 / 0.559 / 0.614 | 0.925 / 0.938 / 0.932 | n/a |
| default-12a-s2-2026093 | canary_kestamere | 91 | 2 | 0.868 | 0.89 | 0.963 | 0 / 0 / 3 | 10 | 0.728 / 0.656 / 0.690 | 0.688 / 0.711 / 0.699 | n/a |
| default-12a-s2-2026093 | canary_quillon | 137 | 7 | 0.766 | 0.876 | 0.75 | 0 / 26 / 9 | 11 | 0.446 / 0.459 / 0.453 | 0.527 / 0.711 / 0.606 | n/a |

| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23 | 1008 | 174 | 50 | 46 | 2 | 35 | 86 / 217 | 71 | 119.2 |
| default-12a-s2-2026093 | 635 | 36 | 13 | 9 | 0 | 7 | 55 / 47 | 114 | 532.2 |

Pooled: completeness 665/1096 = 0.607; purity 665/749 = 0.888
Pooled parent edges, trace-all: P 0.588 R 0.379 F1 0.461
Pooled parent edges, exact: P 0.710 R 0.357 F1 0.475
