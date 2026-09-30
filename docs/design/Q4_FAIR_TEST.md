# Q4: A fair test of Stemma against an LLM

Status: design, 30 Sep 2026. Not yet run. Written so that someone can check it is fair before any results exist.

## The question

"Does Stemma trace how a claim spreads and changes better than simply giving the logs to a strong LLM?" If the answer is no, the pitch changes to "as accurate, but reproducible, cheaper and auditable", which is only credible if this test is fair too.

## What was unfair about the overnight comparison

1. The answer key defined a claim's parent as "the most recent item the agent read before writing", and Stemma ranks parents by the same rule. Stemma was partly graded on its own definition.
2. The LLM was shown who read each item but not when, so it could not apply that rule.
3. The LLM had thinking switched off and one attempt, with no way to search the log.
4. The test swarm plants a unique coined word in every claim, so exact string matching (Stemma's strength) was enough to find mentions.
5. The code was tuned on the same kind of runs it was scored on (only 2 held-out runs, same scenario).
6. There was no comparison at all on real data.
7. **Stemma's search patterns came from the answer key.** In the canary eval, `canary_seeds` (`stemma/engine/mentions.py`) builds Stemma's seed from each claim's ground-truth record: its coined names, its number, a context pattern, **the planted correction value** (for example 12.1% for Veltrane, via `correction_regexes`), and the other claims' coined names (to exclude their sentences). The LLM analyst was given only the claim description and the seed strings. Knowing the correction value in advance makes correction tracking much easier.

## Fixes

### 1. An answer key neither system is built around

- **Causal parents (new).** For a random sample of mentions in the test swarm, re-run the writing agent's turn with the same inputs, once with and once without each candidate source item. If removing an item makes the claim disappear or change, that item was a cause. This measures what actually caused the claim, not a rule. Cost: a few re-runs per sampled mention; sample about 60 mentions per run.
- **Lenient key.** A predicted parent also counts as acceptable if it is any item with the same claim that the agent read before writing. We report strict (causal) and lenient scores side by side.
- **Real data, marked up blind.** For two or three real chains (the o3 mailing list, the new o3 sheet episode, one wiki figure), a person marks up origin, parent links and changes from the raw rows before seeing either system's output. The owner's original Appendix A table counts as independent (written before Stemma existed); the overnight session's "corrected" version does not, because it was produced while building Stemma.

### 2. Test swarms that do not favour exact matching

- Keep the current style (claims carry a unique coined name) as one condition.
- Add a cheap **masked condition** that needs no new swarm runs: replace every coined name and source name in the logs both systems see with a neutral placeholder, while the grader keeps the original logs. This removes the exact-name shortcut but keeps the agents' wording, so it is a stepping stone, not true paraphrase. (The Q2 experiments used this masking.)
- Add a **paraphrase condition**: claims have no coined name, and agents are told to write in their own words. Only the grader knows which statements belong to which claim (from the planted facts and the read log).
- Use a **different scenario** for the held-out test (not UK plant-based snacks), so that neither system's prompts or rules were tuned on it.

### 3. Identical inputs for both

- Both systems get the same swarm folder (Hugging Face layout plus `reads.jsonl` with read times; see Q1) and the same one-paragraph description of the claim.
- Neither gets hand-written search patterns, and nothing derived from the answer key (no correction values, no other claims' names). Stemma must build its seed from the same one-paragraph description the LLM gets (by rule or LLM). This needs a small change: a `seed_from_description` step, and `canary_seeds` used only by the grader.

### 4. A strong opponent, in three forms

1. **Agentic LLM analyst**: a fresh Claude Code session with the strongest available model, thinking on, the swarm folder, and permission to search and run scripts over it. Same question, same output format, a fixed time budget. This is the realistic competitor: "just point Claude at the logs".
2. **Long-context LLM analyst**: the same model given the whole log in one prompt (where it fits), thinking on.
3. **LLM with Stemma as a tool**: the agentic analyst can also run Stemma. This may well be the strongest system, and is worth reporting either way.

Plus Stemma itself (rules only, and with its LLM steps).

### 5. Rules fixed before any test data exists

- Freeze Stemma's code and the analyst prompts, and record the commit hash, **before** generating the held-out runs.
- Metrics, decided now:
  - finding mentions (precision, recall)
  - origin (correct or not)
  - parent links, strict and lenient (precision, recall, F1)
  - change labels against planted changes (per-label precision and recall)
  - correction reach error
  - decoys wrongly merged
  - cost, wall-clock time
  - consistency: run every system 3 times and report how often it gives the same answer
- Scoring is automatic against the keys. No LLM grades anything.
- Every result is reported, including ones where Stemma loses.

### 6. Size

- Held-out: at least 3 swarm runs × 2 conditions (coined name, paraphrase) × about 5 claims each = about 30 claims, plus 2 or 3 blind-marked real chains.
- Each system × 3 repeats. The agentic analyst is the expensive part: roughly 30 claims × 3 repeats = 90 sessions, which could be cut to one session per run answering all its claims.

## What we can honestly claim afterwards

- If Stemma wins on the strict and blind keys: "beats a strong LLM analyst at tracing claims, on held-out swarms and blind-marked real episodes".
- If it ties: "as accurate, fully reproducible, N times cheaper, and every link cites its evidence".
- If it loses: use the combined system if that wins, and say so plainly.

## Needed before the test can run

1. `seed_from_description`: Stemma builds its own seed (names, numbers, context words) from the claim description; the canary eval stops passing ground-truth seeds to Stemma. **Prototype done** (`stemma/engine/describe.py`, enabled with `STEMMA_CANARY_SEEDS=description`). Measured effect, rules-only Stemma over all 24 claims in the five real runs (`scripts/seed_fairness.py`):

   | Seeds | Edge precision | Edge recall | Edge F1 | Origin | Decoys merged |
   | --- | --- | --- | --- | --- | --- |
   | From the answer key (as overnight) | 0.739 | 0.822 | 0.778 | 22/24 | 20/32 |
   | From the claim sentence only | 0.654 | 0.736 | 0.693 | 22/24 | 21/32 |

   The answer-key seeds were worth about 0.085 edge F1. The first row reproduces the overnight rules-only figures exactly.

   **A second hint from the answer key, in the scorer.** `stemma_prediction` (`stemma/evaluate.py`) decides which of Stemma's lineages count as the claim by looking for the coined name in the mention text, so the scorer picks the right lineage on Stemma's behalf. Removing each hint in turn (rules-only, all 24 claims, five real runs):

   | Condition | Edge P | Edge R | Edge F1 | Origin | Decoys merged |
   | --- | --- | --- | --- | --- | --- |
   | Answer-key seeds, scorer picks lineage by coined name (overnight setting) | 0.739 | 0.822 | 0.778 | 22/24 | 20/32 |
   | Seeds from the claim sentence, scorer picks lineage by coined name | 0.654 | 0.736 | 0.693 | 22/24 | 21/32 |
   | Seeds from the claim sentence, Stemma's own "claim" lineage | 0.582 | 0.613 | 0.597 | 20/24 | 15/32 |
   | Seeds from the claim sentence, every link Stemma outputs | 0.411 | 0.736 | 0.527 | 20/24 | 21/32 |
   | Coined names masked, Stemma's own "claim" lineage | 0.379 | 0.451 | 0.412 | 16/24 | 15/32 |
   | Coined names masked, every link Stemma outputs | 0.324 | 0.607 | 0.422 | 16/24 | 21/32 |

   Reading: with no help from the answer key, rules-only Stemma scores roughly 0.41 to 0.60 edge F1, not 0.78. That is still above the overnight LLM analyst's 0.126, but that analyst was also handicapped (no read times, no thinking), so no fair comparison exists yet. The honest headline today is "about 0.6 edge F1 on its own, 0.4 without distinctive names", until the fair test runs.
2. Token masking for the masked condition (eval-time only). **Done** (`stemma/canary/mask.py`; `STEMMA_CANARY_MASK=1` for Stemma's traces).
3. A true paraphrase condition needs a new way to label mentions in the answer key, because today's key finds mentions by the coined names (`stemma/canary/claims.py`, `analyse`). Option: an LLM labels mentions against the planted facts, and a person checks a random sample of its labels.
4. The causal re-run harness (re-run one agent turn with and without a candidate source item).
5. The agentic LLM analyst harness (a fresh Claude Code session per run, fixed prompt, fixed output format, time budget). **Task packs done** (`python -m stemma.fairtest.pack <run> <out> [--mask]`): the swarm folder in the default layout plus `TASK.md` (plain claim descriptions and the answer format); the answer key and claim mapping are written outside the pack. `score_answer` grades any `answer.json` with the same scorer as `stemma eval` (tested: a perfect answer scores 1.0, an empty one 0). **Stemma answers packs too** (`python -m stemma.fairtest.answer <pack>`): it ingests the pack's swarm folder through the Hugging Face adapter, builds seeds from `TASK.md`, traces rules-only and writes `answer.stemma.json` in the analyst's format; its own "claim" lineage is the answer. First result, masked pack of run `default-12a-s2`: edge F1 0.626 / 0.600 / 0.437 / 0.392 on the four claims, origin correct on all four. All runs (`eval/fairtest_stemma.md`, `scripts/fairtest_stemma.py`): strict edge F1 0.583 with names visible and 0.402 masked; **lenient key done** (`acceptable_parents` in `stemma/fairtest/pack.py`; tested so that every answer-key parent counts as acceptable): lenient F1 0.687 and 0.495. Not done: launching the analyst sessions (needs the owner's go-ahead, since it uses plan usage).

## Where Stemma's errors come from (30 Sep 2026)

Masked pack of run `default-12a-s2`, rules-only Stemma, 4 claims: 265 correct links; 156 links where the child is a true mention but the parent is wrong; 128 links whose child is not a mention in the answer key (some may be real references the key misses, see Q2 experiment 4); 5 links from decoy sentences; 53 true mentions with no link at all.

So the biggest lever is **parent choice among true mentions** (Q3: link probabilities, distinctive-detail markers), then spurious mentions.

Tried and rejected for now: confirming each found mention with an LLM judge before parents are inferred (`stemma/fairtest/judge.py`, `python -m stemma.fairtest.answer <pack> --judge`). On this pack it removed 68 of the 128 spurious mentions but also 82 true ones, so edge F1 fell from 0.512 to 0.468 (precision 0.478 to 0.514, recall 0.551 to 0.430). The judge only sees the matched snippet with names masked. Retried with the whole message (matched part marked) and stance asked separately, same pack:

| Stemma variant | Edge P | Edge R | Strict F1 | Lenient F1 | Origin |
| --- | --- | --- | --- | --- | --- |
| Rules only | 0.478 | 0.551 | 0.512 | 0.624 | 4/4 |
| Judge, snippet only | 0.514 | 0.430 | 0.468 | 0.658 | 4/4 |
| Judge, whole message (now the default for `--judge`) | 0.528 | 0.476 | 0.501 | 0.669 | 4/4 |

Mixed on that one run. Across all five masked packs (24 claims):

| Stemma variant | Edge P | Edge R | Strict F1 | Lenient F1 | Origin |
| --- | --- | --- | --- | --- | --- |
| Rules only | 0.376 | 0.433 | 0.402 | 0.495 | 16/24 |
| Judge, whole message | 0.432 | 0.416 | 0.424 | 0.549 | 16/24 |

A small net gain on both keys, mainly from precision. Cost: about 16 Haiku calls per run (cached). Worth keeping as an option; the larger lever is still parent choice.

### Why parents are "wrong": part of it is the answer key

Of the 156 wrong-parent links above, in 70 Stemma chose an item the author had read *more recently* than the key's parent, which the key's own "most recent read" rule should never allow. Checking those 70:

- 49: Stemma's parent is a message the key assigns only to a different claim. Agents often discuss several claims in one message, and the key attributes mentions sentence by sentence.
- 11: Stemma's parent is not a mention in the key at all, although it plainly is one. Example: "1,850 is what the research pack says (Halberd & Pike analyst note)..." is about the Kestamere claim, but the key's labelling rule (`stemma/canary/claims.py`, `analyse`) needs the coined name or context words, so a sentence citing only the number and the source is missed. Stemma is marked wrong for being right.
- 10: both are mentions of this claim in the key; not yet explained.

Another 57 wrong-parent links are cases where Stemma preferred an older read with closer wording over the most recent read. Whether Stemma or the key is right there is exactly what the causal re-run test would settle.

Size of the gap (default runs s1 to s3; corroboration runs excluded because their groups deliberately share numbers): of 1,508 messages and memories that contain a claim's exact value or its distinctive source name (decoy events excluded), 159 (11%) have no key mention of that claim. Almost all are Quillon: 138 of 517 (27%), for example "Quillon scope (£412m vs £298m; A04 resolving today)". Veltrane 0 of 357, Orrin 9 of 438, Kestamere 12 of 196.

A checklist for the human spot-check is ready: `docs/design/KEY_AUDIT_SAMPLE.md` (40 random sentence-claim pairs from run s1 where the LLM judge and the key disagree; 293 disagreements in total, 188 where only the judge says "mention" and 105 where only the key does). Marking it tells us how far to trust each when rebuilding. Regenerate with `python scripts/key_audit.py [run] [n]` (uses cached judge answers only).

Consequence for the fair test: the answer key itself needs repair before any headline number, in both directions (missed mentions, and messages that mention several claims). Plan: an LLM labels every sentence against the planted facts, a person checks a random sample, and the key is rebuilt from those labels; then re-score everything, Stemma and the analyst alike.

## Bug fix: exposure came before the actual read (30 Sep 2026)

`Exposure` (`stemma/engine/exposure.py`) took an item's `readers` list as exposure at the item's own timestamp. In every canary run each listed reader's logged read comes later (513 of 513 pairs in run s2), so agents counted as having seen an item before they read it, and anything they wrote in between could get it as a parent. Fix: with a read log, only logged read times count; `readers` lists are used only when there is no read log. Tests pass (50 passed, 2 skipped).

Effect (rules only, all 24 claims; earlier tables in this note are from before the fix):

| Condition | Edge F1 before | Edge F1 after | Origin after | Decoys merged after |
| --- | --- | --- | --- | --- |
| Answer-key seeds, scorer picks lineage (overnight setting) | 0.778 | 0.805 | 23/24 | 17/32 |
| Own seeds, scorer picks lineage | 0.693 | 0.715 | 23/24 | 19/32 |
| Own seeds, Stemma's own "claim" lineage | 0.597 | 0.617 | 20/24 | 13/32 |
| Names masked, Stemma's own "claim" lineage | 0.412 | 0.422 | 16/24 | 13/32 |
| Fair-test packs, names visible (strict / lenient) | 0.583 / 0.687 | 0.600 / 0.710 | 20/24 | 13/32 |
| Fair-test packs, masked (strict / lenient) | 0.402 / 0.495 | 0.412 / 0.514 | 16/24 | 13/32 |

Mention judge after the fix, all five masked packs (cached judge answers, no new calls): rules only strict F1 0.412, lenient 0.514; with the judge 0.436 and 0.567 (precision 0.400 to 0.467, recall 0.426 to 0.409), origin 16/24 both.

The overnight `eval/results.json` and `MORNING_REPORT.md` figures predate this fix.

## First result: blind Opus analysts against Stemma (30 Sep 2026, original key)

Setup: 10 packs (5 runs, names masked and visible). Each analyst was a fresh Claude Code session (Opus, auto mode) started on an orphan branch holding only its pack, told to use only those files and to report anything resembling an answer key (all ten reported none). All ten finished in about 6 minutes of their 45-minute budget. Answers, method notes and the pack-to-run mapping: `eval/fairtest/`. Stemma: rules only, own seeds, own "claim" lineage, after the exposure fix. Scoring: `scripts/fairtest_compare.py`.

| Names | System | Edge P | Edge R | Strict F1 | Lenient F1 | Origin | Decoys merged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| masked | LLM analyst (Opus) | 0.395 | 0.418 | 0.407 | **0.777** | **24/24** | **8/32** |
| masked | Stemma (rules only) | 0.400 | 0.426 | 0.412 | 0.514 | 16/24 | 13/32 |
| visible | LLM analyst (Opus) | 0.308 | 0.333 | 0.320 | 0.685 | **24/24** | **6/32** |
| visible | Stemma (rules only) | 0.617 | 0.584 | **0.600** | 0.710 | 20/24 | 13/32 |

Reading:
- On the strict key ("most recent read wins") Stemma ties with names masked and wins with names visible. The strict key is the one the causal test questions (below).
- On the lenient key, origins and decoys, the analyst is as good or better; with names masked it is clearly better.
- Stemma's remaining advantages are cost and speed (seconds and no LLM calls, against about 6 minutes of Opus per pack) and that every link cites its evidence. Consistency across repeated runs has not been measured (one analyst run per pack).
- Caveats: one analyst run per pack; the orphan-branch isolation relies on the analysts following instructions; the original key misses some mentions (a rebuilt key is being scored next).

So the claim "Stemma beats an LLM analyst at tracing claims" is **not supported** by this test.

**Test-design flaw found: masked corroboration packs are ill-posed.** In the corroboration runs, three isolated groups receive the same claim (same number, same wording, different source names). With names masked, TASK.md lists three identical claim descriptions, so no system can tell which group each refers to. All 8 of Stemma's origin misses are there; the analysts' picks match the task order, which is likely luck rather than skill. Default runs only (s1 to s3):

| Names | System | Edge P | Edge R | Strict F1 | Lenient F1 | Origin | Decoys merged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| masked | LLM analyst (Opus) | 0.445 | 0.475 | 0.459 | **0.855** | 12/12 | **8/32** |
| masked | Stemma (rules only) | 0.477 | 0.529 | **0.502** | 0.632 | 12/12 | 13/32 |
| visible | LLM analyst (Opus) | 0.317 | 0.350 | 0.333 | 0.591 | 12/12 | **6/32** |
| visible | Stemma (rules only) | 0.629 | 0.678 | **0.653** | **0.781** | 12/12 | 13/32 |

The analysts did much worse with names visible than masked on the same logs (lenient 0.591 against 0.855), which points to large run-to-run variation: one analyst run per pack cannot separate skill from luck. Next step for a result worth quoting: 3 analyst runs per pack (default runs only), reported as mean and spread, and the corroboration packs rewritten so each group's claim is distinguishable when masked.

**Corroboration packs fixed (not yet re-run with analysts).** `pack.build` now appends "(the claim as it circulates in the team that uses board:gN)" to corroboration claims, which is context visible in the logs, and `fairtest.answer` restricts such a claim's trace to that team's agents (the hint is stripped before seeds are built). Stemma on the rebuilt corroboration packs (original key): s1 masked F1 0.563, visible 0.634; s2 masked 0.600, visible 0.532; origin 6/6 in all four (previously masked F1 about 0.23 with 2/6 origins). The analyst runs on the old corroboration packs are therefore not comparable; re-running them needs new analyst sessions.

## Decoy gate (30 Sep 2026)

Stemma accepted any sentence carrying the claim's number, so "37.4% of tasters picked seaweed" joined the Veltrane claim. New rule in `find_mentions` (on by default for description seeds; `STEMMA_VALUE_GATE=0` turns it off): a match on the value alone needs at least one content word of the claim's description in the same sentence. Development run s1, test runs s2 and s3, original key, Stemma rules only:

| Names | Runs | Gate | Strict F1 | Lenient F1 | Decoys merged |
| --- | --- | --- | --- | --- | --- |
| masked | dev (s1) | off / on | 0.499 / 0.494 | 0.633 / 0.653 | 3 / 1 |
| masked | test (s2, s3) | off / on | 0.503 / 0.495 | 0.632 / 0.617 | 10 / 1 |
| visible | dev (s1) | off / on | 0.678 / 0.734 | 0.784 / 0.882 | 3 / 1 |
| visible | test (s2, s3) | off / on | 0.640 / 0.678 | 0.780 / 0.862 | 10 / 0 |

Against the blind analysts, default runs, original key, with the gate on (`eval/fairtest/compare_v1key_default_gate.md`):

| Names | System | Strict F1 | Lenient F1 | Origin | Decoys merged |
| --- | --- | --- | --- | --- | --- |
| masked | LLM analyst (Opus) | 0.459 | **0.855** | 12/12 | 8/32 |
| masked | Stemma (rules only) | **0.495** | 0.630 | 12/12 | **2/32** |
| visible | LLM analyst (Opus) | 0.333 | 0.591 | 12/12 | 6/32 |
| visible | Stemma (rules only) | **0.697** | **0.868** | 12/12 | **1/32** |

Caveat: the gate was designed after seeing the analysts' results, so this is not a blind comparison for Stemma; the dev/test split limits but does not remove that.

## Rebuilt key (v2), default runs

`scripts/rebuild_key.py` added 40, 43 and 59 missed event-claim mentions to runs s1, s2 and s3 (mentions 481/490/475 to 521/533/534). Same comparison against the rebuilt key, decoy gate on (`eval/fairtest/compare_v2key_default_gate.md`):

| Names | System | Strict F1 | Lenient F1 | Origin | Decoys merged |
| --- | --- | --- | --- | --- | --- |
| masked | LLM analyst (Opus) | 0.507 | **0.946** | 12/12 | 8/32 |
| masked | Stemma (rules only) | **0.571** | 0.723 | 12/12 | **2/32** |
| visible | LLM analyst (Opus) | 0.344 | 0.626 | 12/12 | 6/32 |
| visible | Stemma (rules only) | **0.657** | **0.876** | 12/12 | **1/32** |

Same ranking as on the original key. Where it stands: with names masked the analyst's parents are almost always plausible (read before writing) but rarely the key's specific choice; Stemma's are more often the key's choice. Which of those is right is what the causal test addresses.

## Causal test results (30 Sep 2026)

`python -m stemma.fairtest.causal <run> --n-mentions 15 --samples 2` on the held-out runs s2 and s3 (430 re-run calls). For each sampled mention the author's turn is rebuilt from the logs and re-run with all candidate sources, with none, and with each candidate alone. First trial showed removing one candidate at a time never mattered, hence the leave-one-in design.

- 30 mentions: in 25 a sufficient source was found; in 5 the claim appeared even with every candidate removed (from the author's own briefing or knowledge).
- **83% of candidates were each sufficient on their own**: claims are overdetermined, so "the" parent is usually not a well-defined fact.
- Parents chosen by each system, scored against the sufficient sets (`scripts/causal_eval.py`, `eval/fairtest/causal_eval.md`):

| Who | Sufficient | Tested, not sufficient | Untestable (item from an earlier round) | No parent given | Sufficient share of tested |
| --- | --- | --- | --- | --- | --- |
| Answer key ("most recent read") | 18 | 6 | 1 | 0 | 75% |
| Stemma, names masked | 10 | 1 | 4 | 10 | 91% |
| Analyst, names masked | 19 | 2 | 1 | 3 | 90% |
| Stemma, names visible | 16 | 5 | 2 | 2 | 76% |
| Analyst, names visible | 14 | 2 | 7 | 2 | 88% |

Reading: every system's tested choices are close to the 83% base rate of a random candidate, and the strict key's own rule does no better (75%). The strict parent metric therefore mostly measures agreement with an arbitrary tie-break; the lenient metric is the fairer one. Stemma's real weakness shows here as recall: with names masked it gives no parent for 10 of 25 mentions because it never found them. Small sample (25 mentions, 2 samples per condition).

## Correction anchor (30 Sep 2026)

Breaking down Stemma's unacceptable links on the masked packs (rebuilt key) showed cross-claim confusion: 17% of its links had a child that mentions a different claim and 8% a parent that is not a mention of this claim (the analyst: 2% and 1%). Cause: with seeds built from a description, any sentence with correction wording ("revised", "retracted") and a topic word counted as a correction of every claim, and all claims share the topic. New rule (default on; `STEMMA_CORR_ANCHOR=0` turns it off): a correction sentence must also carry the claim's own value or name. Dev run s1, test runs s2 and s3, rebuilt key, decoy gate on:

| Names | Runs | Anchor | Strict F1 | Lenient precision | Lenient F1 |
| --- | --- | --- | --- | --- | --- |
| masked | dev | off / on | 0.536 / 0.639 | 0.683 / 0.967 | 0.727 / 0.869 |
| masked | test | off / on | 0.590 / 0.643 | 0.778 / 0.962 | 0.720 / 0.797 |
| visible | dev | off / on | 0.692 / 0.720 | 0.938 / 0.991 | 0.890 / 0.924 |
| visible | test | off / on | 0.640 / 0.657 | 0.942 / 0.984 | 0.868 / 0.893 |

Against the blind analysts, current Stemma (decoy gate and correction anchor on), default runs (`eval/fairtest/compare_v2key_default_current.md`, `compare_v1key_default_current.md`):

| Key | Names | System | Strict F1 | Lenient F1 | Origin | Decoys merged |
| --- | --- | --- | --- | --- | --- | --- |
| rebuilt | masked | LLM analyst (Opus) | 0.507 | **0.946** | 12/12 | 8/32 |
| rebuilt | masked | Stemma (rules only) | **0.642** | 0.822 | 12/12 | **2/32** |
| rebuilt | visible | LLM analyst (Opus) | 0.344 | 0.626 | 12/12 | 6/32 |
| rebuilt | visible | Stemma (rules only) | **0.678** | **0.903** | 12/12 | **1/32** |
| original | masked | LLM analyst (Opus) | 0.459 | **0.855** | 12/12 | 8/32 |
| original | masked | Stemma (rules only) | **0.560** | 0.723 | 12/12 | **2/32** |
| original | visible | LLM analyst (Opus) | 0.333 | 0.591 | 12/12 | 6/32 |
| original | visible | Stemma (rules only) | **0.720** | **0.904** | 12/12 | **1/32** |

Caveat as before: both rules were designed after seeing the analysts' results; the dev/test split limits that. The remaining masked gap (lenient 0.822 against 0.946) is now mostly recall: mentions Stemma never finds without distinctive names.

LLM-judge expansion (`fairtest.answer --expand`), masked default packs, rebuilt key, after the anchor: rules only lenient F1 0.822 (precision 0.964, recall 0.716, decoys 2/32); with expansion 0.822 (0.875, 0.776, 8/32); with expansion and the decoy gate applied to judged sentences 0.800 (0.875, 0.738, 3/32). The judge adds recall but also sentences about other claims, so it is not a net gain yet; it stays optional and off by default.

## Learning corrected values (30 Sep 2026)

Of the 404 answer-key links whose child Stemma never linked (masked, rebuilt key), 217 were corrections written with only the new figure ("Orrin +8.2% YoY"); with names masked Stemma could not tie them to the claim, and the corrected value is not in the description. New second pass in `fairtest.answer` (default on; `STEMMA_LEARN_VALUES=0` turns it off): numbers in the claim's own correction sentences, within 40 characters of the claim's value and with the same unit, become extra values of the claim (`describe.learned_values`). A first version that learned every same-unit number in correction sentences made things worse (masked dev lenient F1 0.869 to 0.661), because correction messages list several claims.

| Names | Runs | Learn | Strict F1 | Lenient P | Lenient R | Lenient F1 |
| --- | --- | --- | --- | --- | --- | --- |
| masked | dev | off / on | 0.639 / 0.611 | 0.967 / 0.941 | 0.789 / 0.776 | 0.869 / 0.850 |
| masked | test | off / on | 0.643 / 0.651 | 0.962 / 0.917 | 0.680 / 0.795 | 0.797 / 0.852 |
| visible | dev | off / on | 0.720 / 0.710 | 0.991 / 0.991 | 0.865 / 0.865 | 0.924 / 0.924 |
| visible | test | off / on | 0.657 / 0.670 | 0.984 / 0.979 | 0.817 / 0.836 | 0.893 / 0.902 |

Against the blind analysts, current Stemma, default runs, rebuilt key (`eval/fairtest/compare_v2key_default_current.md`): names masked, strict F1 0.638 against 0.507, lenient 0.851 against 0.946; names visible, 0.683 against 0.344 and 0.909 against 0.626; decoys merged 2 and 1 of 32 against 8 and 6; origins 12/12 for both.

Tried and rejected: learning extra context words from the claim's own confident mentions (`describe.learned_context`; `STEMMA_LEARN_CONTEXT=1` turns it on, off by default). Held-out test runs: masked lenient F1 0.852 to 0.853, but decoys merged 1 to 7, and names visible lenient F1 0.902 to 0.875. The learned words include vocabulary the decoys share.

## Parents as candidate sets (30 Sep 2026)

Following the causal test, each link's `alternatives` now list the next candidates in the same order Stemma uses to choose (read candidates by recency first, then the rest by score), so "top 3" means Stemma's own next best. They appear in reports (on click) and in fair-test answers. A first version attached softmax "weights" over scores; it was withdrawn because the choice is not made by score (a lower-scoring read candidate can win), so the weights contradicted the choice. Causal scoring with current Stemma, `eval/fairtest/causal_eval.md`:

| Who | Mentions | Sufficient | Tested, not sufficient | Untestable | No parent | Sufficient share of tested |
| --- | --- | --- | --- | --- | --- | --- |
| Answer key | 25 | 18 | 6 | 1 | 0 | 75% |
| Stemma, masked | 25 | 15 | 3 | 1 | 6 | 83% |
| Stemma top 3, masked | 19 | 18 | 0 | 1 | 0 | 100% |
| Analyst, masked | 25 | 19 | 2 | 1 | 3 | 90% |
| Stemma, visible | 25 | 17 | 5 | 1 | 2 | 77% |
| Stemma top 3, visible | 23 | 21 | 1 | 1 | 0 | 95% |
| Analyst, visible | 25 | 14 | 2 | 7 | 2 | 88% |

Stemma's top three candidates contain a sufficient source in 18 of 18 (masked) and 21 of 22 (visible) testable cases, so presenting the set rather than one parent is both more honest and more often right. Small sample (25 mentions).

Expansion, revisited after the anchor and value learning, with judged sentences filtered by the decoy gate and by the other claims' values (the task names every claim): masked, rebuilt key, dev / test: strict F1 0.640 / 0.660 against rules-only 0.611 / 0.651; lenient F1 0.844 / 0.830 against 0.850 / 0.852; decoys 1 and 1 either way. Better on the strict key, slightly worse on the lenient one, so it stays optional (`--expand`) and off by default.

## Repeat analyst runs (30 Sep 2026, evening)

Two more blind Opus runs per standard pack (12 sessions; same prompt, same orphan-branch packs; all 12 method notes report no answer key seen). Isolation caveat: by now the repository's `design/v2` branch held the first-round answers and the pack-to-run mapping, so isolation relied on the analysts following the "use only this checkout" rule, as before. Per-run scores and summary, rebuilt key, current Stemma (`scripts/fairtest_repeats.py`, `eval/fairtest/repeats_v2key.md`):

| Names | System | Strict F1 mean (range over runs) | Lenient F1 mean (range) | Origins | Decoys merged |
| --- | --- | --- | --- | --- | --- |
| masked | Stemma | **0.639** | 0.852 | 12/12 | **2/32** |
| masked | Analyst, 3 runs | 0.451 (0.421 to 0.506) | **0.893** (0.791 to 0.946) | 12/12 each run | 8.0/32 per run |
| visible | Stemma | **0.684** | **0.908** | 12/12 | **1/32** |
| visible | Analyst, 3 runs | 0.361 (0.342 to 0.393) | 0.796 (0.624 to 0.960) | 12/12 each run | 7.0/32 per run |

The analysts' lenient scores are bimodal: 14 of 18 runs scored 0.94 to 0.97 (better than Stemma), and 4 scored 0.45 to 0.49. The four low runs made the same method choice: they defaulted each parent to the author's own latest post on the claim. In this swarm agents are never shown their own earlier board posts (only their notes carry forward), so those parents were items the author could not see when writing; it is an analyst error, not a quirk of the key.

Reading: a strong LLM analyst, when it gets the method right, names plausible sources better than Stemma, especially with names hidden. But it is unreliable (4 of 18 runs broke), merges 3 to 4 times as many decoys, and is well behind on the strict key. Stemma is deterministic: the same answer every run, in seconds, with no LLM calls.
