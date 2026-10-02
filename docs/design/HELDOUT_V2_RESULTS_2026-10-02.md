# Held-out v2: scores of main after fix batch 1 and the explorer (2 Oct 2026)

One scoring of `heldout/v2` (`HELDOUT_V2.md`) with `main` at `b9bbcca`, per `VALIDATION_PROTOCOL.md`. No session that changed Stemma saw this data. It was checked out into a folder outside the repository; seeded answers come from `scripts/heldout_score.py --run` (rules only, then `--match llm`), seedless answers from `stemma trace-all` on each pack's swarm folder, converted with `--convert-traceall` and scored with `--traceall`. Nothing was tuned on it. Five swarms (paraphrase; claims without figures or names; 28 agents; corroboration from two sources; trace-all with 8 claims and 2 decoys), each with and without its read log; 25 seeded claims.

## Headline

| | Lenient F1, read log | Lenient F1, no read log | Mention recall | Origins | Decoys merged |
|---|---|---|---|---|---|
| Rules only | 0.612 | 0.528 | 0.54 / 0.46 | 16-17 of 25 | 1 / 6 of 69 |
| `--match llm` | **0.806** | **0.779** | **0.87 / 0.86** | **21 of 25** | 2 / 5 of 69 |

- **LLM matching is now clearly better than rules** on every design, including the large swarm (28 agents: rules 0.79 with reads; see the table). On held-out v1 the LLM path had lost mentions on the large swarm; fix batch 1's change holds on new data.
- **Mentions that only refer to a claim** are found 67 to 70% of the time with LLM matching, against 32 to 35% with rules.
- **Exact source (strict F1) stays low**, 0.29 to 0.33, partly because the key's strict parents are agents' self-reports.
- **Independent-source counts on two-origin claims are weak**: about half agree with the key at best (295 of 591 with reads).

## Trace every claim, without seeds

Completeness 0.73 and purity 0.62 over all planted claims; each planted claim is split into about 9 fragments; 20 to 22 pairs of planted claims are merged; 68 spurious claims carry key items; decoys keep 80% of their items together but are mixed into other claims (purity 0.28 to 0.31). Parent lenient F1 on the best-matching claims is 0.53 to 0.56, against 0.78 to 0.81 for seeded LLM matching. Trace-all finds the claims but groups them poorly; it is a discovery tool, not yet a replacement for a seeded trace.

Cost: 2,281 `claude -p` calls (1,698 Sonnet, 583 Haiku), $32.21 notional, about 2 hours, for LLM matching and trace-all together. Rules-only scoring: no LLM calls, 46 seconds.

## Rules only

| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.446 / 0.082 / **0.139** | 0.865 / 0.159 / **0.269** | 4/4 | 0/7 | 0.90 / 0.17 (0.32; 0.09) | 41/55; 5/10 | 0.12 |
| s1-para | reads | 0.310 / 0.067 / **0.110** | 0.667 / 0.144 / **0.237** | 4/4 | 0/7 | 0.77 / 0.17 (0.30; 0.10) | 44/57; 4/9 | 0.12 |
| s2-nonum | noreads | 0.341 / 0.093 / **0.146** | 0.953 / 0.259 / **0.408** | 2/4 | 0/3 | 0.99 / 0.27 (0.28; 0.24) | 101/169; 0/0 | 0.17 |
| s2-nonum | reads | 0.331 / 0.096 / **0.149** | 0.983 / 0.285 / **0.442** | 2/4 | 0/3 | 0.99 / 0.29 (0.30; 0.26) | 147/180; 0/0 | 0.17 |
| s3-m28 | noreads | 0.191 / 0.122 / **0.149** | 0.667 / 0.426 / **0.520** | 2/5 | 0/6 | 0.84 / 0.54 (0.55; 0.48) | 107/542; 0/62 | 0.36 |
| s3-m28 | reads | 0.269 / 0.265 / **0.267** | 0.796 / 0.785 / **0.790** | 3/5 | 0/6 | 0.85 / 0.84 (0.87; 0.67) | 816/845; 28/99 | 0.36 |
| s4-corr | noreads | 0.241 / 0.211 / **0.225** | 0.637 / 0.557 / **0.594** | 3/4 | 2/11 | 0.72 / 0.63 (0.65; 0.53) | 174/209; 23/134 | 0.00 |
| s4-corr | reads | 0.212 / 0.178 / **0.193** | 0.576 / 0.484 / **0.526** | 3/4 | 0/11 | 0.71 / 0.59 (0.61; 0.51) | 166/203; 55/122 | 0.00 |
| s5-all | noreads | 0.432 / 0.236 / **0.305** | 0.947 / 0.516 / **0.668** | 6/8 | 4/42 | 0.98 / 0.54 (0.57; 0.44) | 261/369; 6/38 | 0.00 |
| s5-all | reads | 0.369 / 0.182 / **0.243** | 0.939 / 0.462 / **0.619** | 4/8 | 1/42 | 0.97 / 0.48 (0.50; 0.41) | 239/328; 4/36 | 0.00 |
| **all** | noreads | 0.282 / 0.151 / **0.197** | 0.756 / 0.405 / **0.528** | 17/25 | 6/69 | 0.86 / 0.46 (0.50; 0.32) | 684/1344; 34/244 | 0.14 |
| **all** | reads | 0.281 / 0.179 / **0.219** | 0.785 / 0.501 / **0.612** | 16/25 | 1/69 | 0.85 / 0.54 (0.60; 0.35) | 1412/1613; 91/266 | 0.14 |

## With `--match llm`

| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | indep. sources agree (1 origin; 2 origins) | reach error |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.421 / 0.318 / **0.363** | 0.829 / 0.627 / **0.714** | 4/4 | 0/7 | 0.88 / 0.67 (0.87; 0.56) | 193/213; 10/56 | 0.42 |
| s1-para | reads | 0.334 / 0.256 / **0.290** | 0.821 / 0.629 / **0.713** | 4/4 | 0/7 | 0.89 / 0.68 (0.83; 0.60) | 202/218; 56/56 | 0.04 |
| s2-nonum | noreads | 0.344 / 0.288 / **0.313** | 0.952 / 0.798 / **0.869** | 3/4 | 1/3 | 0.99 / 0.83 (0.86; 0.68) | 346/425; 61/95 | 0.17 |
| s2-nonum | reads | 0.321 / 0.280 / **0.299** | 0.985 / 0.859 / **0.918** | 3/4 | 1/3 | 0.99 / 0.86 (0.89; 0.74) | 406/444; 41/97 | 0.08 |
| s3-m28 | noreads | 0.282 / 0.305 / **0.293** | 0.713 / 0.772 / **0.741** | 4/5 | 2/6 | 0.87 / 0.94 (0.97; 0.80) | 96/919; 11/134 | 0.36 |
| s3-m28 | reads | 0.263 / 0.286 / **0.274** | 0.812 / 0.885 / **0.847** | 4/5 | 1/6 | 0.87 / 0.94 (0.96; 0.81) | 901/925; 28/135 | 0.36 |
| s4-corr | noreads | 0.277 / 0.348 / **0.309** | 0.648 / 0.813 / **0.721** | 3/4 | 2/11 | 0.73 / 0.92 (0.97; 0.71) | 231/308; 58/193 | 0.00 |
| s4-corr | reads | 0.212 / 0.266 / **0.236** | 0.566 / 0.709 / **0.629** | 3/4 | 0/11 | 0.73 / 0.92 (0.97; 0.71) | 223/308; 64/193 | 0.00 |
| s5-all | noreads | 0.435 / 0.387 / **0.409** | 0.902 / 0.803 / **0.850** | 7/8 | 0/42 | 0.95 / 0.84 (0.89; 0.71) | 441/533; 95/110 | 0.00 |
| s5-all | reads | 0.351 / 0.311 / **0.329** | 0.900 / 0.797 / **0.846** | 7/8 | 0/42 | 0.95 / 0.84 (0.89; 0.70) | 363/530; 106/110 | 0.03 |
| **all** | noreads | 0.333 / 0.328 / **0.331** | 0.785 / 0.773 / **0.779** | 21/25 | 5/69 | 0.87 / 0.86 (0.92; 0.67) | 1307/2398; 235/588 | 0.21 |
| **all** | reads | 0.286 / 0.284 / **0.285** | 0.809 / 0.803 / **0.806** | 21/25 | 2/69 | 0.88 / 0.87 (0.93; 0.70) | 2095/2425; 295/591 | 0.12 |

## Trace-all grouping

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| s1-para | noreads | 0.597 / 0.412 (244/409; 244/592) | 12.000 | 6 | 0.857 / 0.857 | 1/1 | 18 (18) | 0.146 / 0.400 |
| s1-para | reads | 0.597 / 0.412 (244/409; 244/592) | 12.000 | 6 | 0.857 / 0.857 | 1/1 | 18 (18) | 0.120 / 0.285 |
| s2-nonum | noreads | 0.554 / 0.888 (350/632; 350/394) | 10.250 | 1 | 0.625 / 0.045 | 0/1 | 12 (12) | 0.241 / 0.601 |
| s2-nonum | reads | 0.714 / 0.767 (451/632; 451/588) | 13.000 | 3 | 0.625 / 0.033 | 0/1 | 15 (15) | 0.173 / 0.565 |
| s3-m28 | noreads | 0.903 / 0.565 (1020/1129; 1020/1806) | 8.000 | 6 | 0.793 / 0.349 | 0/1 | 11 (11) | 0.215 / 0.559 |
| s3-m28 | reads | 0.819 / 0.579 (925/1129; 925/1598) | 6.600 | 6 | 0.793 / 0.349 | 0/1 | 9 (9) | 0.133 / 0.543 |
| s4-corr | noreads | 0.665 / 0.895 (367/552; 367/410) | 8.250 | 1 | 0.818 / 1.000 | 1/1 | 13 (12) | 0.250 / 0.652 |
| s4-corr | reads | 0.665 / 0.895 (367/552; 367/410) | 8.250 | 1 | 0.818 / 1.000 | 1/1 | 13 (12) | 0.221 / 0.654 |
| s5-all | noreads | 0.728 / 0.630 (563/773; 563/894) | 7.625 | 6 | 0.823 / 0.367 | 2/2 | 14 (14) | 0.277 / 0.599 |
| s5-all | reads | 0.728 / 0.630 (563/773; 563/894) | 7.625 | 6 | 0.823 / 0.367 | 2/2 | 14 (14) | 0.195 / 0.563 |
| **all** | noreads | 0.728 / 0.621 (2544/3495; 2544/4096) | 8.920 | 20 | 0.802 / 0.305 | 4/6 | 68 (67) | 0.228 / 0.564 |
| **all** | reads | 0.730 / 0.625 (2550/3495; 2550/4082) | 9.080 | 22 | 0.802 / 0.284 | 4/6 | 69 (68) | 0.162 / 0.531 |

`heldout/v2` has now been scored once in each mode. Further fixes aimed at its weak spots (trace-all fragmentation and merging, independent-source counts, strict parents) need development data and a later held-out set.
