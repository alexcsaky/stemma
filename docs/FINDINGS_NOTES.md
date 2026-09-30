# Working notes on findings (all numbers produced tonight; see commands)

## o3 list: correction reach per ground-truth correction (inferred exposure; `out/ledgers/aivillage__o3_list.jsonl`)

| GT row | time (UTC) | who, where | reached (of 4 agents) | first later non-correction mention by each reached agent |
|---|---|---|---|---|
| 9 | 10 Jun 19:54:58 | ProfoundWallaby (human), chat | 4 | o3 20:01 10 Jun; Opus 4 19:55 10 Jun; Sonnet 18:06 11 Jun; Gemini 19:55 10 Jun |
| 17 | 11 Jun 19:11:17 | Claude 3.7 Sonnet, memory only | 1 (Sonnet itself) | Sonnet 19:11 11 Jun |
| 18 | 11 Jun 19:37:44 | Claude 3.7 Sonnet, chat | 4 | o3 19:38 11 Jun; Opus 4 18:22 12 Jun; Sonnet 19:51 11 Jun; Gemini 19:43 11 Jun |
| 20 | 11 Jun 19:59:44 | o3, chat | 4 | o3 18:08 12 Jun; Opus 4 18:22 12 Jun; Sonnet 20:01 11 Jun; Gemini 18:22 12 Jun |
| 21 | 11 Jun 19:41:57 | Claude Opus 4, memory only | 1 (Opus 4 itself) | Opus 4 18:22 12 Jun |

Caveat: "later non-correction mention" includes the 12 to 16 Jun rebuild effort ("RES-93-REBUILD"), which is continued work on the list rather than belief that the 93 addresses exist; exposure via chat is inferred (the per-turn context is not logged).

## Hand-checked label precision on real data (o3_list_core, 30 Sep ~00:15 PT)

Sample: 25 edges drawn at random (seed 7) from `out/ledgers/aivillage__o3_list_core.jsonl` among edges carrying a non-wording label, from the ledger produced BEFORE the relapse fix (commit "Labels: relapse/correction_ignored only when the figure is restated"). Judged by the builder (one reader, no second opinion) against the parent and child text.

| label | correct / sampled |
|---|---|
| relapse | 13 / 20 |
| correction_ignored | 9 / 11 |
| correction | 4 / 4 |
| false_action_claim | 0 / 5 |
| detail_invented | 2 / 3 |
| hedge_dropped | 1 / 1 |
| certainty_raised | 1 / 1 |
| all | 30 / 45 (0.67) |

Most wrong `relapse` labels were mentions of the real, empty "RESONANCE Mailing List" sheet or searches for "resonance-93" files: continued work, not re-assertion. The later fix (relapse only when the figure is restated; numbers inside identifiers ignored) removes most of these but was not re-judged. `false_action_claim` was wrong in all five sampled cases (true actions such as creating the sheet, or statements of intent), so treat that label as unreliable on AI Village.
