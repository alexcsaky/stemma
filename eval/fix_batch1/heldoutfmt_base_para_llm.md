| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| paraphrase-12a-s11-202610010118 | noreads | 0.177 / 0.148 / **0.161** | 0.863 / 0.721 / **0.786** | 4/4 | 2/37 | 0.97 / 0.79 (0.81; 0.64) | 260/334; 0/0 | 0.08 |
| paraphrase-12a-s11-202610010118 | reads | 0.720 / 0.600 / **0.654** | 0.918 / 0.765 / **0.834** | 3/4 | 1/37 | 0.98 / 0.80 (0.81; 0.67) | 249/336; 0/0 | 0.00 |
| paraphrase-12a-s12-202610010120 | noreads | 0.213 / 0.190 / **0.201** | 0.918 / 0.818 / **0.865** | 4/4 | 2/30 | 0.97 / 0.84 (0.86; 0.64) | 365/365; 0/0 | 0.00 |
| paraphrase-12a-s12-202610010120 | reads | 0.708 / 0.621 / **0.662** | 0.951 / 0.834 / **0.889** | 4/4 | 1/30 | 0.98 / 0.84 (0.86; 0.62) | 362/362; 0/0 | 0.21 |
| **all** | noreads | 0.196 / 0.169 / **0.181** | 0.892 / 0.770 / **0.826** | 8/8 | 4/67 | 0.97 / 0.82 (0.84; 0.64) | 625/699; 0/0 | 0.04 |
| **all** | reads | 0.714 / 0.610 / **0.658** | 0.935 / 0.800 / **0.862** | 7/8 | 2/67 | 0.98 / 0.82 (0.83; 0.64) | 611/698; 0/0 | 0.10 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 43 | 0.00 | 0.00 | 0 / 0 |
| relapse | 0 | 42 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 56 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 38 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 27 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 19 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 47 | 0.00 | 0.00 | 0 / 0 |
| relapse | 0 | 26 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 37 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 22 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 17 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 36 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| key | 834 | 0.169 | 0.770 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| key | 834 | 0.610 | 0.800 |

