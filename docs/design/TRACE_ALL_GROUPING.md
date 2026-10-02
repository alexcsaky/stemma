# Trace-all grouping: wider extraction and claim-level consolidation (2 Oct 2026)

Development data only. No held-out set (`heldout/*`) was fetched, opened or scored, `KEY_AUDIT_SAMPLE.md` was not opened, and nothing here was tuned on AI Village beyond the regression check reported as such. Protocol: [VALIDATION_PROTOCOL.md](VALIDATION_PROTOCOL.md). The problem comes from the aggregate trace-all numbers in [HELDOUT_V2_RESULTS_2026-10-02.md](HELDOUT_V2_RESULTS_2026-10-02.md); the design being changed is [TRACE_ALL.md](TRACE_ALL.md) with fix batch 1's membership check ([FIX_BATCH_1.md](FIX_BATCH_1.md), item 4). Dated results note: [TRACE_ALL_GROUPING_RESULTS_2026-10-02.md](TRACE_ALL_GROUPING_RESULTS_2026-10-02.md).

## Bottom line

On held-out v2, trace-all found the planted claims but grouped them poorly: completeness 0.73, purity 0.62, about 9 fragments per planted claim, 20 to 22 merged pairs of planted claims, decoy purity 0.28 to 0.31. On new development swarms of the same design the old version (`main`, e00a53e) showed the same profile. Two changes are adopted:

1. **A wider extraction prompt for trace-all.** `--match llm`'s prompt is about figures, and it dropped most passing mentions of claims without a figure ("Pier evening access: awaiting the authority's written reply"), so those claims stayed incomplete and their notes were won by whichever figure claim shared them. The trace-all prompt now also asks for events, decisions and statuses. The seeded `--match llm` path is unchanged.
2. **Consolidation after the pair rounds, with verdicts on whole claims instead of pairs.** (a) Each major claim (5+ statements from 3+ agents) is shown to the judge whole and split when it holds several facts and the pair judge agrees; (b) every micro-claim is shown with a menu of the major claims it most resembles and the judge lists the claims it is about: minor claims move into the claim they are about, statements about several claims are attached to each; (c) a major claim most of whose statements were said to be about another major claim joins it, and in a middle band the judge is asked claim against claim.

Pooled results (event-level held-out v2 scorer, `heldout_score.py --traceall`, with a read log; parents also without):

| Data | Version | Completeness | Purity | Fragments | Merged pairs | Decoys: completeness / purity | Parents strict / lenient F1 (reads; no reads) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning: 4 swarms, 32 claims, 8 decoys | `main` | 0.592 | 0.763 | 14.5 | 8 | 0.706 / 0.183 | 0.336 / 0.519; 0.076 / 0.495 |
| | adopted | **0.779** | **0.807** | 19.0 | **2** | **0.843 / 0.322** | **0.527 / 0.659**; 0.075 / 0.627 |
| check: 2 swarms never tuned on, 12 claims, 4 decoys | `main` | 0.531 | 0.679 | 19.0 | 7 | 0.654 / 0.146 | 0.264 / 0.385; 0.063 / 0.449 |
| | adopted (reads; no reads) | **0.724; 0.727** | 0.659; 0.618 | 21.1; 22.8 | 5; 7 | 0.910 / 0.113; 0.923 / 0.114 | **0.358 / 0.451**; 0.050 / 0.507 |
| older dev runs (paraphrase s12, default s2), regression | `main` | 0.783 | 0.901 | 9.3 | 1 | 0.692 / 0.086 | 0.536 / 0.749; 0.167 / 0.756 |
| | adopted | **0.885** | 0.876 | 9.0 | **0** | 0.769 / 0.098 | **0.611 / 0.793**; 0.163 / 0.790 |

Reading:

- **Completeness rises everywhere** (+19 points on tuning and check, +10 on the older runs) and **parent lenient F1 rises everywhere** (+14, +7, +4 points with a read log). Merged pairs fall on tuning (8 to 2) and the older runs (1 to 0), less clearly on the check (7 to 5 with a read log, 7 to 7 without).
- **Purity does not improve on the check swarms** (0.679 to 0.659 and 0.618) and falls a little on the older runs (0.901 to 0.876); it rose on tuning (0.763 to 0.807).
- **Fragments rise** (14.5 to 19.0 on tuning, 19.0 to 21 to 23 on the check). The wider extraction finds more facts, so more small claims exist and each holds a few notes of the planted claims. Consolidation removes part of that (wider extraction alone: 26.6 on tuning) but not all of it.
- **Decoys**: more decoy items sit together (decoy completeness 0.65 to 0.91 on the check), but decoy purity is low before and after (0.11 to 0.32), and one more decoy merged with its true claim on the check and on the older runs (decoys split from their claim 3/4 to 2/4 in both).
- **AI Village**, top claim, regression only: unchanged (the 93-person list claim keeps all 1,447 statements and its 640 list statements, gains one). Not fixed: the split judge proposed separating the RSVP counts (129 statements) and the access errors from the list, but the split's minimum share (10% of the claim, 145 statements) rejected it. See "What is weak".
- **Cost** about 1.8 times `main`'s per swarm: $3 to $9 notional instead of $2 to $5 for 830 to 1,520-event swarms.

This is a better discovery tool (each planted claim is more complete and its lineage better), not a fix of purity or fragments as the event-level scorer measures them. Much of the remaining impurity, fragmentation and merging is measured on notes that list several planted claims at once; on items the key gives to exactly one planted claim, completeness rises (tuning 0.666 to 0.848, check 0.637 to 0.766) and purity falls (0.729 to 0.648, 0.463 to 0.417), so the attachments and the wider extraction do add some wrong items.

## Development data

### New swarms in the trace-all design

`stemma canary run --config dev:<scenario>:traceall` (new design and three new scenarios in `stemma/canary/devswarm.py`). Written for this work from the held-out results note's condition names only; the held-out generator and its scenarios were never seen. Each scenario plants **eight claims** (four with a figure and a coined source, four plain: an event, decision or status) and **two decoys**, with two or three corrections. They are chosen to tempt wrong merges: two figure claims share a source or a subject (craft cider value and growth from one report; ticket count and ticket price from one box-office report), a plain claim shares a subject with a figure claim (blossom frost and the harvest forecast), one decoy repeats a claim's figure (bottle costs up 6% against cider volume down 6%; 4,300 petition signatures against 4,300 patients waiting) and one is a look-alike event (the farm shop sold to a hotel group against a rival brand bought by a brewer; the market square banning traders after 6pm against the park banning music after 9pm). Reworded style (agents restate in their own words and may refer to a figure without giving it), one planted reference per claim per round, half the agents Sonnet and half Haiku, 6 rounds.

| Run | Agents | Events | Use |
| --- | --- | --- | --- |
| `runs/dev2/orchard-traceall-16a-s41` (cider launch) | 16 | 1,098 | tuning |
| `runs/dev2/clinic-traceall-18a-s42` (dental practice) | 18 | 1,236 | tuning |
| `runs/dev2/festival-traceall-20a-s43` (arts festival) | 20 | 1,342 | check: scored once with the frozen version, never tuned on |
| `runs/dev2/harbour-mixed-14a-s21`, `library-wide-22a-s22` (fix batch 1) | 14, 22 | 946, 1,521 | tuning |
| `runs/dev2/vineyard-mixed-20a-s23` (fix batch 1) | 20 | 1,356 | check, as above (in fix batch 1 it was a check for the matcher only) |
| `runs/canary_paraphrase_dev/paraphrase-12a-s12`, `runs/canary/default-12a-s2` | 12 | 827, 867 | regression |

Generating the three swarms: 324 agent turns (162 Haiku, 162 Sonnet), $4.24 notional.

### Keys and scoring

Keys follow fix batch 1 (author tags with a stance per item, from a menu of plain descriptions, kept out of the event text; origins, decoys, corrections and planted references from the plan). New: every dev key now carries `groups` in the format `heldout_score.py --traceall` reads (each claim's true-lineage items, and each claim's decoy items as a group `<claim>_decoy`), from `devswarm.key_groups`; `scripts/dev_packs.py` adds the same to keys converted from older canary runs. The keys of the three fix batch 1 runs were rebuilt (`build_ground_truth`, no LLM calls); only `groups` was added.

`scripts/traceall_grouping_eval.py RUN... --tag T` packs each run (`dev_packs.py`), ingests each pack through the AI Village adapter as the held-out v2 scoring did (so memories are diffed and the swarm family is "hf", as there), runs `stemma trace-all` on it, converts the output (`--convert-traceall`) and scores it with `heldout_score.py --traceall`, then prints a second table on **single-group items**: the key and the answer restricted to events the key gives to exactly one planted group. Canary notes usually list several planted claims, so an event-level key cannot tell which of a note's statements is which claim; on single-group events it can, so that table separates grouping errors from multi-claim notes. It has no parent scores.

`scripts/diag_grouping.py`, `diag_missing.py` and `diag_attach.py` show, per planted group, the best claim and its make-up, the fragments, the key items missing from the best claim and where their statements went, and how often attached statements are right.

## Diagnosis on the tuning swarms (`main`)

1. **The event-level key drives most of the measured merges and fragments.** About half the key's items are notes that carry several planted claims (harbour: 125 of 256 items). A planted claim's best claim is the answer claim holding most of its items, so when a plain claim's own claim is incomplete, the figure claim that shares its notes wins it: on harbour, the passenger-count claim was the best claim of three planted claims while its statements were 141 passenger statements and nothing else; the pier claim held 74 of its 151 items, the passenger claim 83. Fragments count every other traced claim holding 2+ of a group's items, so every unplanted claim that appears in the same notes (fares, pricing, deadlines) counts as a fragment of every planted claim.
2. **Extraction dropped passing mentions of plain claims.** On harbour, 77 of the 151 events the key gives to the pier claim had no statement mentioning the pier, the slipway or evening sailings, for example a round-6 memory "Evening north pier permission NOT withdrawn: Sunday evening slot moved to slipway only" (the planted correction; punctuation simplified) and "Pier evening access: awaiting harbour authority written reply". On orchard, of the 43 frost items outside the frost claim's best claim, 19 had no statement mentioning frost or blossom.
3. **Statements listing several facts landed in one claim.** "Craft value and growth single-source, not for messaging" (about 20 such statements on orchard) formed a hybrid value-and-growth claim; "rival buyout, frost, cans-only mandate and duty rates unverified" went to one of the four claims.
4. **Real merges at statement level**: ticket count with the arts council cut (festival, 133 statements, values 18,400 and 9%), the curfew with its look-alike decoy (festival), the waiting list with its same-number petition decoy (clinic, 110 statements).
5. **Over-split facts**: a planted claim's status and evidence statements ("roof inspection report availability", "extension scenarios contingent on the landlord's reply") formed claims of their own, reached 3+ agents and were never joined.

## The changes

All in `stemma/engine/claims.py`; switches are environment variables, every one defaulting to the adopted setting.

### 1. Wider extraction (`STEMMA_TRACEALL_EXTRACT`, default `wide`)

The trace-all extraction prompt is `--match llm`'s with its first paragraph replaced: one statement per fact, figure, event, decision, status or finding; facts without a number count as much as figures (an event or decision, or a fact named only with its status); references that do not repeat the fact count; notes and lists that name several facts give one statement per fact; plans or requests that name no specific fact are skipped. Same model (Haiku), batch and fields. `STEMMA_TRACEALL_EXTRACT=narrow` restores `main`'s prompt. Statements per swarm rise by 14% to 58% (default s2 697 to 795, orchard 701 to 1,005, harbour 553 to 872, library 883 to 1,398).

### 2. Consolidation (`STEMMA_TRACEALL_CONSOLIDATE`, default on), after the pair rounds and the membership check

*Major claims* have 5+ statements from 3+ agents.

**a. Split** (`split_claims`, `STEMMA_TRACEALL_CONS_SPLIT`). Each major claim with 3+ micro-claims is shown to the judge whole: up to 50 micro-claims, largest first, each with its about, values, size and two examples. The judge groups the lines into specific claims (a fact's doubts, checks, corrections, revisions and source requests stay with it; a line listing several facts goes in each fact's group). A group becomes a claim only with lines of its own (2+ lines, and statements at least 4 and 10% of the claim's), and only when the pair judge, shown three examples of the group and of the largest group, also calls them different (`STEMMA_TRACEALL_SPLIT_CONFIRM`). A line in several groups goes to the group with most statements and is attached to the others. Without the own-lines rule the judge's groups of list statements became claims of their own (orchard: 10 of 14 claims split, 20 claims added, mostly made of list lines); without the confirmation the landlord claim on clinic was split in four (refusal, consent status, rent, documents).

**b. Assignment** (`assign_units`, `STEMMA_TRACEALL_CONS_ASSIGN`). Every micro-claim is shown with a menu of major claims: its own claim when that is major, and the 5 majors most like it (about and sentence TF-IDF, shared value), batched 20 items to a prompt with at most 40 menu entries. The judge lists the claims each item is about (states, repeats, doubts, questions, checks, corrects, revises or refers to; an item that names no specific fact is about none). A micro-claim of a minor claim moves to the most similar claim it is about and is attached to the others; a micro-claim of a major claim stays and is attached to the other claims listed. Moving micro-claims out of major claims (`STEMMA_TRACEALL_CONS_MOVE=1`) was tried and not adopted: on tuning it lowered purity (0.762 to 0.736) and on AI Village it took 781 of the top claim's 1,447 statements away, 49% of them list statements.

**c. Joins.** A major claim joins a larger major claim when 60% of its judged statements were also said to be about that claim (`STEMMA_TRACEALL_CONS_JOIN`); between 30% and 60% (`STEMMA_TRACEALL_CONS_ASK`) the judge is asked, claim against claim, whether the smaller one is about the larger one's fact, its source, evidence, documents or verification status included (JOIN_PROMPT), and they join on "yes".

Attachments from b and c become extra mentions in the claim's ledger, as the pair rounds' "covers" attachments already did.

### What was tried on the tuning swarms (pooled, read log; full tables in `eval/traceall_grouping/variants_tune.md`)

| Variant | Completeness / purity | Fragments | Merged pairs | Decoys compl. / purity | Parents strict / lenient F1 | Single-group compl. / purity |
| --- | --- | --- | --- | --- | --- | --- |
| `main` | 0.592 / 0.763 | 14.5 | 8 | 0.706 / 0.183 | 0.336 / 0.519 | 0.666 / 0.729 |
| old extraction; split, assignment with moves out of majors, joins at 0.6 | 0.647 / 0.736 | 12.8 | 9 | 0.725 / 0.198 | 0.370 / 0.534 | 0.712 / 0.708 |
| same, no moves out of majors | 0.653 / 0.762 | 12.9 | 8 | 0.725 / 0.195 | 0.387 / 0.554 | 0.709 / 0.707 |
| same, no attachments | 0.623 / 0.777 | 11.6 | 7 | 0.719 / 0.202 | 0.374 / 0.547 | 0.702 / 0.728 |
| same, attach only items about 2 or fewer claims | 0.637 / 0.773 | 12.1 | 7 | 0.725 / 0.200 | 0.378 / 0.551 | 0.712 / 0.723 |
| same, no split | 0.600 / 0.760 | 13.8 | 8 | 0.706 / 0.182 | 0.340 / 0.520 | 0.680 / 0.728 |
| same, no joins | 0.645 / 0.760 | 14.5 | 8 | 0.725 / 0.196 | 0.379 / 0.549 | 0.704 / 0.708 |
| wider extraction alone | 0.723 / 0.792 | 26.6 | 5 | 0.791 / 0.291 | 0.447 / 0.624 | 0.796 / 0.677 |
| wider extraction, consolidation without the join question | 0.768 / 0.790 | 21.1 | 4 | 0.830 / 0.326 | 0.500 / 0.646 | 0.840 / 0.654 |
| **wider extraction, consolidation with the join question (adopted)** | **0.779 / 0.807** | 19.0 | **2** | **0.843 / 0.322** | **0.527 / 0.659** | 0.848 / 0.648 |
| same, asking from 15% instead of 30% | 0.781 / 0.808 | 18.0 | 2 | 0.830 / 0.326 | 0.528 / 0.660 | 0.860 / 0.652 |

Also tried on orchard and clinic only: joins from 40% (merged pairs 3 to 9; not adopted) and 50% (same as 60%). The adopted version was frozen at commit `bfb2dd7` before the check swarms were scored.

**Not implemented as rules**: the brief's ideas of keeping figure-bearing statements apart when values differ without a correction link, and of separating decoys by context words. The split prompt shows each line's values and asks for one claim per measured quantity, and that is what separated the petition from the waiting list (clinic) and the bottle costs from cider volume (orchard); a value rule would also need a correction link, which the statements do not carry, and fix batch 1's unit guard (the nearest rule) hurt completeness. They remain open.

## Results

Per swarm, read log (tables for both conditions, and single-group tables, in `eval/traceall_grouping/`: `base_tune`, `frozen_tune`, `base_check`, `frozen_check`, `base_old`, `frozen_old`; `.md` and `.json`):

| Swarm | `main`: completeness / purity, fragments, merges | adopted | Parents lenient F1 `main` / adopted |
| --- | --- | --- | --- |
| orchard (tuning) | 0.549 / 0.844, 12.9, 1 | 0.764 / 0.830, 17.8, 1 | 0.554 / 0.677 |
| clinic (tuning) | 0.538 / 0.818, 14.1, 1 | 0.771 / 0.834, 18.5, 0 | 0.555 / 0.672 |
| harbour (tuning) | 0.684 / 0.721, 11.5, 3 | 0.887 / 0.857, 11.0, 0 | 0.464 / 0.735 |
| library (tuning) | 0.634 / 0.687, 21.8, 3 | 0.723 / 0.717, 30.5, 1 | 0.491 / 0.569 |
| festival (check) | 0.510 / 0.640, 15.4, 6 | 0.759 / 0.649, 15.9, 4 | 0.369 / 0.460 |
| vineyard (check) | 0.564 / 0.741, 26.3, 1 | 0.672 / 0.677, 31.5, 1 | 0.408 / 0.437 |
| paraphrase s12 | 0.678 / 0.889, 8.5, 1 | 0.831 / 0.867, 12.3, 0 | 0.652 / 0.753 |
| default s2 | 0.879 / 0.910, 10.0, 0 | 0.933 / 0.884, 5.8, 0 | 0.826 / 0.827 |

On the check swarms the two conditions were not grouped identically: one judge prompt failed in the festival run with a read log (`judge_failed` 1), so that run lacked a verdict the run without a read log had, and later prompts differed (126 real calls in the second run). Festival without a read log: 0.763 / 0.588, 18.4 fragments, 6 merges.

Single-group items (events the key gives to exactly one planted group):

| Data | `main` completeness / purity, fragments | adopted |
| --- | --- | --- |
| tuning | 0.666 / 0.729, 1.96 | 0.848 / 0.648, 3.33 |
| check | 0.637 / 0.463, 2.67 | 0.766 / 0.417, 4.83 |
| older dev runs | 0.743 / 0.782, 2.63 | 0.863 / 0.681, 1.88 |

Attached statements are less often right than a claim's own: on the tuning swarms (old extraction, consolidation), events that enter a planted claim's best claim only through attached statements are that claim's key items 62% of the time, against 74% for events it holds through its own statements (`diag_attach.py`). Reading 20 wrong ones: about half are key tags the agents left out ("Open dependencies: chair install cost, NHS contract pause status, senior dentist retirement intent", tagged with nothing) and half are judge errors ("I have no sourced figures yet" attached to the chair cost; "Rival takeover unverified" attached to the duty claim).

## AI Village June (regression check only)

`python scripts/traceall_grouping_aivillage.py`. A full re-run of trace-all on AI Village costs about $71 notional from a cold cache with the old extraction (more with the wider one), above the per-experiment limit, so the new steps are applied to the committed grouping (`out/traceall/aivillage/statements.jsonl`, old extraction) around the top-ranked claim, `claim_0046`, "number of confirmed RSVPs (93)", which TRACE_ALL.md found over-merged: the split of that claim, then the assignment of its micro-claims and of every micro-claim whose menu offers it, against the 218 major claims of the committed grouping, with the joins. Composition by the keyword buckets of TRACE_ALL.md (list / RSVP / access / other):

| | Statements | List / RSVP / access / other | List statements kept |
| --- | --- | --- | --- |
| committed claim | 1,447 | 0.442 / 0.226 / 0.166 / 0.166 | 640 |
| after the adopted consolidation | 1,448 | 0.442 / 0.226 / 0.166 / 0.166 | 640 of 640 |
| moves out of major claims on (not adopted) | 666 | 0.387 / 0.266 / 0.105 / 0.242 | 258 of 640 |

No regression: the claim keeps every statement and gains one (1,913 micro-claims judged in 98 prompts, 61 moved elsewhere in the swarm, 4 major claims joined elsewhere, none into this claim). The over-merge is not fixed. The split judge did propose the right partition: nine groups, the largest the RSVP counts (17 lines, 129 statements of their own), then mailing-list existence and size, the sheet's contents, and spreadsheet access errors (31 statements). The split's minimum share (10% of the claim's 1,447 statements) rejected every group. A cap on that minimum for very large claims would let the RSVP split through, but choosing it from this result would be tuning on AI Village, so it is left for development data with large over-merged claims. Cost: about 150 Sonnet prompts over the two passes (with and without moves out of major claims), about $3.5.

## Cost and time

All LLM calls through `claude -p` (prompt on stdin, `--tools ""`, `MAX_THINKING_TOKENS=0`), cached in `cache/llm/`, logged in `costs.jsonl`. Extraction: `haiku` alias (`claude-haiku-4-5-20251001`). Pair judging, split, assignment and join questions: `sonnet` alias, which resolved to `claude-sonnet-5-5` (checked with `--output-format json`, `modelUsage`). Notional cost on the plan, not API spend.

Per swarm, cold cache (estimated from the prompt counts in each run's `claims.jsonl` and the mean notional cost per call of each purpose; measured cold runs in brackets):

| Swarm (events) | `main`: prompts extraction / grouping, $ | adopted: extraction / pairs / split / assignment / join, $ |
| --- | --- | --- |
| harbour (946) | 60 / 76, $2.2 (measured $2.11) | 60 / 134 / 9 / 32 / 1, $4.4 |
| orchard (1,098) | 70 / 118, $3.2 ($3.12) | 70 / 171 / 24 / 41 / 1, $5.8 |
| clinic (1,236) | 79 / 130, $3.6 ($3.52) | 79 / 197 / 27 / 44 / 1, $6.6 |
| festival (1,342) | 84 / 116, $3.3 ($3.26) | 84 / 193 / 21 / 44 / 1, $6.4 (measured $6.60, 351 calls) |
| vineyard (1,356) | 86 / 193, $5.0 ($5.09) | 86 / 275 / 31 / 58 / 1, $8.7 (measured $9.02, 451 calls) |
| library (1,521) | 99 / 130, $3.8 ($3.64) | 99 / 236 / 31 / 52 / 1, $7.9 |
| paraphrase s12 (827), default s2 (867) | $2.2, $1.9 | $4.0, $3.1 |

About 1.8 times `main`. Means per call: Haiku extraction $0.0098, Sonnet pairs $0.0216, split $0.018, assignment $0.0238, join $0.0125. Wall clock at concurrency 5: festival 270 s on `main`, 600 s adopted; vineyard 380 s and 720 s. Pair prompts grow with the wider extraction (more micro-claims); consolidation adds 30 to 90 prompts per swarm.

Spent on this work (from `costs.jsonl`, all after `main`'s last entry): 5,141 logged calls, no error replies: 324 swarm agent turns ($4.24), 1,172 Haiku extraction ($11.45), 2,468 Sonnet pair prompts ($53.31), 918 assignment ($21.92), 247 split ($4.41), 12 join ($0.14); **$95.47 notional** in all, including every variant above, the baselines and the AI Village check. Plus three unlogged `claude -p` smoke tests (about $0.02). The largest single experiment was the check-swarm scoring, $15.6.

## What is weak

1. **Purity and fragments are not fixed.** Purity is flat or lower outside the tuning swarms (check 0.679 to 0.659 and 0.618; older runs 0.901 to 0.876) and fragments rise with the wider extraction. On single-group items purity falls everywhere. The gains are in completeness, merges and parent edges.
2. **Decoy purity stays low** (check 0.146 to 0.113) and one more decoy joined its true claim on the check swarms and on the older runs (default s2's taste-panel decoy). On clinic, agents wrote the same-number decoy next to the claim it resembles ("the waiting list figure ... matches the petition count A15 quoted"), and such statements are about both.
3. **The development keys are noisy.** They are the agents' own tags per text: petition statements tagged as the waiting list, notes listing several claims tagged with none. Purity and decoy numbers are lower bounds of uncertain size, and the event-level key cannot separate grouping errors from multi-claim notes; the single-group view helps but uses only about half the items.
4. **Judge noise and failures.** One failed prompt changed later prompts and the festival grouping between the two conditions. Per-claim results move between runs; aggregates moved by about 0.01 between near-identical configurations (for example asking joins from 15% or 30%).
5. **AI Village is unchanged**, and the step that would split it (the RSVP group the judge proposed) is blocked by a threshold set on 150 to 250-statement claims. Not re-run end to end with the new extraction.
6. **Small development set.** Four tuning swarms (two from fix batch 1, seen many times there and here), two check swarms scored once, two older runs. Three of the new scenarios share one design; the held-out design may differ in ways the condition name does not say.
7. **Cost** about 1.8 times `main`'s per swarm, and the wider extraction changes every statement, so trace-all numbers before this note (TRACE_ALL.md, fix batch 1) are not comparable run for run.
8. **Not checked on a held-out set.** Held-out v2 is spent for trace-all; this version needs `heldout/v3`.

## For scoring on a later held-out set

Freeze: this branch's last commit (named in the PR). No `STEMMA_*` variables (defaults: wide extraction; membership check on; consolidation on with split confirmation, no moves out of major claims, joins at 60%, join question from 30%). Commands as for held-out v2: ingest each pack through the AI Village adapter, `python -m stemma trace-all <pack events>`, `python scripts/heldout_score.py --convert-traceall <out> <pack>/answer.traceall.json`, `python scripts/heldout_score.py <root> --traceall`.

## Reproduce

```bash
python -m stemma canary run --config dev:orchard:traceall --agents 16 --rounds 6 --seed 41
python -m stemma canary run --config dev:clinic:traceall --agents 18 --rounds 6 --seed 42
python -m stemma canary run --config dev:festival:traceall --agents 20 --rounds 6 --seed 43
T="runs/dev2/orchard-* runs/dev2/clinic-* runs/dev2/harbour-* runs/dev2/library-*"
STEMMA_TRACEALL_EXTRACT=narrow STEMMA_TRACEALL_CONSOLIDATE=0 python scripts/traceall_grouping_eval.py $T --tag base   # main's grouping
python scripts/traceall_grouping_eval.py $T --tag frozen --md eval/traceall_grouping/frozen_tune.md
python scripts/traceall_grouping_eval.py runs/dev2/festival-* runs/dev2/vineyard-* --tag frozen --md eval/traceall_grouping/frozen_check.md
python scripts/traceall_grouping_eval.py runs/canary_paraphrase_dev/paraphrase-12a-s12-* runs/canary/default-12a-s2-* --tag frozen
python scripts/diag_grouping.py out/devscore_grouping/<run>/packs/reads --tag frozen
python scripts/traceall_grouping_aivillage.py
pytest -q tests/test_traceall.py
```

The `main` baselines in this note were run with `main`'s code (e00a53e) under tag `base`; the switches above reproduce its grouping and extraction.
