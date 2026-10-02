| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| vineyard-mixed-20a-s23-202610012038 | noreads | 0.073 / 0.065 / **0.069** | 0.689 / 0.608 / **0.646** | 2/4 | 2/44 | 0.85 / 0.76 (0.83; 0.55) | 121/466; 0/0 | 0.35 |
| vineyard-mixed-20a-s23-202610012038 | reads | 0.609 / 0.525 / **0.564** | 0.724 / 0.625 / **0.671** | 2/4 | 3/44 | 0.86 / 0.75 (0.82; 0.50) | 107/459; 0/0 | 0.00 |
| **all** | noreads | 0.073 / 0.065 / **0.069** | 0.689 / 0.608 / **0.646** | 2/4 | 2/44 | 0.85 / 0.76 (0.83; 0.55) | 121/466; 0/0 | 0.35 |
| **all** | reads | 0.609 / 0.525 / **0.564** | 0.724 / 0.625 / **0.671** | 2/4 | 3/44 | 0.86 / 0.75 (0.82; 0.50) | 107/459; 0/0 | 0.00 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 2 | 9 | 0.11 | 0.50 | 0 / 0 |
| relapse | 0 | 2 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 16 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 10 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 10 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 9 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 2 | 9 | 0.11 | 0.50 | 0 / 0 |
| hedge_dropped | 0 | 6 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 1 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 10 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 22 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.043 | 0.603 |
| own_memory | 18 | 0.778 | 0.778 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 584 | 0.526 | 0.628 |
| own_memory | 18 | 0.500 | 0.500 |

