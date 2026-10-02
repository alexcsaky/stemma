| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23-202610012038 | noreads | 0.085 / 0.007 / **0.012** | 0.404 / 0.032 / **0.059** | 2/4 | 0/44 | 0.65 / 0.05 (0.05; 0.05) | 5/30; 0/0 | 0.38 |
| vineyard-mixed-20a-s23-202610012038 | reads | 0.423 / 0.037 / **0.067** | 0.654 / 0.056 / **0.104** | 2/4 | 0/44 | 0.79 / 0.07 (0.08; 0.06) | 5/41; 0/0 | 0.03 |
| **all** | noreads | 0.085 / 0.007 / **0.012** | 0.404 / 0.032 / **0.059** | 2/4 | 0/44 | 0.65 / 0.05 (0.05; 0.05) | 5/30; 0/0 | 0.38 |
| **all** | reads | 0.423 / 0.037 / **0.067** | 0.654 / 0.056 / **0.104** | 2/4 | 0/44 | 0.79 / 0.07 (0.08; 0.06) | 5/41; 0/0 | 0.03 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 7 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 5 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 4 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 7 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 7 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.000 | 0.026 |
| own_memory | 18 | 0.222 | 0.222 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.033 | 0.053 |
| own_memory | 18 | 0.167 | 0.167 |

