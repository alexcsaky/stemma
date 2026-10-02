| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| harbour-mixed-14a-s21-202610012038 | noreads | 0.151 / 0.132 / **0.141** | 0.766 / 0.669 / **0.714** | 4/4 | 4/20 | 0.91 / 0.80 (0.81; 0.71) | 144/414; 0/0 | 0.46 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.546 / 0.478 / **0.510** | 0.825 / 0.722 / **0.770** | 4/4 | 1/20 | 0.92 / 0.80 (0.82; 0.71) | 113/416; 0/0 | 0.46 |
| library-wide-22a-s22-202610012038 | noreads | 0.170 / 0.127 / **0.146** | 0.758 / 0.568 / **0.649** | 4/4 | 2/70 | 0.92 / 0.69 (0.71; 0.42) | 361/474; 0/0 | 0.02 |
| library-wide-22a-s22-202610012038 | reads | 0.655 / 0.485 / **0.557** | 0.889 / 0.657 / **0.756** | 4/4 | 1/70 | 0.94 / 0.70 (0.73; 0.42) | 342/481; 0/0 | 0.02 |
| **all** | noreads | 0.161 / 0.129 / **0.143** | 0.762 / 0.611 / **0.678** | 8/8 | 6/90 | 0.92 / 0.74 (0.76; 0.57) | 505/888; 0/0 | 0.24 |
| **all** | reads | 0.604 / 0.482 / **0.536** | 0.859 / 0.685 / **0.762** | 8/8 | 2/90 | 0.93 / 0.74 (0.76; 0.57) | 455/897; 0/0 | 0.24 |

Labels, all swarms, read log noreads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 63 | 176 | 0.28 | 0.79 | 0 / 0 |
| relapse | 0 | 60 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 76 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 3 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 23 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 13 | 0.00 | 0.00 | 0 / 0 |

Labels, all swarms, read log reads (edges whose child both have; planted = written by the generator):

| label | key count | Stemma count | precision | recall | planted: found / total |
|---|---|---|---|---|---|
| correction | 63 | 178 | 0.29 | 0.81 | 0 / 0 |
| relapse | 0 | 45 | 0.00 | 0.00 | 0 / 0 |
| hedge_dropped | 0 | 56 | 0.00 | 0.00 | 0 / 0 |
| number_drift | 0 | 4 | 0.00 | 0.00 | 0 / 0 |
| source_dropped | 0 | 13 | 0.00 | 0.00 | 0 / 0 |
| detail_invented | 0 | 17 | 0.00 | 0.00 | 0 / 0 |

Recall by how the key got the edge, all swarms, read log noreads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.103 | 0.602 |
| own_memory | 42 | 0.857 | 0.857 |

Recall by how the key got the edge, all swarms, read log reads:

| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |
|---|---|---|---|
| read | 1149 | 0.476 | 0.687 |
| own_memory | 42 | 0.643 | 0.643 |

