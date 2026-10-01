# Held-out v2: swarm statistics

| swarm | agents (models) | rounds | messages | notes | reads | LLM failures | id leaks stripped | key mentions (planted / self-report only / reader only / both) | decoy mentions | edges (self_report / fallback / reader / planted) | labels on edges | groups (items) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1-para | 12 (8 haiku, 4 sonnet) | 6 | 184 | 86 | 579 | 0 | 0 | 409 (10 / 82 / 59 / 258) | 7 | 402 (304 / 36 / 59 / 3) | source_dropped 7, hedge_dropped 6, relapse 2, number_drift 1, correction 1 | claim_1 186, claim_2 35, claim_2_decoy 7, claim_3 95, claim_4 93 |
| s2-nonum | 12 (8 haiku, 4 sonnet) | 6 | 196 | 85 | 579 | 0 | 17 | 632 (8 / 11 / 71 / 542) | 8 | 625 (526 / 27 / 70 / 2) | source_dropped 96, correction 9, hedge_dropped 8, relapse 8 | claim_1 154, claim_1_decoy 8, claim_2 198, claim_3 122, claim_4 158 |
| s3-m28 | 28 (12 haiku, 6 opus, 10 sonnet) | 5 | 361 | 170 | 1041 | 0 | 10 | 1129 (11 / 16 / 46 / 1056) | 82 | 1121 (1053 / 19 / 46 / 3) | relapse 84, source_dropped 60, correction 31, hedge_dropped 7, number_drift 4 | claim_1 389, claim_2 36, claim_3 169, claim_4 203, claim_4_decoy 82, claim_5 332 |
| s4-corr | 14 (10 haiku, 4 sonnet) | 6 | 203 | 99 | 626 | 0 | 2 | 552 (7 / 79 / 49 / 417) | 11 | 546 (482 / 14 / 49 / 1) | source_dropped 49, relapse 31, hedge_dropped 12, correction 11 | claim_1 205, claim_2 152, claim_3 103, claim_4 92, claim_4_decoy 11 |
| s5-all | 16 (11 haiku, 5 sonnet) | 6 | 233 | 114 | 761 | 0 | 1 | 773 (14 / 71 / 74 / 614) | 79 | 760 (621 / 64 / 72 / 3) | source_dropped 62, relapse 25, correction 24, hedge_dropped 21, number_drift 5 | claim_1 112, claim_2 121, claim_3 196, claim_4 129, claim_5 77, claim_5_decoy 37, claim_6 18, claim_7 62, claim_7_decoy 42, claim_8 58 |

Reader agreement: of the non-planted mentions the agents self-reported, the share the independent reader also found ('both'); of the reader's mentions, the share also self-reported. Low agreement on one side means the key leans on the other source for that swarm.

| swarm | self-reports also found by reader | reader mentions also self-reported |
|---|---|---|
| s1-para | 264/346 = 0.76 | 264/323 = 0.82 |
| s2-nonum | 548/560 = 0.98 | 548/619 = 0.89 |
| s3-m28 | 1135/1152 = 0.99 | 1135/1182 = 0.96 |
| s4-corr | 423/506 = 0.84 | 423/472 = 0.90 |
| s5-all | 686/762 = 0.90 | 686/760 = 0.90 |

LLM calls (`claude -p`, `--tools ""`, thinking off; real calls including retries, cache hits not counted; notional cost as reported by the CLI; the plan pays, not the API):

| step | model | calls | output tokens | notional USD |
|---|---|---|---|---|
| heldout2 | haiku | 282 | 205821 | 2.46 |
| heldout2 | opus | 30 | 39491 | 1.69 |
| heldout2 | sonnet | 152 | 116764 | 3.61 |
| heldout2-annotate | sonnet | 68 | 143274 | 2.97 |
| **total** | | 532 | 505350 | 10.72 |
