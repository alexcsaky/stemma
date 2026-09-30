Key: ground_truth.v2.json; runs: default*

| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |
|---|---|---|---|---|---|---|---|
| masked | LLM analyst (Opus) | 0.515 | 0.500 | **0.507** | **0.946** | 12/12 | 8/32 |
| masked | Stemma (rules only) | 0.585 | 0.557 | **0.571** | **0.723** | 12/12 | 2/32 |
| visible | LLM analyst (Opus) | 0.344 | 0.344 | **0.344** | **0.626** | 12/12 | 6/32 |
| visible | Stemma (rules only) | 0.706 | 0.615 | **0.657** | **0.876** | 12/12 | 1/32 |
