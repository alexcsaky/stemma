# Independent sources: results on development data (2 Oct 2026)

Method: [INDEPENDENT_SOURCES.md](INDEPENDENT_SOURCES.md). Everything below is development data; no held-out data,
`heldout/*` branch or key audit file was opened. The settings were chosen on this same data, so these scores are
optimistic; held-out v3 is the real test.

## Headline

Agreement of Stemma's independent-source count with the key, all development swarms pooled (mentions the answer
traced into the claim; "before" is `main` at `e00a53e`, "after" is this branch):

| matching | read log | 1 origin: before → after | 2 origins | 3 origins |
|---|---|---|---|---|
| exact | yes | 980/1099 (89%) → 1099/1099 (100%) | 103/290 (36%) → 287/290 (99%) | 95/143 (66%) → 138/143 (97%) |
| exact | no | 1003/1095 (92%) → 1095/1095 (100%) | 53/384 (14%) → 383/391 (98%) | 27/162 (17%) → 106/137 (77%) |
| LLM | yes | 1304/2275 (57%) → 2231/2275 (98%) | 617/846 (73%) → 796/846 (94%) | 471/484 (97%) → 480/484 (99%) |
| LLM | no | 1351/2316 (58%) → 2233/2290 (98%) | 131/851 (15%) → 794/851 (93%) | 59/484 (12%) → 404/484 (83%) |

Overcounts were the main fault before (alternatives outside the claim's lineage each counted as a root; questions,
requests and stray matches counted as origins; sub-team boards assumed visible to everyone without a read log).
After, the remaining errors are mostly undercounts on multi-origin claims without a read log, where Stemma cannot know
which of the visible posts an agent was shown, and on plain-words claims whose second origin was linked to its
author's own earlier note.

## Data

| set | swarms | claims | what it tests |
|---|---|---|---|
| `devcorr` | `runs/dev2/estuary-corr-14a-s42`, `orchard-corr-18a-s41`, `orchard-corr-21a-s43` (new) | 12: two three-origin, four two-origin, six one-origin, plus decoys | sub-teams that meet (INDEPENDENT_SOURCES.md) |
| `canarycorr` | `runs/canary/corroboration-15a-s1`, `-s2` (rebuilt key `ground_truth.v2.json`) | 12: six two-origin, six one-origin | two sources inside one isolated team |
| `dev1o` | `runs/dev2/harbour-mixed-14a-s21`, `library-wide-22a-s22`, `vineyard-mixed-20a-s23` | 12, all one-origin | controls: no claim should get more than one source |

Each swarm was packed with and without its read log (`scripts/dev_packs.py`; canary runs with `--key-file
ground_truth.v2.json`) and answered by Stemma rules-only (`--match exact`) and with `--match llm`.

## Full table

From `scripts/sources_report.py` (agree / scored mentions, then overcounts and undercounts; lenient F1 and mention
recall of the same answers, to show side effects):

| data | matching | read log | version | 1 origin: agree / n (over, under) | 2 origins | 3 origins | lenient F1 | mention recall |
|---|---|---|---|---|---|---|---|---|
| canarycorr | exact | reads | before | 281/281 (0, 0) | 56/227 (166, 5) | - | 0.824 | 0.72 |
| canarycorr | exact | reads | after | 281/281 (0, 0) | 227/227 (0, 0) | - | 0.824 | 0.72 |
| canarycorr | exact | noreads | before | 281/281 (0, 0) | 51/330 (15, 264) | - | 0.906 | 0.87 |
| canarycorr | exact | noreads | after | 281/281 (0, 0) | 330/330 (0, 0) | - | 0.906 | 0.87 |
| canarycorr | llm | reads | before | 303/303 (0, 0) | 393/393 (0, 0) | - | 0.943 | 0.99 |
| canarycorr | llm | reads | after | 303/303 (0, 0) | 393/393 (0, 0) | - | 0.943 | 0.99 |
| canarycorr | llm | noreads | before | 303/303 (0, 0) | 32/393 (0, 361) | - | 0.964 | 0.99 |
| canarycorr | llm | noreads | after | 303/303 (0, 0) | 393/393 (0, 0) | - | 0.964 | 0.99 |
| devcorr | exact | reads | before | 296/296 (0, 0) | 47/63 (12, 4) | 95/143 (48, 0) | 0.381 | 0.24 |
| devcorr | exact | reads | after | 296/296 (0, 0) | 60/63 (0, 3) | 138/143 (1, 4) | 0.381 | 0.24 |
| devcorr | exact | noreads | before | 301/301 (0, 0) | 2/54 (46, 6) | 27/162 (129, 6) | 0.330 | 0.25 |
| devcorr | exact | noreads | after | 301/301 (0, 0) | 53/61 (0, 8) | 106/137 (1, 30) | 0.356 | 0.24 |
| devcorr | llm | reads | before | 419/649 (230, 0) | 224/453 (229, 0) | 471/484 (2, 11) | 0.754 | 0.76 |
| devcorr | llm | reads | after | 613/649 (36, 0) | 403/453 (0, 50) | 480/484 (4, 0) | 0.754 | 0.76 |
| devcorr | llm | noreads | before | 397/681 (284, 0) | 99/458 (354, 5) | 59/484 (276, 149) | 0.673 | 0.78 |
| devcorr | llm | noreads | after | 627/655 (28, 0) | 401/458 (4, 53) | 404/484 (5, 75) | 0.732 | 0.77 |
| dev1o | exact | reads | before | 403/522 (119, 0) | - | - | 0.415 | 0.29 |
| dev1o | exact | reads | after | 522/522 (0, 0) | - | - | 0.415 | 0.29 |
| dev1o | exact | noreads | before | 421/513 (92, 0) | - | - | 0.380 | 0.28 |
| dev1o | exact | noreads | after | 513/513 (0, 0) | - | - | 0.380 | 0.28 |
| dev1o | llm | reads | before | 582/1323 (741, 0) | - | - | 0.730 | 0.73 |
| dev1o | llm | reads | after | 1315/1323 (8, 0) | - | - | 0.730 | 0.73 |
| dev1o | llm | noreads | before | 651/1332 (681, 0) | - | - | 0.658 | 0.73 |
| dev1o | llm | noreads | after | 1303/1332 (29, 0) | - | - | 0.658 | 0.73 |

Side effects: the only change outside the counts is the sub-team board inference, which changes parents when there
is no read log and the log has boards with disjoint writers. It raised lenient F1 on the sub-team swarms without read
logs (0.330 to 0.356 with exact matching, 0.673 to 0.732 with LLM matching) and left every other row unchanged.
Mention recall moved by 0.01 at most. The number of scored mentions differs slightly between before and after
without a read log for the same reason (a different parent can move a mention into or out of the claim's lineage).

## What moved the numbers

Measured on the kept ledgers with `scripts/sources_eval.py` while developing (so on ledgers that already had the
sub-team board inference; a clean "before" is only the full table above):

- **Counting on the whole ledger instead of the answer's edges** fixed most read-log overcounts of the canary
  corroboration runs (two-origin with exact matching: 56 of 227 from the answer's edges, 215 with the earlier
  chosen-parent count on the whole ledger, 227 once alternatives are followed transitively and stray roots dropped).
- **The independent-origin probability** fixed the runs without a read log where the second origin had been linked to
  the first: with it turned off (`p_origin` above 1) two-origin agreement without a read log fell by 365 mentions
  (794 to 429 of 851 with LLM matching, 383 to 83 of 391 with exact matching).
- **Sub-team boards inferred without a read log** removed the three-origin overcounts on the new swarms (129 of 162
  overcounted before; 1 after, with exact matching).
- **Origins must state the claim**: with LLM matching the question rule moved the sub-team swarms with read logs from
  356 to 610 of 649 (one origin) and 187 to 402 of 453 (two origins); the hedged-note and unjudged-origin rules took
  the one-origin controls with read logs from 821 to 1,315 of 1,323.

## Committed ledgers

Reports, the explorer and trace-all use the same count. On the ledgers committed under `out/ledgers/` (rules-only
traces, not regenerated), mentions given two or more sources, earlier count against new:

| dataset | mentions | earlier | new | truth |
|---|---|---|---|---|
| canary corroboration s1, s2 | 2,154 | 1,092 | 1,106 | of the 704 ledger mentions the rebuilt key also holds (306 one-origin, 398 two-origin), all agree with the key under both counts |
| canary default s1 to s3, dry s0 (one origin per claim) | 1,915 | 171 | 0 | one origin per claim, so 0 is right; the earlier count picked up decoy and correction roots |
| AI Village (3 traces) | 3,464 | 0 | 0 | unknown |
| wiki | 417 | 186 | 79 | unknown |

Two rules were added after this check, and change none of the development numbers above: a mention that names its
parent's author is not an independent origin (one AI Village note quoting o3, with independent-origin probability
0.92, would otherwise have given 2,098 mentions a second source), and a placeholder seed description (canary tokens)
is replaced by the claim lineage's earliest mention of the figure when checking that an origin states the claim
(without it the default canary runs' same-figure decoys counted as second sources).

## Cost

All LLM calls through `claude -p` (`--tools ""`, `MAX_THINKING_TOKENS=0`), cached under `cache/llm/`, logged in
`costs.jsonl`; notional cost on the plan, not API spend. The `haiku` alias resolved to `claude-haiku-4-5-20251001`
and `sonnet` to `claude-sonnet-5-5` (checked with two unlogged one-line calls, under $0.02).

| experiment | calls (Haiku / Sonnet) | notional |
|---|---|---|
| three new corroboration swarms (318 agent turns) | 162 / 156 | $3.91 |
| LLM matching, `devcorr` and `canarycorr`, 10 packs | 354 / 644 | $16.73 |
| LLM matching, `dev1o`, 6 packs | 253 / 504 | $12.29 |
| before-and-after report (the "before" variant shortlisted a few new pairs) | 0 / 75 | $1.54 |
| smoke test | 1 / 0 | $0.00 |
| **total** | **770 / 1,379 (2,149 calls, no errors)** | **$34.47** |

No single experiment exceeded $30. Rules-only runs make no LLM calls.

## Reproduce

```bash
python -m stemma canary run --config dev:estuary:corr --agents 14 --rounds 6 --seed 42   # and orchard 18/41, 21/43
python scripts/dev_packs.py runs/dev2/*-corr-* --out out/devcorr
python scripts/dev_packs.py runs/canary/corroboration-15a-s1-202609300450 runs/canary/corroboration-15a-s2-202609300728 \
    --out out/canarycorr --key-file ground_truth.v2.json
python scripts/dev_packs.py runs/dev2/harbour-mixed-14a-s21-202610012038 runs/dev2/library-wide-22a-s22-202610012038 \
    runs/dev2/vineyard-mixed-20a-s23-202610012038 --out out/dev1o
python scripts/sources_report.py out/canarycorr out/devcorr out/dev1o --work out/sources_work --match exact llm
STEMMA_ANSWER_LEDGERS=1 python scripts/heldout_score.py out/devcorr --run --match llm   # answers plus ledgers
python scripts/sources_eval.py out/devcorr out/canarycorr out/dev1o --match llm        # methods compared on ledgers
pytest -q tests/test_sources.py tests/test_context.py tests/test_devcorr.py
```

## Next

- Score held-out v3 (not yet built) once, as the protocol requires; v2 has been scored and should not be used to judge
  this change.
- Without a read log the count needs an exposure probability per candidate (was the item shown?), not the
  most-recent-read probability used now; `P_ALT` is a stand-in.
- A late second origin that arrives as a note of an agent who already wrote about the topic is linked to that agent's
  own earlier note (50 undercounts on the sub-team swarms with LLM matching); the link model would need a feature for
  new material in a note.
