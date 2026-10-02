# Trace-all grouping results on development data (2 Oct 2026)

Results note for [TRACE_ALL_GROUPING.md](TRACE_ALL_GROUPING.md), which has the design, the variants tried and the diagnosis. Development data only: no held-out set was fetched, opened or scored, and AI Village was used for a regression check only. Version scored: `bfb2dd7` (frozen before the check swarms were scored), against `main` at `e00a53e`. No `STEMMA_*` variables. Scorer: `scripts/heldout_score.py --traceall` through `scripts/traceall_grouping_eval.py` (packs ingested through the AI Village adapter, as on held-out v2).

## Pooled, with a read log (parents also without)

| Data | Version | Completeness | Purity | Fragments per claim | Merged claim pairs | Decoys: completeness / purity | Decoys split from their claim | Spurious claims | Parents strict / lenient F1, reads; no reads |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tuning (orchard, clinic, harbour, library) | `main` | 0.592 | 0.763 | 14.5 | 8 | 0.706 / 0.183 | 7/8 | 90 | 0.336 / 0.519; 0.076 / 0.495 |
| | this branch | 0.779 | 0.807 | 19.0 | 2 | 0.843 / 0.322 | 8/8 | 85 | 0.527 / 0.659; 0.075 / 0.627 |
| check (festival, vineyard; scored once) | `main` | 0.531 | 0.679 | 19.0 | 7 | 0.654 / 0.146 | 3/4 | 53 | 0.264 / 0.385; 0.063 / 0.449 |
| | this branch, reads | 0.724 | 0.659 | 21.1 | 5 | 0.910 / 0.113 | 2/4 | 54 | 0.358 / 0.451 |
| | this branch, no reads | 0.727 | 0.618 | 22.8 | 7 | 0.923 / 0.114 | 2/4 | 56 | 0.050 / 0.507 |
| older dev runs (paraphrase s12, default s2) | `main` | 0.783 | 0.901 | 9.3 | 1 | 0.692 / 0.086 | 3/4 | 22 | 0.536 / 0.749; 0.167 / 0.756 |
| | this branch | 0.885 | 0.876 | 9.0 | 0 | 0.769 / 0.098 | 2/4 | 18 | 0.611 / 0.793; 0.163 / 0.790 |

The two check conditions differ in grouping because one judge prompt failed in the run with a read log. Single-group items (events the key gives to one planted group only): tuning completeness / purity 0.666 / 0.729 to 0.848 / 0.648, check 0.637 / 0.463 to 0.766 / 0.417, older runs 0.743 / 0.782 to 0.863 / 0.681.

## AI Village June, top claim (regression only)

The 93-person list claim (`claim_0046`, 1,447 statements, 640 list statements) is unchanged after the new steps (1,448 statements, every list statement kept). The over-merge with RSVP counts and access errors is not fixed.

## Cost

Per swarm, cold cache: `main` $1.9 to $5.1 notional, this branch $3.1 to $8.7 (about 1.8 times; measured cold on the check swarms: festival $6.60, 351 calls; vineyard $9.02, 451 calls). Models: Claude Haiku 4.5 for extraction, `sonnet` (resolved to `claude-sonnet-5-5`) for every grouping verdict. This work in all: 5,141 logged `claude -p` calls, $95.47 notional, no error replies; largest single experiment $15.6.

## Verdict

Adopt for discovery: each planted claim is more complete (+10 to +19 points), fewer planted claims merge on tuning and older runs, and parent edges improve with and without a read log. Not a fix of purity, fragments or decoy purity as the event-level scorer measures them; those stay open, with the cost of a wider extraction (more small claims). Needs `heldout/v3` before any held-out claim is made.
