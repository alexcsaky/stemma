Key: ground_truth.json

| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |
|---|---|---|---|---|---|---|---|
| masked | LLM analyst (Opus) | 0.395 | 0.418 | **0.407** | **0.777** | 24/24 | 8/32 |
| masked | Stemma (rules only) | 0.400 | 0.426 | **0.412** | **0.514** | 16/24 | 13/32 |
| visible | LLM analyst (Opus) | 0.308 | 0.333 | **0.320** | **0.685** | 24/24 | 6/32 |
| visible | Stemma (rules only) | 0.617 | 0.584 | **0.600** | **0.710** | 20/24 | 13/32 |
