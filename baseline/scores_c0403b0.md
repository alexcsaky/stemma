| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.388 / 0.074 / **0.125** | 0.647 / 0.124 / **0.208** | 4/4 | 0/15 | 1.00 / 0.20 (0.31; 0.09) | 74/76; 4/9 | 0.17 |
| s1-para | reads | 0.350 / 0.063 / **0.107** | 0.988 / 0.178 / **0.302** | 4/4 | 0/15 | 1.00 / 0.19 (0.30; 0.08) | 72/73; 4/7 | 0.08 |
| s2-nonum | noreads | 0.078 / 0.024 / **0.037** | 0.300 / 0.093 / **0.142** | 1/4 | 1/1 | 0.99 / 0.31 (0.33; 0.16) | 148/180; 0/0 | 0.75 |
| s2-nonum | reads | 0.317 / 0.111 / **0.164** | 0.990 / 0.345 / **0.512** | 2/4 | 0/1 | 1.00 / 0.35 (0.37; 0.19) | 196/202; 0/0 | 0.75 |
| s3-m20 | noreads | 0.122 / 0.078 / **0.095** | 0.233 / 0.149 / **0.182** | 4/5 | 0/1 | 1.00 / 0.63 (0.65; 0.54) | 544/557; 0/0 | 1.00 |
| s3-m20 | reads | 0.317 / 0.202 / **0.247** | 1.000 / 0.638 / **0.779** | 4/5 | 0/1 | 1.00 / 0.64 (0.65; 0.54) | 554/558; 0/0 | 1.00 |
| **all** | noreads | 0.140 / 0.061 / **0.085** | 0.291 / 0.126 / **0.176** | 9/13 | 1/17 | 1.00 / 0.43 (0.49; 0.21) | 766/813; 4/9 | 0.52 |
| **all** | reads | 0.320 / 0.142 / **0.196** | 0.996 / 0.441 / **0.611** | 10/13 | 0/17 | 1.00 / 0.44 (0.51; 0.21) | 822/833; 4/7 | 0.48 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 11 | 140 | 0.07 | 0.91 | 0 / 0 |
| relapse | 34 | 16 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 16 | 59 | 0.03 | 0.12 | 1 / 3 |
| number_drift | 23 | 1 | 0.00 | 0.00 | 0 / 2 |
| source_dropped | 48 | 23 | 0.17 | 0.08 | 1 / 3 |
| detail_invented | 1 | 32 | 0.03 | 1.00 | 1 / 1 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 13 | 138 | 0.07 | 0.77 | 0 / 0 |
| relapse | 37 | 12 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 16 | 55 | 0.02 | 0.06 | 1 / 3 |
| number_drift | 23 | 2 | 0.00 | 0.00 | 0 / 2 |
| source_dropped | 49 | 27 | 0.07 | 0.04 | 2 / 3 |
| detail_invented | 1 | 64 | 0.02 | 1.00 | 1 / 1 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| self_report | 1639 | 0.064 | 0.134 |
| annotator_most_recent_seen | 147 | 0.020 | 0.027 |
| fallback_most_recent | 103 | 0.010 | 0.097 |
| planted | 9 | 0.667 | 0.667 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| self_report | 1639 | 0.126 | 0.461 |
| annotator_most_recent_seen | 147 | 0.279 | 0.299 |
| fallback_most_recent | 103 | 0.136 | 0.301 |
| planted | 9 | 0.778 | 0.778 |

