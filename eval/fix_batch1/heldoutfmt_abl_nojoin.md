| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21-202610012038 | noreads | 0.215 / 0.163 / **0.186** | 0.847 / 0.644 / **0.732** | 3/4 | 0/20 | 0.96 / 0.71 (0.72; 0.67) | 249/369; 0/0 | 0.46 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.653 / 0.415 / **0.508** | 0.947 / 0.602 / **0.736** | 3/4 | 0/20 | 0.97 / 0.61 (0.61; 0.57) | 223/313; 0/0 | 0.46 |
| library-wide-22a-s22-202610012038 | noreads | 0.177 / 0.108 / **0.134** | 0.835 / 0.512 / **0.635** | 2/4 | 1/70 | 0.97 / 0.59 (0.61; 0.39) | 408/408; 0/0 | 0.02 |
| library-wide-22a-s22-202610012038 | reads | 0.702 / 0.384 / **0.496** | 0.979 / 0.534 / **0.691** | 2/4 | 0/70 | 0.99 / 0.54 (0.55; 0.36) | 359/370; 0/0 | 0.02 |
| **all** | noreads | 0.195 / 0.132 / **0.157** | 0.841 / 0.568 / **0.678** | 5/8 | 1/90 | 0.96 / 0.64 (0.66; 0.53) | 657/777; 0/0 | 0.24 |
| **all** | reads | 0.680 / 0.397 / **0.501** | 0.964 / 0.563 / **0.711** | 5/8 | 0/90 | 0.98 / 0.57 (0.58; 0.47) | 582/683; 0/0 | 0.24 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 64 | 163 | 0.34 | 0.86 | 0 / 0 |
| relapse | 0 | 58 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 74 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 3 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 22 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 13 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 31 | 101 | 0.18 | 0.58 | 0 / 0 |
| relapse | 0 | 31 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 55 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 1 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 13 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 16 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.114 | 0.567 |
| own_memory | 42 | 0.619 | 0.619 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.392 | 0.564 |
| own_memory | 42 | 0.548 | 0.548 |

