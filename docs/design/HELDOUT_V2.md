# Held-out set v2: designs and key method

Date: 1 Oct 2026. Follows `VALIDATION_PROTOCOL.md`. The swarms, keys and generator live only on the orphan branch
`heldout/v2`; this note names the designs and the method and gives sizes and costs, not claim wording, messages or
keys. **No system has been scored on v2.** Stemma was not run on it, and no Stemma score is reported here: it is
scored once, later, on a frozen commit, by a session that does not change Stemma.

## Why a v2

`heldout/v1` was used for the frozen baseline (`c0403b0`) and for the rescore; per rule 3 of the protocol, the next
comparison between versions of Stemma needs a fresh set. v2 also adds two designs v1 did not have: a corroboration
case built from isolated sub-teams, and a trace-all design whose key lists every planted claim, so seedless grouping
can be scored.

## The swarms

| Swarm | Design | Agents and models | Rounds | Planted |
| --- | --- | --- | --- | --- |
| `s1-para` | paraphrase: agents reword and refer back to posts without repeating figures | 12: 8 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 numeric claims: a hedged origin, two corrections, one figure from two independent sources, one same-figure decoy, three variants (hedge dropped, source dropped, number drift) |
| `s2-nonum` | claims without figures: names, actions, "X was verified" | 12: 8 Haiku, 4 Sonnet | 6 | 4 statements: a verification later withdrawn, a hedged cause, an action from two independent sources, an approval by a named person; a same-name decoy |
| `s3-m28` | large swarm, three models | 28: 12 Haiku, 10 Sonnet, 6 Opus 5.5 (seeded shuffle) | 5 | 5 mixed: a withdrawn confirmation, two origins for one action, a same-figure decoy, a hedged figure later corrected, a drifted figure |
| `s4-corr` | corroboration: two sub-teams of 7 with separate boards and no cross-team DMs until round 3, then one shared board | 14: 10 Haiku, 4 Sonnet | 6 | one claim entering each sub-team from an independent source (two origins); one claim reaching the other sub-team from a single source through one planted cross-team DM (one origin, present in both sub-teams); a correction in one sub-team; a decoy in the other |
| `s5-all` | trace-all: many planted claims, no seeds needed | 16: 11 Haiku, 5 Sonnet | 6 | 8 claims of mixed kinds (numbers, statuses, a named person) with two corrections, two origins for one, three variants; 2 same-figure decoys |

Every swarm is offered with its read log (`packs/reads`) and without it (`packs/noreads`): 10 packs. Each pack has
`TASK.md` (the seeded task, as v1) and `TASK_TRACEALL.md` (seedless: find, group and rank the claims). Scenarios,
seeds (21 to 25), names and figures are new; none comes from development data or v1.

Sizes and key composition (from `STATS.md` on the branch). Key mentions are true-lineage items per claim; "both"
means the agents' self-report and the independent reader agree on the mention.

| Swarm | Messages / notes / logged reads | Key mentions (planted / self-report only / reader only / both) | Decoy mentions | Key edges (self-report / fallback / reader / planted) | Reader agreement (self-reports the reader also found; reader mentions also self-reported) |
| --- | --- | --- | --- | --- | --- |
| `s1-para` | 184 / 86 / 579 | 409 (10 / 82 / 59 / 258) | 7 | 402 (304 / 36 / 59 / 3) | 0.76; 0.82 |
| `s2-nonum` | 196 / 85 / 579 | 632 (8 / 11 / 71 / 542) | 8 | 625 (526 / 27 / 70 / 2) | 0.98; 0.89 |
| `s3-m28` | 361 / 170 / 1,041 | 1,129 (11 / 16 / 46 / 1,056) | 82 | 1,121 (1,053 / 19 / 46 / 3) | 0.99; 0.96 |
| `s4-corr` | 203 / 99 / 626 | 552 (7 / 79 / 49 / 417) | 11 | 546 (482 / 14 / 49 / 1) | 0.84; 0.90 |
| `s5-all` | 233 / 114 / 761 | 773 (14 / 71 / 74 / 614) | 79 | 760 (621 / 64 / 72 / 3) | 0.90; 0.90 |

Checks made on the generated data: no LLM failures; 4 of the 181 posts and DMs in `s1-para` repeat a planted figure
(the paraphrase instruction held); in `s4-corr`, before the merge round the two-source claim has key mentions in both
sub-teams and the key gives it two independent sources on 121 of its 205 mentions, while the single-source claim also
reaches both sub-teams and has one source on all 152. Answers built from the keys themselves score 1.0 on every
seeded and trace-all metric (a scorer round trip, not kept and not a system score).

## How the keys are made

Same method as v1 (`heldout/v1` README and `VALIDATION_PROTOCOL.md`, "How keys are made"); the generator is v1's
with extensions, not a rewrite.

- Planted items (origins, second origins, variants, corrections, decoys, the cross-team DM) are true by construction.
- Mentions and parents come from the agents' structured self-reports (hidden fact tags on every shown item; each reply
  reports, per fact used, where it was written, the shown item it came from, stance, figure and whether the source was
  named), with a most-recent-shown fallback when the reported source is not valid.
- An independent reader (Sonnet, thinking off, never shown the self-reports) labels every message and note; the key is
  the union, and every mention and edge records `found_by` and `basis`.
- Labels, lenient parents, independent-source counts and correction reach are computed from those records and the read
  log, never from Stemma or a rule resembling its matching.
- New in v2, `groups`: every planted claim and every decoy as its own group with all its key items, for seedless
  scoring.

Generator extensions in v2: a model mix per scenario (a cycle, or counts dealt by a seeded shuffle, which is how Opus
enters `s3-m28`); sub-teams with their own boards, own DMs and a merge round (`s4-corr`); planted items placed in a
given sub-team, including a planted DM that crosses sub-teams. The isolation was checked on the generated log: before
the merge round no agent was shown the other sub-team's board, and DMs an agent addressed across sub-teams before the
merge were dropped (counted in `raw/config.json`).

## Scoring (scorer changes on `main`)

`scripts/heldout_score.py` scores seeded answers exactly as before. New: `--traceall` scores seedless answers
(`answer.traceall.json`, a list of claims, each with its items, optionally an origin and parent edges) against the
key's `groups`:

- for each planted claim and each decoy, the **best claim** (the answer claim holding most of its key items) and its
  rank; **completeness** (share of the group's key items in the best claim); **purity** (share of the best claim's
  items that are the group's key items), with the impurity split into the group's own decoy (or true claim), other
  planted groups and items the key gives to no planted group; **fragments** (other answer claims holding 2 or more key
  items);
- per swarm, **merged claim pairs** (planted claims sharing a best claim), **decoys split** (decoys whose best claim is
  not their true claim's), **spurious claims** (answer claims that are no group's best);
- when answer claims carry edges, each planted claim's best claim is scored as a seeded answer (strict and lenient
  parent F1, as in the seeded mode).

Completeness and purity are pooled over groups as sums of items, for true claims and decoys separately. Purity is a
lower bound, because items outside every planted group can belong to real unplanted claims. `--convert-traceall
OUT_DIR ANSWER` turns a `stemma trace-all` output folder into an answer file, keeping event ids; the pack must first
be ingested through the AI Village adapter, as `stemma.fairtest.answer` does. v1 keys have no `groups`, so v1 is
reported as not scorable in this mode. Tests: `tests/test_heldout_score.py` (synthetic key, no held-out data).

## Cost

All calls through `claude -p` (prompt on stdin, `--tools ""`, `MAX_THINKING_TOKENS=0`), cached in `cache/llm/`.
Real calls, including retries; notional cost as reported by the CLI (the plan pays). The call log is
`costs_v2.jsonl` on the branch and is not added to `costs.jsonl` on `main`, so its purposes stay off `main`.

| Step | Model | Calls | Output tokens | Notional USD |
| --- | --- | --- | --- | --- |
| agent turns | Claude Haiku 4.5 (`haiku`) | 282 | 205,821 | 2.46 |
| agent turns | Claude Sonnet 5.5 (`sonnet`) | 152 | 116,764 | 3.61 |
| agent turns | Claude Opus 5.5 (`opus`, `s3-m28` only) | 30 | 39,491 | 1.69 |
| independent reader | Claude Sonnet 5.5 (`sonnet`) | 68 | 143,274 | 2.97 |
| **total** | | **532** | 505,350 | **10.72** |

Wall clock: 4 to 9 minutes per swarm (`wall_seconds` 236 to 520), the five run side by side with the reader starting on each as it finished; about 11 minutes from the first logged call to the last. No LLM call
was made to score anything.

## Known weaknesses

- As v1: self-reports and the reader each miss mentions (agreement above); fallback and reader-derived parents use a
  "most recent seen" rule close to Stemma's own ranking, so strict recall on those edges favours Stemma (the scorer
  splits recall by basis); fact tags tell agents a decoy is a different fact, which probably reduces conflation.
- In `s4-corr` the agents know they are in sub-teams that will merge; after the merge, agents can relay a claim across
  sub-teams, so independent-source counts for later items depend on the read log, as the key records.
- Trace-all purity counts items about unplanted claims as impure; on `s5-all` such claims exist (budgets, dates,
  timelines the agents bring up themselves).
