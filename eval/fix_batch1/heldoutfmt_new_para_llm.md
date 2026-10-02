| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| paraphrase-12a-s11-202610010118 | noreads | 0.182 / 0.160 / **0.171** | 0.856 / 0.752 / **0.801** | 4/4 | 2/37 | 0.97 / 0.84 (0.85; 0.69) | 260/353; 0/0 | 0.08 |
| paraphrase-12a-s11-202610010118 | reads | 0.728 / 0.636 / **0.679** | 0.917 / 0.801 / **0.855** | 4/4 | 3/37 | 0.98 / 0.84 (0.85; 0.67) | 253/352; 0/0 | 0.00 |
| paraphrase-12a-s12-202610010120 | noreads | 0.217 / 0.192 / **0.204** | 0.922 / 0.818 / **0.867** | 4/4 | 1/30 | 0.98 / 0.84 (0.86; 0.64) | 365/365; 0/0 | 0.00 |
| paraphrase-12a-s12-202610010120 | reads | 0.707 / 0.618 / **0.660** | 0.951 / 0.832 / **0.887** | 4/4 | 1/30 | 0.98 / 0.83 (0.85; 0.62) | 361/361; 0/0 | 0.12 |
| **all** | noreads | 0.200 / 0.176 / **0.187** | 0.890 / 0.785 / **0.834** | 8/8 | 3/67 | 0.97 / 0.84 (0.86; 0.67) | 625/718; 0/0 | 0.04 |
| **all** | reads | 0.717 / 0.627 / **0.669** | 0.934 / 0.817 / **0.871** | 8/8 | 4/67 | 0.98 / 0.83 (0.85; 0.64) | 614/713; 0/0 | 0.06 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 47 | 0.00 | 0.00 | 0 / 0 |
| relapse | 0 | 42 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 58 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 39 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 27 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 19 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 0 | 47 | 0.00 | 0.00 | 0 / 0 |
| relapse | 0 | 34 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 35 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 22 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 18 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 39 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| key | 834 | 0.176 | 0.785 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| key | 834 | 0.627 | 0.817 |

