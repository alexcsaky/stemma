| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21-202610012038 | noreads | 0.170 / 0.150 / **0.159** | 0.749 / 0.659 / **0.702** | 3/4 | 2/20 | 0.89 / 0.77 (0.77; 0.75) | 274/397; 0/0 | 0.46 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.553 / 0.378 / **0.449** | 0.804 / 0.549 / **0.653** | 3/4 | 2/20 | 0.91 / 0.61 (0.61; 0.60) | 214/317; 0/0 | 0.46 |
| library-wide-22a-s22-202610012038 | noreads | 0.146 / 0.111 / **0.126** | 0.728 / 0.553 / **0.629** | 2/4 | 1/70 | 0.86 / 0.65 (0.66; 0.50) | 447/447; 0/0 | 0.02 |
| library-wide-22a-s22-202610012038 | reads | 0.620 / 0.425 / **0.504** | 0.844 / 0.578 / **0.686** | 2/4 | 0/70 | 0.88 / 0.60 (0.61; 0.48) | 395/412; 0/0 | 0.05 |
| **all** | noreads | 0.157 / 0.128 / **0.141** | 0.738 / 0.599 / **0.661** | 5/8 | 3/90 | 0.87 / 0.70 (0.71; 0.62) | 721/844; 0/0 | 0.24 |
| **all** | reads | 0.591 / 0.405 / **0.481** | 0.827 / 0.566 / **0.672** | 5/8 | 2/90 | 0.89 / 0.60 (0.61; 0.54) | 609/729; 0/0 | 0.25 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 64 | 178 | 0.22 | 0.62 | 0 / 0 |
| relapse | 0 | 108 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 78 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 6 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 24 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 13 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 31 | 111 | 0.14 | 0.52 | 0 / 0 |
| relapse | 0 | 72 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 56 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 6 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 13 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 14 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.109 | 0.597 |
| own_memory | 42 | 0.643 | 0.643 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.399 | 0.566 |
| own_memory | 42 | 0.571 | 0.571 |

