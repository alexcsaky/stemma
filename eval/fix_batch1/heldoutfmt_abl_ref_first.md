| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21-202610012038 | noreads | 0.170 / 0.154 / **0.161** | 0.748 / 0.677 / **0.711** | 3/4 | 3/20 | 0.88 / 0.79 (0.79; 0.75) | 327/408; 0/0 | 0.46 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.516 / 0.453 / **0.482** | 0.791 / 0.695 / **0.740** | 3/4 | 3/20 | 0.90 / 0.78 (0.79; 0.73) | 294/405; 0/0 | 0.46 |
| library-wide-22a-s22-202610012038 | noreads | 0.147 / 0.111 / **0.127** | 0.730 / 0.553 / **0.629** | 2/4 | 1/70 | 0.86 / 0.65 (0.66; 0.50) | 447/447; 0/0 | 0.02 |
| library-wide-22a-s22-202610012038 | reads | 0.595 / 0.426 / **0.497** | 0.849 / 0.608 / **0.708** | 2/4 | 0/70 | 0.89 / 0.63 (0.64; 0.48) | 399/434; 0/0 | 0.05 |
| **all** | noreads | 0.157 / 0.129 / **0.142** | 0.738 / 0.606 / **0.666** | 5/8 | 4/90 | 0.87 / 0.71 (0.72; 0.62) | 774/855; 0/0 | 0.24 |
| **all** | reads | 0.557 / 0.437 / **0.490** | 0.821 / 0.645 / **0.722** | 5/8 | 3/90 | 0.90 / 0.69 (0.71; 0.60) | 693/839; 0/0 | 0.25 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 64 | 177 | 0.23 | 0.62 | 0 / 0 |
| relapse | 0 | 112 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 80 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 6 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 24 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 13 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 63 | 194 | 0.24 | 0.75 | 0 / 0 |
| relapse | 0 | 85 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 56 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 9 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 13 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 15 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.111 | 0.606 |
| own_memory | 42 | 0.619 | 0.619 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.433 | 0.648 |
| own_memory | 42 | 0.548 | 0.548 |

