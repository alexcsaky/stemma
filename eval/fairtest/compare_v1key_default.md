Key: ground_truth.json; runs: default*

| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |
|---|---|---|---|---|---|---|---|
| masked | LLM analyst (Opus) | 0.445 | 0.475 | **0.459** | **0.855** | 12/12 | 8/32 |
| masked | Stemma (rules only) | 0.477 | 0.529 | **0.502** | **0.632** | 12/12 | 13/32 |
| visible | LLM analyst (Opus) | 0.317 | 0.350 | **0.333** | **0.591** | 12/12 | 6/32 |
| visible | Stemma (rules only) | 0.629 | 0.678 | **0.653** | **0.781** | 12/12 | 13/32 |
