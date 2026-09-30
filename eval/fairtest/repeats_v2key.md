Key: ground_truth.v2.json; standard runs s1-s3; analyst = 3 independent Opus runs per pack

| names | pack run | Stemma strict / lenient | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |
|---|---|---|---|---|
| masked | s1 | 0.618 / 0.853 | 0.387, 0.385, 0.509 | 0.938, 0.948, 0.939 |
| masked | s2 | 0.684 / 0.887 | 0.529, 0.305, 0.342 | 0.948, 0.472, 0.940 |
| masked | s3 | 0.614 / 0.815 | 0.601, 0.572, 0.431 | 0.952, 0.953, 0.947 |
| visible | s1 | 0.710 / 0.924 | 0.176, 0.359, 0.425 | 0.452, 0.971, 0.971 |
| visible | s2 | 0.695 / 0.916 | 0.667, 0.434, 0.338 | 0.966, 0.961, 0.956 |
| visible | s3 | 0.648 / 0.885 | 0.183, 0.387, 0.278 | 0.453, 0.949, 0.482 |

| names | system | strict F1 mean (range) | lenient F1 mean (range) | origins | decoys merged (mean per run) |
|---|---|---|---|---|---|
| masked | Stemma | 0.639 | 0.852 | 12/12 | 2/32 |
| masked | analyst (3 runs) | 0.451 (0.421 to 0.506) | 0.893 (0.791 to 0.946) | 12/12, 12/12, 12/12 | 8.0/32 |
| visible | Stemma | 0.684 | 0.908 | 12/12 | 1/32 |
| visible | analyst (3 runs) | 0.361 (0.342 to 0.393) | 0.796 (0.624 to 0.960) | 12/12, 12/12, 12/12 | 7.0/32 |
