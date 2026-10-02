| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23-202610012038 | noreads | 0.109 / 0.035 / **0.053** | 0.667 / 0.213 / **0.322** | 2/4 | 1/44 | 0.84 / 0.27 (0.28; 0.23) | 121/162; 0/0 | 0.35 |
| vineyard-mixed-20a-s23-202610012038 | reads | 0.650 / 0.176 / **0.277** | 0.859 / 0.233 / **0.366** | 2/4 | 0/44 | 0.89 / 0.24 (0.26; 0.19) | 112/145; 0/0 | 0.00 |
| **all** | noreads | 0.109 / 0.035 / **0.053** | 0.667 / 0.213 / **0.322** | 2/4 | 1/44 | 0.84 / 0.27 (0.28; 0.23) | 121/162; 0/0 | 0.35 |
| **all** | reads | 0.650 / 0.176 / **0.277** | 0.859 / 0.233 / **0.366** | 2/4 | 0/44 | 0.89 / 0.24 (0.26; 0.19) | 112/145; 0/0 | 0.00 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 5 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 1 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 4 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 1 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 1 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 7 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.021 | 0.204 |
| own_memory | 18 | 0.500 | 0.500 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.170 | 0.228 |
| own_memory | 18 | 0.389 | 0.389 |

