| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21-202610012038 | noreads | 0.195 / 0.163 / **0.178** | 0.831 / 0.695 / **0.757** | 3/4 | 1/20 | 0.95 / 0.78 (0.79; 0.70) | 250/403; 0/0 | 0.46 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.599 / 0.494 / **0.542** | 0.916 / 0.756 / **0.828** | 3/4 | 1/20 | 0.96 / 0.78 (0.79; 0.70) | 231/403; 0/0 | 0.46 |
| library-wide-22a-s22-202610012038 | noreads | 0.177 / 0.108 / **0.134** | 0.835 / 0.512 / **0.635** | 2/4 | 1/70 | 0.97 / 0.59 (0.61; 0.39) | 408/408; 0/0 | 0.02 |
| library-wide-22a-s22-202610012038 | reads | 0.662 / 0.388 / **0.489** | 0.975 / 0.571 / **0.720** | 2/4 | 0/70 | 0.99 / 0.58 (0.60; 0.39) | 363/397; 0/0 | 0.02 |
| **all** | noreads | 0.186 / 0.132 / **0.154** | 0.833 / 0.590 / **0.691** | 5/8 | 2/90 | 0.96 / 0.67 (0.69; 0.54) | 658/811; 0/0 | 0.24 |
| **all** | reads | 0.630 / 0.433 / **0.513** | 0.945 / 0.650 / **0.770** | 5/8 | 1/90 | 0.97 / 0.66 (0.68; 0.54) | 594/800; 0/0 | 0.24 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 64 | 179 | 0.31 | 0.86 | 0 / 0 |
| relapse | 0 | 62 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 76 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 3 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 22 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 13 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 63 | 175 | 0.28 | 0.78 | 0 / 0 |
| relapse | 0 | 44 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 56 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 4 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 13 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 17 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.114 | 0.589 |
| own_memory | 42 | 0.619 | 0.619 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.429 | 0.654 |
| own_memory | 42 | 0.548 | 0.548 |

