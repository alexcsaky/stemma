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
