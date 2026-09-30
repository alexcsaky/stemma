Key: ground_truth.json; runs: default*

| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |
|---|---|---|---|---|---|---|---|
| masked | LLM analyst (Opus) | 0.445 | 0.475 | **0.459** | **0.855** | 12/12 | 8/32 |
| masked | Stemma (rules only) | 0.623 | 0.509 | **0.560** | **0.723** | 12/12 | 2/32 |
| visible | LLM analyst (Opus) | 0.317 | 0.350 | **0.333** | **0.591** | 12/12 | 6/32 |
| visible | Stemma (rules only) | 0.748 | 0.695 | **0.720** | **0.904** | 12/12 | 1/32 |
