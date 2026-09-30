Key: ground_truth.v2.json; runs: default*

| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |
|---|---|---|---|---|---|---|---|
| masked | LLM analyst (Opus) | 0.515 | 0.500 | **0.507** | **0.946** | 12/12 | 8/32 |
| masked | Stemma (rules only) | 0.753 | 0.559 | **0.642** | **0.822** | 12/12 | 2/32 |
| visible | LLM analyst (Opus) | 0.344 | 0.344 | **0.344** | **0.626** | 12/12 | 6/32 |
| visible | Stemma (rules only) | 0.740 | 0.625 | **0.678** | **0.903** | 12/12 | 1/32 |
