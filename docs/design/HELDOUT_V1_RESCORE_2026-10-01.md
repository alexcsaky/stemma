# Held-out v1: rescoring after matching, probabilities and exposure (1 Oct 2026)

Second and final scoring of `heldout/v1` for this round, per `VALIDATION_PROTOCOL.md`. The baseline (`HELDOUT_V1_RESULTS_2026-10-01.md`) scored `main` at `c0403b0`. This note scores `main` at `539a3a4`, after source probabilities (#11), exposure without read logs (#12) and LLM claim matching (#13). None of those workers saw the held-out data; they developed on development swarms only. The held-out branch was checked out into a separate folder outside the repository and scored with `scripts/heldout_score.py`. Nothing from it was used to change Stemma.

## Headline

| | Lenient F1, with read log | Lenient F1, no read log | Mentions found | Mentions that only refer to the claim |
|---|---|---|---|---|
| Baseline (`c0403b0`, rules only) | 0.611 | 0.176 | 0.44 | 0.21 |
| `539a3a4`, rules only | 0.612 | **0.582** | 0.44 | 0.21 |
| `539a3a4`, `--match llm` | **0.718** | **0.676** | **0.58** | **0.54** |

- **Exposure without read logs generalises.** Lenient precision without reads rose from 0.291 to 0.964, and lenient F1 from 0.18 to 0.58, on swarms the change was never tuned on. Correction-reach error fell from 0.52 to 0.45 (rules) and 0.21 (LLM matching).
- **LLM matching helps on paraphrase and claims without numbers.** The paraphrase swarm's lenient F1 rose from 0.31 to 0.77, and the no-number swarm's from 0.51 to 0.74. Mentions that only refer to a claim are found 54% of the time, against 21%.
- **It hurts on the 20-agent swarm.** Lenient F1 fell from 0.78 to 0.68 with a read log, and mention recall from 0.64 to 0.51. Exact matching already found most of that swarm's mentions, and the LLM path appears to drop some of them. To investigate on development data, not on this swarm.
- **Unchanged:** origins (10 of 13), decoys (0 of 17 merged). The two claims with no figure and no name still get wrong origins.
- **Weak:** independent-source agreement on two-origin claims is poor with LLM matching (14 of 47 with reads); exact strict F1 stays low (0.24 to 0.34), partly because the key's strict parents are self-reports.

Cost of the LLM run: 498 `claude -p` calls (317 Sonnet, 181 Haiku), notional $7.10 on the plan, about 20 minutes for the six packs. Rules-only scoring: no LLM calls, 13 seconds.

## Rules only (`539a3a4`)

| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.612 / 0.117 / **0.197** | 0.965 / 0.185 / **0.310** | 4/4 | 0/15 | 1.00 / 0.20 (0.32; 0.09) | 74/76; 6/9 | 0.04 |
| s1-para | reads | 0.420 / 0.077 / **0.130** | 0.988 / 0.180 / **0.305** | 4/4 | 0/15 | 1.00 / 0.19 (0.31; 0.08) | 72/73; 7/8 | 0.08 |
| s2-nonum | noreads | 0.354 / 0.119 / **0.178** | 0.974 / 0.328 / **0.491** | 2/4 | 0/1 | 1.00 / 0.34 (0.36; 0.19) | 149/195; 0/0 | 0.75 |
| s2-nonum | reads | 0.317 / 0.111 / **0.164** | 0.990 / 0.345 / **0.512** | 2/4 | 0/1 | 1.00 / 0.35 (0.37; 0.19) | 197/202; 0/0 | 0.75 |
| s3-m20 | noreads | 0.517 / 0.320 / **0.395** | 0.959 / 0.594 / **0.734** | 4/5 | 0/1 | 1.00 / 0.62 (0.63; 0.54) | 527/542; 0/0 | 0.95 |
| s3-m20 | reads | 0.321 / 0.205 / **0.250** | 1.000 / 0.638 / **0.779** | 4/5 | 0/1 | 1.00 / 0.64 (0.65; 0.54) | 551/558; 0/0 | 0.94 |
| **all** | noreads | 0.488 / 0.211 / **0.295** | 0.964 / 0.417 / **0.582** | 10/13 | 0/17 | 1.00 / 0.43 (0.49; 0.21) | 750/813; 6/9 | 0.45 |
| **all** | reads | 0.329 / 0.146 / **0.202** | 0.996 / 0.442 / **0.612** | 10/13 | 0/17 | 1.00 / 0.44 (0.51; 0.21) | 820/833; 7/8 | 0.47 |

## With `--match llm` (`539a3a4`)

| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.457 / 0.336 / **0.387** | 0.880 / 0.646 / **0.745** | 4/4 | 0/15 | 0.94 / 0.69 (0.85; 0.54) | 254/256; 17/51 | 0.04 |
| s1-para | reads | 0.327 / 0.241 / **0.278** | 0.905 / 0.667 / **0.768** | 4/4 | 0/15 | 0.94 / 0.69 (0.85; 0.55) | 258/260; 14/47 | 0.04 |
| s2-nonum | noreads | 0.372 / 0.226 / **0.281** | 0.938 / 0.570 / **0.709** | 2/4 | 0/1 | 1.00 / 0.61 (0.62; 0.53) | 305/352; 0/0 | 0.75 |
| s2-nonum | reads | 0.316 / 0.187 / **0.235** | 0.991 / 0.585 / **0.736** | 2/4 | 0/1 | 1.00 / 0.59 (0.60; 0.51) | 337/342; 0/0 | 0.75 |
| s3-m20 | noreads | 0.515 / 0.259 / **0.345** | 0.914 / 0.461 / **0.612** | 4/5 | 0/1 | 1.00 / 0.50 (0.50; 0.53) | 371/439; 0/0 | 0.00 |
| s3-m20 | reads | 0.324 / 0.166 / **0.219** | 1.000 / 0.511 / **0.676** | 4/5 | 0/1 | 1.00 / 0.51 (0.51; 0.53) | 431/447; 0/0 | 0.00 |
| **all** | noreads | 0.453 / 0.267 / **0.336** | 0.912 / 0.537 / **0.676** | 10/13 | 0/17 | 0.98 / 0.58 (0.59; 0.54) | 930/1047; 17/51 | 0.21 |
| **all** | reads | 0.323 / 0.190 / **0.239** | 0.970 / 0.570 / **0.718** | 10/13 | 0/17 | 0.98 / 0.58 (0.59; 0.54) | 1026/1049; 14/47 | 0.21 |

## What this means for the protocol

Both results above are now spent: `heldout/v1` has been seen twice, and further fixes aimed at its weak spots (the 20-agent regression, nameless claims) must be developed on new development swarms and checked on a fresh held-out set (`heldout/v2`), not on this one.
