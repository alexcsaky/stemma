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
