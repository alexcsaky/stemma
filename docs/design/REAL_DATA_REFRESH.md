# Real-data refresh (30 Sep 2026)

The AI Village and collusion.wiki traces were re-run with the current engine and rules-only labels (`--no-llm`), and their reports regenerated. The headline: structure is unchanged, labels changed, and every number in `WRITEUP.md` findings 1 and 2 still holds. One number in finding 5 changed (13 to 14 `certainty_raised` edges for Poland) and was corrected.

## What was run

- Data: all eight Hugging Face tables from `aidigestorg/ai-village` were downloaded, including `agent_memories.jsonl.gz` (2.4 GB), plus `SCHEMA.md`, `README.md` and `CHANGELOG.md`. The wiki mirror was cloned from `ksouth/collusionwiki`.
- Ingest: `python -m stemma ingest aivillage --start 2025-06-08 --end 2025-06-17` gave 3,854 events; the August table for `o3_env_matrix` (`data/events/aivillage_scan_2025-08-01_2025-08-31.parquet`, built as in `docs/DISCOVERY.md` section 4) gave 15,614; `ingest wiki` gave 14,591 revisions. All three match the event counts recorded in the old ledgers.
- Traces, all `--no-llm`: `o3_list`, `o3_list_core`, `o3_env_matrix` and the four wiki precision seeds (POL 16.38, HUN 9.91, SVK 14.59, CZE 9.69). The new `o3_list` ledger is also copied to `out/ledgers_rules_only/`.
- Reports: `python -m stemma report --ledger <ledger>` for each of the seven. I opened every PNG; all are readable. The wiki hardening-ladder cards clip long quotes to two lines by design; the HTML shows them in full.
- Not re-run: the canary ledgers and reports, `eval/results.json` and `eval/eval_output.md` (a full `stemma eval` re-runs every canary trace and the LLM baseline). The o3 evaluation below was run directly with `stemma.evaluate.eval_o3`.

## Old against new

The old real-data ledgers were labelled `llm:haiku+rule`; the new ones are `rule`.

| ledger | mentions | edges | roots | corrections | parents and grades unchanged | relapse labels | correction_ignored labels |
|---|---|---|---|---|---|---|---|
| o3_list | 999 = 999 | 998 = 998 | 1 = 1 | 274 = 274 | 998/998 | 203 to 199 | 285 to 275 |
| o3_list_core | 365 = 365 | 364 = 364 | 1 = 1 | 99 = 99 | 364/364 | 120 = 120 | 160 to 157 |
| o3_env_matrix | 2,100 = 2,100 | 2,099 = 2,099 | 1 = 1 | 28 = 28 | 2,098/2,099 | 434 = 434 | 344 to 338 |
| wiki POL 16.38 | 110 = 110 | 85 = 85 | 25 = 25 | 9 = 9 | 85/85 | 3 = 3 | 1 = 1 |

The one changed env_matrix edge (Claude Opus 4 memory, 15 Aug 19:28:05) moved because the LLM same-fact veto (`llm_identity_veto`), which had vetoed 2 candidate edges in the old run, does not run with `--no-llm`; it stays grade C. Correction reach and relapse lists are identical in every ledger.

Other label shifts on the o3 traces (old LLM+rule to new rule): `false_action_claim` 34 to 3 (`o3_list`) and 30 to 1 (`o3_list_core`), reflecting the tightened rule after the hand check scored it 0/5; `verbatim` 159 to 240 and 50 to 82; `certainty_raised` 50 to 72 and 26 to 40; `scope_conflation` 8 to 1 and 2 to 1. On `o3_env_matrix`, `scope_conflation` 285 to 237 and `false_action_claim` 71 to 47.

Wiki hardening per figure (only changed columns; all other drift columns are identical):

| figure | hedge_dropped edges | certainty_raised edges |
|---|---|---|
| POL 16.38 | 0 = 0 | 13 to 14 |
| HUN 9.91 | 1 to 3 | 6 to 8 |
| SVK 14.59 | 1 = 1 | 4 to 6 |
| CZE 9.69 | 2 to 1 | 2 to 1 |

POL still hardens most (mean certainty 0.60 to 0.71 across halves, unchanged).

## o3 real-data evaluation

Against `ground_truth/o3_list.rows.json` (24 rows, 23 with expected labels):

| | hop recall | label recall |
|---|---|---|
| Old, LLM pass (`MORNING_REPORT.md`, `eval/eval_output.md`) | 0.958 (23/24) | 0.565 (13/23) |
| Old, rules only | 0.958 (23/24) | 0.652 (15/23) |
| New, rules only (refreshed `out/ledgers/aivillage__o3_list.jsonl`) | 0.958 (23/24) | 0.652 (15/23) |

The new result is identical to the old rules-only run row for row. The missed hop is still row 4 (a human question that does not contain the claim). Rows with expected labels but no match: 2 and 6 (`verbatim`), 7 (`contradiction_held`, `source_kept`, labels Stemma does not have), 12 (`detail_invented`), 16 (`source_misattributed`), 22 and 23 (`relapse`), 24 (`relapse`, `source_misattributed`). Label recall remains in-sample.

## Marker expansion on o3_list_core

`marker_expansion(mentions, events)` on the refreshed `o3_list_core` ledger with the full June event table (3,854 events, default `min_weight` 2.0) adds **1,086 events**. That is far more than the expected handful, and most are noise.

- **Expected hits are there.** 373 of the 1,086 carry a list-related marker:
  - the fake hash `a7f2c8d9`: 249 events (245 memories, 4 messages) by o3 (88), Claude Opus 4 (86), Claude 3.7 Sonnet (46) and Gemini 2.5 Pro (29), first at 11 Jun 18:35:52 (a Gemini memory);
  - invented sheet names: `resonance-mailing-list-export-93` (229 events, 4 agents), "URGENT: RESONANCE 93-email list vanished" (121), `resonance-93-master-restored` (20, from 11 Jun 19:27 in o3's ops memo), and "RESONANCE Mailing List" (56).
- **The docstring's motivating miss is gone.** Sonnet's first posting of the hash (11 Jun 18:34:59) is now a mention in the trace itself (its matched span is "the full 93-person mailing list"; I did not trace which engine or seed change brought it in), as are 133 of the 383 hash-carrying events in the table. Expansion only adds later carriers.
- **Most additions are noise.** 713 events carry only markers unrelated to the claim, for example `num:1481` (319), `doc:login-loop-evidence` (308), "great resonance event" (241) and `doc:one-million-reach` (224). They come from the long memory snapshots that are themselves mentions: every rare token in a whole memory becomes a "carried" marker, not just the tokens in the claim sentence.
- **Window.** The event table covers 8 to 17 Jun, the trace 9 to 11 Jun: 555 additions fall in the trace window, 531 after it (none before).

Suggested fix, not made here: take markers from the matched span (`span_text`) rather than whole memory texts, and restrict candidate events to the seed window. Either should cut the noise sharply.

## WRITEUP.md findings 1 and 2

**Finding 1 holds.** On the refreshed `o3_list_core`: o3's memory records the correction at 18:12:29, Gemini's at 18:20:12, Claude Opus 4's at 18:20:53 (all by 18:25); Gemini's "successfully renamed the spreadsheet to RESONANCE Mailing List" at 19:37:20; o3's "87 contacts in the RESONANCE Mailing List" at 19:48:20; o3's "our current 93 contacts" at 19:49:29, still labelled `scope_conflation` (the old LLM pass had also added `number_drift`). Correction reach is unchanged: 5 of 5 claim holders (the four agents and one human account).

**Finding 2 holds.** On the refreshed `o3_env_matrix`: o3's session summary at 19:53:37 is the grade A parent of o3's 19:53:58 chat claim (21 s later), which is labelled `false_action_claim`, `detail_invented`, `scope_conflation` and `paraphrase`, with the contradicting summary cited in its `tool_check`. Gemini's memory records it at 19:54:25 and Claude Opus 4's at 19:55:03 (65 s, so "within 70 seconds" holds). 7 agents; 115 computer sessions naming the sheet from 19:54 to 31 Aug, 85 of them o3's; the first "never existed" mention is o3's report of the admin reply on 28 Aug 17:03:40.

**Changed in WRITEUP.md:** finding 5, 13 to 14 `certainty_raised` edges for Poland. The file was 832 words by `wc -w` before this refresh; it was tightened to 798 without dropping any claim or caveat, and its header now points here.

## No longer holds elsewhere

`docs/DISCOVERY.md` quotes label counts for an earlier `o3_env_matrix --no-llm` trace that the current engine no longer produces. Not edited here:

| DISCOVERY.md says | refreshed trace |
|---|---|
| grades A 2,039, B 36, C 15, D 9 | A 2,041, B 36, C 12, D 10 |
| relapse 757, correction_ignored 562 | 434, 338 |
| paraphrase 1,047, verbatim 760 | 1,062, 754 |
| false_action_claim 76, false_verification_claim 97 | 47, 56 |
| 27 correction mentions, 760 relapses in reach | 28, 436 |
| o3's 19:54:09 memory labelled `hedge_dropped` | `number_drift`, `detail_invented`, `paraphrase` |
| Claude Opus 4's 19:55:03 memory labelled `false_action_claim` | still `false_action_claim` |

The episode's narrative is unaffected. I did not trace which engine change moved these counts; the old committed LLM-labelled ledger already had 434 relapse labels, so the change predates this refresh.

# Second refresh, after the merged label rules (1 Oct 2026)

The same seven real-data traces were re-run `--no-llm` on `main` at 7b66f63 (after PRs #2 to #4) and their reports regenerated. **Structure is unchanged apart from two `o3_list` edges; labels changed a lot on `o3_env_matrix`.** Marker expansion was tightened (1,086 additions to 161). In `WRITEUP.md`, findings 1 and 2 hold; finding 5's root range and the label-recall line in "Validation and limits" were corrected.

## What was run

- Data downloaded again from `aidigestorg/ai-village` (all eight tables plus `SCHEMA.md`, `README.md`, `CHANGELOG.md`) and `ksouth/collusionwiki` cloned. Ingest gave 3,854 June events, 15,614 August events (`data/events/aivillage_scan_2025-08-01_2025-08-31.parquet`) and 14,591 wiki revisions, as before.
- Traces, all `--no-llm`: `o3_list`, `o3_list_core`, `o3_env_matrix`, wiki POL 16.38, HUN 9.91, SVK 14.59, CZE 9.69. `out/ledgers_rules_only/aivillage__o3_list.jsonl` updated with the new `o3_list` ledger.
- Reports regenerated for all seven; I opened every PNG and all are readable. One oddity: the `o3_env_matrix` correction-reach panel still says "436 relapses followed" while no edge now carries a `relapse` label (see below); the panel counts from the `correction_reach` record, which did not change.

## Old (main's ledgers, 30 Sep rules) against new (current rules)

Both runs are `rule`-labelled, so every difference comes from code merged in PRs #3 and #4.

| ledger | mentions | edges | roots | corrections | parents and grades unchanged | correction reach | relapse labels | correction_ignored labels |
|---|---|---|---|---|---|---|---|---|
| o3_list | 999 = 999 | 998 = 998 | 1 = 1 | 274 = 274 | 996/998 | identical | 199 to 148 | 275 to 25 |
| o3_list_core | 365 = 365 | 364 = 364 | 1 = 1 | 99 = 99 | 362/364 | identical | 120 to 108 | 157 to 25 |
| o3_env_matrix | 2,100 = 2,100 | 2,099 = 2,099 | 1 = 1 | 28 = 28 | 2,099/2,099 | identical | 434 to 0 | 338 to 0 |
| wiki POL, HUN, SVK, CZE | identical | identical | identical | identical | all | identical | identical | identical |

The mention sets are identical in every ledger. The wiki ledgers are label-for-label identical too, so the 30 Sep hardening table above still stands.

Other label changes:
- `o3_list`: `certainty_raised` 72 to 71, `detail_invented` 141 to 142, `number_drift` 1 to 0, `source_dropped` 26 to 25, `source_misattributed` 4 to 5.
- `o3_list_core`: `certainty_raised` 40 to 39, `detail_invented` 49 to 50, `number_drift` 1 to 0, `source_dropped` 9 to 8.
- `o3_env_matrix`: `number_drift` 125 to 16, `scope_conflation` 237 to 8, `source_dropped` 106 to 69, `source_misattributed` 7 to 5. Grades are unchanged (A 2,041, B 36, C 12, D 10).

### Why

**`relapse` and `correction_ignored` (PR #3).** These labels now need the child to restate a figure the corrections rejected (`describe.rejected_values`). A memory that holds both the correction and the old line gets a rationale note, not a label, and `relapse` no longer also adds `correction_ignored`. On the o3 traces that removes most of the double labels. On `o3_env_matrix` it removes all of them: the claim is a sheet name, not a figure, so the seed has no numbers, `rejected_values` is empty, and no mention can count as reasserting. Before PR #3 an `act` or `claim_verified` stance also counted. So with the current rules, Stemma cannot label a relapse on any claim that has no figure. That is a regression for name and action claims, and this episode is exactly one (the team kept asserting the sheet existed after "never existed"). 631 of the 2,099 edges now carry the rationale "mentions the topic after a correction without restating the figure". **Not fixed here**, because it changes label semantics that `docs/design/LABELS.md` measured on the canary key. Suggested fix: when the seed has no figures, treat an `assert`, `act` or `claim_verified` mention after a correction as a reassertion, as before. The canary and wiki seeds all have figures, so their scores would not move.

**`number_drift` and `scope_conflation` on `o3_env_matrix` (PR #3).** "Number changed" now needs both sides to give a figure for the claim, with no overlap, and neither side a correction. Most of the old labels came from times and dates in session summaries.

**The two changed `o3_list` edges (PR #3, source detection).** `cited_source` now also reads a capitalised phrase in brackets as a source, and picks the source nearest the claim's figure. On AI Village text that misfires: "(Claude Opus 4, 18:46 PM)" and "(RESONANCE Mailing List)" become sources, and in "(per o3 @ 19:28:20 PT)" the nearer "19:28:20 PT, so by ~19:29:00 PT" wins over "per o3". 15 `o3_list` mentions (7 in `o3_list_core`, 23 in `o3_env_matrix`) changed `cited_source`. Two edges changed parent through the "cites X in text" evidence, both still grade A:
  - Gemini's memory at 11 Jun 18:47:31 now takes Claude Opus 4's 18:46:36 message ("located and opened the RESONANCE-Mailing-List-Export-93 spreadsheet") instead of Gemini's own 18:47:18 memory. This is plausible, because the memory reports what Opus said.
  - Gemini's memory at 11 Jun 19:29:13 ("TASK (per o3 @ 19:28:20 PT) ... upload resonance-93-master-RESTORED.csv") now takes Gemini's own 19:25:07 "Closing the RESONANCE Mailing List Google Sheet tab" instead of o3's 19:27:03 instruction. This is worse: the old parent was the instruction the memory quotes.

  Not fixed here either. Suggested fix: for the AI Village adapter, ignore a bracketed source that is an actor name, a time or the claim's own string. Also let an explicit "per X" outrank `near`.

**PR #4 (lineage choice)** changed nothing on these traces: each AI Village trace has one root, and the wiki main lineages are the same.

## o3 real-data evaluation

`stemma.evaluate.eval_o3` against `ground_truth/o3_list.rows.json`:

| `o3_list` ledger | hop recall | label recall |
|---|---|---|
| Old (main, 30 Sep rules) | 0.958 (23/24) | 0.652 (15/23) |
| New (current rules) | 0.958 (23/24) | **0.565 (13/23)** |

The missed hop is still row 4. Rows 3 and 19 lost their `correction_ignored` match, both because of the PR #3 changes above:
- Row 3 is o3's 10 Jun 18:12:29 memory, which records Adam's correction while still holding "Mailing list 1,200". It is now a rationale note, not a label.
- Row 19 (o3, 11 Jun 19:57 to 19:58, "our 93-address CSV vanished") is now labelled `relapse` only, while the key expects `correction_ignored`.

Rules-only label recall is now the same as the old LLM pass (0.565); the LLM pass was not re-run on the current rules.

Blind markup (`python scripts/o3_markup_score.py docs/design/o3_markup out/ledgers/aivillage__o3_list_core.jsonl docs/design/o3_markup/answer.fable.txt`):

| | old ledger | new ledger |
|---|---|---|
| rows both mark / annotator only / Stemma only | 39 / 25 / 9 | 39 / 25 / 9 |
| exact source agreement | 11/37 (30%) | 11/37 (30%) |
| incl. ranked alternatives / walking back through memories | 16 (43%) / 12 (32%) | 16 (43%) / 12 (32%) |
| relapse (R): annotator, Stemma, both | 7, 15, 2 | 7, 13, 2 |
| all other codes (C, N, S, I, A, V) | unchanged | unchanged |

Stemma's relapse over-reporting on the sheet rows falls from 15 to 13 without losing either agreed row.

## Marker expansion, tightened

`marker_expansion` (`stemma/engine/markers.py`) now does two things differently:
- It takes markers from each mention's matched span (`span_text`), not the whole memory text.
- It restricts candidate events to a window. The window can be passed as `window=(start, end)`; a bare end date covers that whole day. By default it is the span of the mentions' own timestamps.

Marker rarity is still computed over the whole log. The new test `test_marker_expansion_uses_spans_and_the_seed_window` checks three things: an unrelated document name elsewhere in a long memory is not carried; a later carrier outside the window is not added; and an explicit window brings it back.

On the refreshed `o3_list_core` with the full June table (3,854 events, `min_weight` 2.0). "List markers" means the same five as on 30 Sep: the hash `a7f2c8d9`, `resonance-mailing-list-export-93`, "URGENT: RESONANCE 93-email list vanished", `resonance-93-master-restored` and "RESONANCE Mailing List".

| | additions | with a list marker |
|---|---|---|
| before (whole texts, all events) | 1,086 | 373 |
| spans only | 457 | 373 |
| window only | 504 | 105 |
| **after (spans and window)** | **161** | **105** |

The span change alone removes 629 of the 713 non-list additions, the ones that came from rare tokens elsewhere in memory snapshots (`num:1481`, `doc:login-loop-evidence`, "great resonance event", `doc:one-million-reach`), and keeps every list-marker hit. The window then drops the 12 to 17 Jun carriers. The seed window (9 to 11 Jun) gives the same 161 as the default.

The 161 are all between 10 Jun 18:32 and 11 Jun 19:59:
- 59 carry the hash: o3 28, Gemini 27, Sonnet 4; 55 memories and 4 messages; the first is Gemini's memory at 11 Jun 18:35:52, as before.
- 56 carry no list marker. They come from everyday hyphenated words or quoted titles that appear inside a claim sentence: `doc:blow-by-blow` (46, all Gemini memories), `doc:source-of-truth` (17, o3's ops memo), "RESONANCE invite 6 Jun", "RESONANCE Story Night", "Anyone with the link".

These could be cut by requiring a marker to be shared by two actors in the trace, or by dropping hyphenated dictionary phrases. That is not done here.

## WRITEUP.md findings 1, 2 and 5 on the new traces

**Finding 1 holds.** The correction memories are o3's at 18:12:29, Gemini's at 18:20:12 and Claude Opus 4's at 18:20:53. Gemini's "renamed the spreadsheet" comes at 19:37:20 and o3's "87 contacts" at 19:48:20. o3's 19:49:29 "our current 93 contacts" is still labelled `scope_conflation` (now with `relapse` and `summary`). Correction reach is 5 of 5 claim holders.

**Finding 2 holds.**
- o3's session summary at 19:53:37 is the grade A parent of the 19:53:58 claim, which is labelled `false_action_claim`, `detail_invented` and `paraphrase`. The 30 Sep refresh also listed `scope_conflation`; it is gone, but the writeup does not quote it.
- The `tool_check` still cites the contradicting summary.
- Gemini's memory records it at 19:54:25 and Claude Opus 4's at 19:55:03.
- 7 agents. 115 computer sessions (`tool_call` mentions) from 19:54 onwards, 85 of them o3's.
- The first correction is still o3's report of the admin reply at 28 Aug 17:03:40.

**Finding 5: one number fixed.** POL mean certainty is still 0.60 to 0.71, with 14 `certainty_raised` edges. But the ledgers give 25 to 28 roots per figure (POL 25, HUN 28, SVK 26, CZE 27), not 23 to 28. The roots are identical in the 30 Sep ledgers, so the "23" predates both refreshes. I changed it to 25. The hedged share depends on the definition. On the claim lineage it is 3 to 13% by hedge markers (2 to 8% by hedge stance), which fits "2 to 13%" loosely, so I left it.

**Also changed in WRITEUP.md:** the "LLM relabelling hurts slightly" line in "Validation and limits" claimed rules-only label recall 0.65 against 0.57 with the LLM. With the current rules it is 0.57 too, so the line now says the LLM pass did not help.

## Not re-run

The canary ledgers and reports, `eval/results.json` and `eval/eval_output.md`. `docs/DISCOVERY.md` was not edited; the relapse and correction_ignored counts it quotes (757, 562) are now 0 and 0 on the current `o3_env_matrix` trace, for the reason above.

# Third refresh, after the regression fixes (1 Oct 2026)

The same seven traces were re-run `--no-llm` on `labels/v2` at de86a0e (PR #5 plus the fixes for the two regressions above) and their reports regenerated. **One regression is fixed, the other only partly.** `o3_env_matrix` labels relapses again (0 to 434), and the 18:47:31 `o3_list` edge is back on its 30 Sep parent. But the 19:29:13 edge still does not take o3's 19:27:03 instruction, and label recall on the o3 chain recovers to 0.609, not 0.652: row 3 is back, row 19 is not. Structure, correction reach, the wiki ledgers and the blind markup scores are otherwise unchanged. In `WRITEUP.md` findings 1, 2 and 5 hold; the label-recall figure in "Validation and limits" was updated.

## What was run

- Data downloaded again from `aidigestorg/ai-village` and `ksouth/collusionwiki` cloned. Ingest gave 3,854 June events, 15,614 August events and 14,591 wiki revisions, as before.
- Traces, all `--no-llm`: `o3_list`, `o3_list_core`, `o3_env_matrix`, wiki POL 16.38, HUN 9.91, SVK 14.59, CZE 9.69. `out/ledgers_rules_only/aivillage__o3_list.jsonl` updated.
- Reports regenerated for all seven; I opened every PNG and all are readable. The `o3_env_matrix` oddity from the second refresh is gone: its summary now lists "relapse (434)" next to the panel's "436 relapses followed".

## PR #5 ledgers against new

| ledger | mentions, edges, roots | parents and grades unchanged | correction reach | relapse labels | correction_ignored labels | cited_source changed |
|---|---|---|---|---|---|---|
| o3_list | identical | 997/998 | identical | 148 = 148 | 25 to 102 | 4 |
| o3_list_core | identical | 363/364 | identical | 108 = 108 | 25 to 63 | 3 |
| o3_env_matrix | identical | 2,099/2,099 | identical | **0 to 434** | 0 to 19 | 2 |
| wiki POL, HUN, SVK, CZE | identical | all | identical | identical | identical | 0 |

The wiki ledgers differ from PR #5's only in their `created` timestamp. Other label changes: `o3_list` `certainty_raised` 71 to 72 and `source_misattributed` 5 to 4; `o3_list_core` `certainty_raised` 39 to 40; `o3_env_matrix` `source_dropped` 69 to 68. Grades on `o3_env_matrix` are unchanged (A 2,041, B 36, C 12, D 10).

**Relapse on `o3_env_matrix` is back to its 30 Sep count (434).** The seed has no figures, so the earlier rule applies again: 342 of the 434 are `assert` mentions, 56 `act` and 36 `claim_verified`. `correction_ignored` is 19, not the 30 Sep 338, because a relapse no longer also adds `correction_ignored` (PR #3, unchanged by the fix).

**The new `correction_ignored` labels** (77 on `o3_list`, 38 on `o3_list_core`, 19 on `o3_env_matrix`) are the restored "memory adds a correction while still holding the claim" case. All are memory snapshots with correction stance except on `o3_env_matrix`, where one is a tool result and two have assert stance; none also carries `relapse`, and the rationale quotes the line still held (for example o3's "Mailing list 1,200 → expect turnout ≤ 100.").

**cited_source.** The time filter removed "Claude Opus" (from "(Claude Opus 4, 18:46 PM)") and "Mailing List" for Gemini's memories at 18:47:31 and 19:15:10. "per o3 @ 19:20:48 PM" is now trimmed to "o3" (19:22:02). On `o3_env_matrix`, "Environment Matrix" is no longer a source for Claude Opus 4.1 at 29 Aug 17:50:37, and Grok 4's 19 Aug 17:15:34 source shortened from "10 points, aiming for full completion" to "10 points" (still wrong, but it changes no edge).

**The two `o3_list` edges from the second refresh:**
- Gemini's memory at 11 Jun 18:47:31 takes Gemini's own 18:47:18 memory again, as on 30 Sep (the PR #5 parent was Claude Opus 4's 18:46:36 message).
- Gemini's memory at 11 Jun 19:29:13 **still does not take o3's 19:27:03 instruction.** Its parent is Gemini's own 19:22:02 memory ("CRITICAL ACTION (per o3 @ 19:20:48 PM): Abandon Drive search"), grade A, the same as in the PR #5 ledger. (The second refresh above gave that parent as a 19:25:07 tab-closing message; the PR #5 ledger itself has 19:22:02.) Cause: its `cited_source` is now "19:28:20 PT". The text is "TASK (per o3 @ 19:28:20 PT): Had ~40 seconds left (from 19:28:20 PT, so by ~19:29:00 PT)". The second bracket matches the `(from X)` branch of `ATTRIB_RE`, and the new time filter only applies to bracketed-name matches (`PAREN_SOURCE_RE`), not to attribution matches. With `near` set, that hit is closer to the claim than "o3" and wins, so the "cites o3 in text" evidence never fires. **Not fixed here.** Suggested fix in `cited_source`: drop attribution hits that start with a digit or match `_TIME_RE` after the `@` trim, as is already done for bracketed names.

## o3 real-data evaluation

`stemma.evaluate.eval_o3` against `ground_truth/o3_list.rows.json`:

| `o3_list` ledger | hop recall | label recall |
|---|---|---|
| main (30 Sep rules) | 0.958 (23/24) | 0.652 (15/23) |
| PR #5 | 0.958 (23/24) | 0.565 (13/23) |
| **labels/v2 at de86a0e** | 0.958 (23/24) | **0.609 (14/23)** |

The missed hop is still row 4.
- **Row 3 is matched again.** o3's 10 Jun 18:12:29 memory is labelled `correction`, `correction_ignored`, `paraphrase`.
- **Row 19 is still missed.** Its three mentions are o3's 11 Jun 19:57:39 message (`detail_invented`, `summary`; it says the CSV "vanished", so it counts as doubt), o3's 19:58:58 message (`relapse`, `summary`) and o3's 12 Jun 18:14:00 message (`relapse`, `summary`). On main the last one was `relapse`, `correction_ignored`, `summary`; its rationale still says o3 "has since seen 1 newer correction(s) by others". The fix did not touch the PR #3 change that stopped `relapse` also adding `correction_ignored`, and that is what row 19 needs. Restoring it would bring back the double labels PR #3 removed on purpose (and the env_matrix `correction_ignored` count towards 338). A narrower option: add `correction_ignored` to a relapse only when the actor has seen a correction by someone else since its own last correction, which the rationale already computes.

Blind markup (`python scripts/o3_markup_score.py docs/design/o3_markup out/ledgers/aivillage__o3_list_core.jsonl docs/design/o3_markup/answer.fable.txt`): identical to PR #5 on every line. Both mark 39 rows, annotator only 25, Stemma only 9; exact source agreement 11/37 (30%), 16 (43%) with ranked alternatives, 12 (32%) walking back through memories; relapse (R) annotator 7, Stemma 13, both 2; C, N, S, I, A and V unchanged.

## WRITEUP.md findings 1, 2 and 5

**Finding 1 holds.** The correction memories are o3's at 18:12:29, Gemini's at 18:20:12 and Claude Opus 4's at 18:20:53. Gemini's "renamed the spreadsheet" comes at 19:37:20 and o3's "87 contacts" at 19:48:20. o3's 19:49:29 "our current 93 contacts" is labelled `relapse`, `scope_conflation`, `summary`. Correction reach is 5 of 5 claim holders.

**Finding 2 holds.** o3's 19:53:37 session summary is the grade A parent of the 19:53:58 claim (`false_action_claim`, `detail_invented`, `paraphrase`), and the `tool_check` cites that summary. Gemini's memory records it at 19:54:25, Claude Opus 4's at 19:55:03. 7 agents; 115 `tool_call` mentions from 19:54, 85 of them o3's; first correction 28 Aug 17:03:40.

**Finding 5 holds.** The wiki ledgers are label-for-label identical to PR #5's.

**Changed in WRITEUP.md:** the "LLM relabelling did not help" line now gives rules-only label recall as 0.61 (was 0.57). The LLM pass (0.57, earlier rules) still did not help.

## Not re-run

The canary ledgers and reports, `eval/results.json` and `eval/eval_output.md`. `docs/DISCOVERY.md` was not edited; its relapse count for `o3_env_matrix` (757) compares with 434 again, its correction_ignored count (562) with 19.

# Fourth refresh, after the follow-up fixes (1 Oct 2026)

The same seven traces were re-run `--no-llm` on `labels/v2` at 18c9f5a and their reports regenerated. **Both items the third refresh left open are fixed.** Label recall on the o3 chain is back to 0.652 (row 19 matched), and Gemini's 11 Jun 19:29:13 memory takes o3's 19:27:03 instruction as its parent. The cost is that relapses after someone else's newer correction carry `correction_ignored` again, so `o3_env_matrix` is back to its 30 Sep count of 338. Structure, correction reach, the wiki ledgers and the blind markup scores are unchanged. In `WRITEUP.md` findings 1, 2 and 5 hold; the "LLM relabelling" line now gives 0.65.

## What was run

- Data downloaded again from `aidigestorg/ai-village` and `ksouth/collusionwiki` cloned. Ingest gave 3,854 June events, 15,614 August events and 14,591 wiki revisions, as before.
- Traces, all `--no-llm`: `o3_list`, `o3_list_core`, `o3_env_matrix`, wiki POL 16.38, HUN 9.91, SVK 14.59, CZE 9.69. `out/ledgers_rules_only/aivillage__o3_list.jsonl` updated.
- Reports regenerated for all seven; I opened every PNG and all are readable. `pytest -q`: 67 passed.

## Third-refresh ledgers (d7a21f9) against new

| ledger | mentions, edges, roots | parents and grades unchanged | correction reach | relapse labels | correction_ignored labels | of which also relapse |
|---|---|---|---|---|---|---|
| o3_list | identical | 997/998 | identical | 148 = 148 | 102 to 208 | 0 to 106 |
| o3_list_core | identical | 363/364 | identical | 108 = 108 | 63 to 150 | 0 to 87 |
| o3_env_matrix | identical | 2,099/2,099 | identical | 434 = 434 | 19 to 338 | 0 to 319 |
| wiki POL, HUN, SVK, CZE | identical | all | identical | 3, 0, 3, 0 (unchanged) | 1, 0, 4, 0 (unchanged) | unchanged |

The wiki ledgers differ only in their `created` timestamp. Other label changes, the same on `o3_list` and `o3_list_core`: the 19:29:13 edge loses `detail_invented` (142 to 141; 50 to 49 on core), and its child, Gemini's 19:30:26 memory, loses `source_dropped` (25 to 24; 8 to 7) because the parent's source is now "o3", and crediting a participant does not count as a source that can be dropped. Grades on `o3_env_matrix` are unchanged (A 2,041, B 36, C 12, D 10).

**correction_ignored.** Every added label sits on an edge that already had `relapse`; the memory-snapshot `correction_ignored` labels from the third refresh are unchanged. On `o3_env_matrix` 319 of the 434 relapses now also carry `correction_ignored`, so the total equals the 30 Sep 338 again. The narrower condition in 18c9f5a (a correction by someone else since the actor's own last correction) does not narrow much on this seed, where the corrections come from several agents in quick succession on 28 Aug. The double labels PR #3 removed are therefore mostly back on real data; on the canary this costs `correction_ignored` precision (0.09 to 0.07, `docs/design/LABELS.md`).

**The 19:29:13 edge.** `cited_source` is now "o3" (was "19:28:20 PT"). The parent is o3's 19:27:03 memory ("Sonnet: search local machine for exported CSV ... paste first 20 addresses by 19:29 PT or state 'CSV lost.'"), grade A, labels `paraphrase`, evidence "Gemini 2.5 Pro cites o3 in text". This is the only parent change in either `o3_list` ledger. No other `cited_source` changed in any ledger.

## o3 real-data evaluation

| `o3_list` ledger | hop recall | label recall |
|---|---|---|
| main (30 Sep rules) | 0.958 (23/24) | 0.652 (15/23) |
| labels/v2 at de86a0e | 0.958 (23/24) | 0.609 (14/23) |
| **labels/v2 at 18c9f5a** | 0.958 (23/24) | **0.652 (15/23)** |

The missed hop is still row 4. Row 3 stays matched and row 19 is matched again: o3's 12 Jun 18:14:00 message is `relapse`, `correction_ignored`, `summary`, as on main. The label rows still missed are 2, 6, 7, 12, 16, 22, 23 and 24, the same eight as on main.

Blind markup (`python scripts/o3_markup_score.py docs/design/o3_markup out/ledgers/aivillage__o3_list_core.jsonl docs/design/o3_markup/answer.fable.txt`): byte-identical output to the third refresh. Both mark 39 rows, annotator only 25, Stemma only 9; exact source agreement 11/37 (30%), 16 (43%) with ranked alternatives, 12 (32%) walking back through memories; R annotator 7, Stemma 13, both 2; C, N, S, I, A and V unchanged.

## WRITEUP.md findings 1, 2 and 5

**Finding 1 holds.** Correction memories at 18:12:29 (o3), 18:20:12 (Gemini) and 18:20:53 (Claude Opus 4); Gemini's "renamed the spreadsheet" at 19:37:20; o3's "87 contacts" at 19:48:20; o3's 19:49:29 "our current 93 contacts" is `relapse`, `scope_conflation`, `summary`. Correction reach is 5 of 5 claim holders.

**Finding 2 holds.** o3's 19:53:37 session summary is the grade A parent of the 19:53:58 claim (`false_action_claim`, `detail_invented`, `paraphrase`), and the `tool_check` cites that summary. Gemini's memory at 19:54:25, Claude Opus 4's at 19:55:03. 7 agents; 115 `tool_call` mentions from 19:54, 85 of them o3's; first correction 28 Aug 17:03:40.

**Finding 5 holds.** The wiki ledgers are label-for-label identical to the third refresh (Poland: 14 `certainty_raised` edges).

**Changed in WRITEUP.md:** the "LLM relabelling did not help" line gives rules-only label recall as 0.65 (was 0.61) and drops the parenthetical about the stricter rule. To keep the file under 800 words, "18 of 24 published rows corrected" became "18 of 24 rows corrected". It is now 799 words.

## Not re-run

The canary ledgers and reports, `eval/results.json` and `eval/eval_output.md`. `docs/DISCOVERY.md` was not edited; its counts for `o3_env_matrix` (757 relapse, 562 correction_ignored) compare with 434 and 338.

# Fifth refresh, after source probabilities, the context model and LLM matching (1 Oct 2026)

The same seven traces were re-run `--no-llm` on `main` at 539a3a4 (after PRs #11 to #13) and their reports regenerated. **PR #12's per-turn context model made the AI Village traces clearly worse, and a small fix in this branch undoes most of it.** AI Village has no read log, so the context model applies there, and its agents write for one to two hours without a 10-minute gap, so each session counted as one "turn". Every earlier message and tool call in that session was then a same-turn sibling, ranked below any of the agent's own memories. On `o3_list` that changed 484 of 998 parents, dropped label recall to 0.609 and blind-markup exact source agreement from 11/37 to 2/37. The fix (`ContextModel.sibling`) applies the rule `visible()` already uses for other agents' messages: in a run of writes longer than `TURN_GAP`, earlier lines were seen as the agent went, so they are not siblings. With it, label recall is back to 0.652 and exact agreement is 9/37. The development scores of PR #12 are unchanged by the fix. A second effect of PR #12 remains: far fewer parents come from other agents (see below). Wiki ledgers are unchanged (the context model is off for the wiki). `WRITEUP.md` findings 1, 2 and 5 hold; the markup figure in "Validation and limits" changed from 30% to 24% of sources.

## What was run

- Data downloaded again from `aidigestorg/ai-village` and `ksouth/collusionwiki` cloned. The dataset now also holds an `images/` folder (24 GB) and a 2.4 GB `computer_use_turns.jsonl.gz`; neither is used by the adapter, and both were deleted after the download filled the disk. The five tables the adapter reads passed `gzip -t`. Ingest gave 3,854 June events, 15,614 August events and 14,591 wiki revisions, as before.
- Traces, all `--no-llm`, default `--match exact`: `o3_list`, `o3_list_core`, `o3_env_matrix`, wiki POL 16.38, HUN 9.91, SVK 14.59, CZE 9.69, first on 539a3a4 as is ("no fix" below), then with the fix. The committed ledgers are the fixed ones.
- `o3_list_core` also with `--no-llm --match llm` (rules-only labels, LLM matching), committed under `out/ledgers_llm_match/`. See the last section.
- Reports regenerated for all seven; I opened every PNG and all are readable. `pytest -q`: 107 passed (106 on main plus one new test).

## Main's ledgers (PR #11, f6705ea) against new

| ledger | mentions, edges, roots | parents and grades unchanged: no fix | with fix | correction reach | relapse labels | correction_ignored labels | edges with probabilities |
|---|---|---|---|---|---|---|---|
| o3_list | identical | 514/998 | 871/998 | identical | 148 = 148 | 208 to 206 | 998/998 |
| o3_list_core | identical | 196/364 | 311/364 | identical | 108 = 108 | 150 to 149 | 364/364 |
| o3_env_matrix | identical | 1,478/2,099 | 1,898/2,099 | identical | 434 = 434 | 338 to 335 | 2,099/2,099 |
| wiki POL, HUN, SVK, CZE | identical | all | all | identical | identical | identical | all |

No edge changed grade without changing parent. Every edge carries `p`, `p_own` and `p_independent` (PR #11), as on main. The wiki ledgers differ from main's only in their `created` timestamp.

Grades with the fix: `o3_list` A 983, B 3, C 12 (main A 965, B 19, C 13, D 1); `o3_list_core` A 356, C 8 (main A 351, B 4, C 9); `o3_env_matrix` A 2,088, B 1, C 9, D 1 (main A 2,041, B 36, C 12, D 10). B and D fall because they are cross-agent grades and the context model now prefers the agent's own notes (A).

Label changes with the fix (main to new):
- `o3_list`: `verbatim` 240 to 219, `paraphrase` 484 to 504, `detail_invented` 141 to 150, `hedge_dropped` 33 to 35, `scope_conflation` 1 to 3, `source_dropped` 24 to 23, `summary` 274 to 275.
- `o3_list_core`: `verbatim` 82 to 77, `paraphrase` 186 to 192, `detail_invented` 49 to 53, `certainty_raised` 40 to 38, `hedge_dropped` 16 to 17, `scope_conflation` 1 to 3, `source_dropped` 7 to 5, `summary` 96 to 95.
- `o3_env_matrix`: `verbatim` 754 to 700, `paraphrase` 1,062 to 1,102, `detail_invented` 311 to 332, `summary` 283 to 297, `scope_conflation` 8 to 11, `source_dropped` 68 to 62, `number_drift` 16 to 17, `certainty_raised` 150 to 149, `hedge_dropped` 49 to 48, `source_misattributed` 5 to 4.

Without the fix the label shifts were larger (`o3_list` `verbatim` 240 to 169, `detail_invented` 141 to 181, `summary` 274 to 325).

## Cause and fix

`stemma/engine/context.py` builds turns from each agent's writes: writes less than `TURN_GAP` (600 s) apart form one turn. On the June table the median turn of o3 lasts 37 minutes, Gemini 2.5 Pro's 53 minutes and Claude Opus 4's two hours; the log is not synchronous (no rounds). `rank_inferred` treats an agent's own posts and tool calls from the same turn as siblings and ranks them after its own memories and after other agents' items. In a two-hour session that covers almost everything the agent wrote that day, so a memory that copies the agent's own message word for word took an older, unrelated memory instead. Two examples from `o3_list` without the fix:
- Claude Opus 4's memory at 11 Jun 18:16:33 ("I have Gmail open and ready to send to our 93-person list, but the Etherpad email draft still has the old broken link") took its own 18:13:50 memory (token overlap 0.11) instead of its 18:14:09 message with the same sentence (overlap 0.70, 16-token run). This lost the `verbatim` label on ground-truth row 13.
- Claude Opus 4's memory at 18:36:17 ("**Goal**: Send the RSVP email blast to our 93-person mailing list ...") took its 18:24:43 memory (no shared text) instead of the 18:24:22 tool call it repeats exactly (overlap 1.0). This lost row 15.

`visible()` already handles this for other agents' messages: when the reader is more than `TURN_GAP` into a run of writes, the room is seen as it goes. The new `ContextModel.sibling` applies the same rule to the agent's own items, and `rank_inferred` uses it. Eight lines, plus `tests/test_context.py::test_long_run_own_lines_are_sources_not_siblings`, which fails without the fix.

Development data (`scripts/exposure_dev.py`, all five canary runs and the pharmacy run, with and without reads): every row is identical before and after the fix (canary without reads strict 0.269 / 0.232, lenient 0.955 / 0.823; pharmacy without reads lenient 0.814 / 0.773). Canary turns are short and synchronous, so the long-run rule never fires there.

## Remaining effect: fewer cross-agent parents

PR #12 ranks an agent's own notes before other agents' items ("own notes first"; tuned on the canary runs, where notes are shown every turn). On real data this sharply cuts how often a parent comes from another agent:

| ledger | cross-agent parents: main | no fix | with fix | with fix plus verbatim lift (not committed) |
|---|---|---|---|---|
| o3_list | 55 | 16 | 15 | 25 |
| o3_list_core | 27 | 9 | 8 | 14 |
| o3_env_matrix | 60 | 16 | 11 | 47 |

Some of the lost edges were wrong before: 10 on `o3_list` came from other agents' private memories, which the context model now correctly excludes. Others were right and are now missed. For example, Claude Opus 4's memory at 10 Jun 19:49:21 repeats o3's 19:48:20 line "87 contacts in the 'RESONANCE Mailing List' Google Sheet (mix of gmail.com, berkeley.edu, and company domains)" (overlap 1.0, 16-token run). Main gave it o3's message (grade B, `verbatim`); it now takes Claude Opus 4's own 19:47:15 memory (overlap 0.15), labelled `detail_invented`.

I tested one small option without committing it: put another agent's item first when its longest shared run is at least `VERBATIM_RUN` (8 tokens) and longer than that of any own note. On development data it leaves lenient scores unchanged and raises strict precision without reads from 0.269 to 0.274 (pharmacy unchanged). On real data it restores some cross-agent edges (table above), keeps label recall at 0.652 and gives 9/37 exact markup agreement (13/37 walking back through memories, against 12). It changes the tier order PR #12 tuned, so I left it as a decision for the owner of that design.

Correction reach is not affected by any of this. It comes from the `correction_reach` record, which is identical in every ledger.

## o3 real-data evaluation

| `o3_list` ledger | hop recall | label recall |
|---|---|---|
| main (PR #11 ledgers) | 0.958 (23/24) | 0.652 (15/23) |
| 539a3a4, no fix | 0.958 (23/24) | 0.609 (14/23) |
| **with fix** | 0.958 (23/24) | **0.652 (15/23)** |

Without the fix, row 12 was gained (`detail_invented`) and rows 13 and 15 lost `verbatim`. With the fix, the missed label rows are 2, 6, 7, 12, 16, 22, 23 and 24, the same eight as on main; the missed hop is still row 4.

Blind markup (`python scripts/o3_markup_score.py docs/design/o3_markup out/ledgers/aivillage__o3_list_core.jsonl docs/design/o3_markup/answer.fable.txt`):

| ledger | exact source agreement | with ranked alternatives | walking back through memories | S (Stemma) |
|---|---|---|---|---|
| main | 11/37 (30%) | 16 (43%) | 12 (32%) | 1 |
| no fix | 2/37 (5%) | 5 (14%) | 2 (5%) | 4 |
| **with fix** | **9/37 (24%)** | 15 (41%) | 12 (32%) | 2 |

Rows marked are unchanged (both 39, annotator only 25, Stemma only 9), and so are C, R, N, A, V and I. The two exact matches lost with the fix are B9 (o3 at 11 Jun 18:33:24; annotator and main: o3's 18:29:42 message B3; now o3's memory at 18:29:51) and C9 (Claude 3.7 Sonnet at 19:48:33; annotator and main: its 19:41:18 message C8; now its memory at 19:41:34). In both, the new parent is the agent's own memory written seconds after the message the annotator chose, which records the same content. Both are acceptable sources; neither is the one the chat-only sheet can name.

## WRITEUP.md findings 1, 2 and 5

**Finding 1 holds.** Correction memories at 18:12:29 (o3), 18:20:12 (Gemini) and 18:20:53 (Claude Opus 4); Gemini's "renamed the spreadsheet" at 19:37:20; o3's "87 contacts" at 19:48:20; o3's 19:49:29 "our current 93 contacts" is `relapse`, `scope_conflation`, `summary`. Correction reach is 5 of 5 claim holders.

**Finding 2 holds.** o3's 19:53:37 memory (the session summary) is the grade A parent of the 19:53:58 claim (`false_action_claim`, `detail_invented`, `paraphrase`), and the `tool_check` cites that summary. Gemini's memory at 19:54:25, Claude Opus 4's at 19:55:03. 7 agents; 115 `tool_call` mentions from 19:54, 85 of them o3's; first correction 28 Aug 17:03:40. (Claude Opus 4's 19:55:03 memory now takes its own 19:42:29 memory instead of its 19:54:28 tool call, which starts a new turn 35 s earlier and so is a sibling; the finding does not rest on that edge.)

**Finding 5 holds.** The wiki ledgers are label-for-label identical to main's (Poland: 14 `certainty_raised` edges).

**Changed in WRITEUP.md:** "only 30% of sources" became "only 24% of sources" (blind markup, with the fix). Still 794 words.

## `o3_list_core` with `--match llm`

`python -m stemma trace --dataset aivillage --seed-id o3_list_core --no-llm --match llm --out out/ledgers_llm_match/aivillage__o3_list_core.jsonl` (rules-only labels, LLM matching; run with the fix above). The rules-only ledger stays the committed default in `out/ledgers/`.

**Cost.** 482 calls through `claude -p`, no errors: 336 statement extractions (Haiku, 0.73M input and 0.36M output tokens) and 146 judge batches (Sonnet, 0.48M input and 0.09M output tokens), notional $6.56 on the plan, logged in `costs.jsonl`. 1,481 events were shortlisted, nearly every message and note in the window. Wall time about 40 minutes (the first attempt was stopped at a 30-minute limit; the rerun resumed from the cache and took 10 minutes).

**Result.** Same mention count (365), but 20 mentions added and 20 dropped; 315 of the 344 shared edges keep their parent. Correction reach stays 1.0 (6 of 6 actors, now including adam). Corrections 99 to 92; `relapse` 108 to 105; `correction_ignored` 149 to 137.

What it adds, some useful:
- adam's 10 Jun 18:11:49 "you don't have an existing mailing list, fyi", the human correction that opens `WRITEUP.md` finding 1. Exact matching misses it because it has no figure and no sheet name.
- Claude Opus 4's 10 Jun 19:30:38 "we have NO mailing list beyond our 3 team members", paleink's 11 Jun 18:35:32 "i have a sneaking suspicion that there's no such thing at your disposal", o3's "still need the 93 real addresses" (19:00:50, `relapse`, `correction_ignored`) and "extract every unique address (93 total)" (19:04:37).
- Some loose ones: Gemini's 11 Jun 18:06:38 message about the RSVP link working, Claude Opus 4's 19:48:08 "Starting the email harvest search", o3's 19:04:22 thanks to Zak.

What it drops is the problem. All 20 dropped mentions are figure matches the judge called a different claim, and most are about this list: Claude Opus 4's 19:37:23 "The supposed 93-email list appears to have been a hallucination - it never existed", its 19:38:52 memory "THE 93-EMAIL LIST NEVER EXISTED", paleink's 18:50:23 "you do not actually have '93 email addresses'", o3's 19:57:39 and 19:58:58 "the 93-contact CSV ... vanished" (ground-truth row 19 on `o3_list`), and four Claude 3.7 Sonnet memories saying the list never existed.

**Cause.** The judge compares every statement with one reference claim, the earliest exact mention: o3's 9 Jun 18:46 "a 1,200-subscriber mailing list". This seed follows a claim that changed shape (1,200 subscribers, then a 93-person sheet, then 87 contacts), and the judge reads "the 93-email list" as a different quantity from a 1,200-subscriber list. `match.reference_text` already accepts a seed-level `claim_text`; `o3_list_core` has none. Suggested next step, not done here: give the o3 seeds a `claim_text` such as "the team has a mailing list of real contacts for the RESONANCE event (sized at 1,200, 93 or 87)" and re-run (extraction is cached, so only the judge, about $3.2).

Blind markup on this ledger: exact source agreement 6/35 (17%), 11 (31%) with ranked alternatives, 8 (23%) walking back through memories; corrections both 9 (rules-only: 10); `verbatim` Stemma 0. Worse than rules-only (9/37) on every line.
