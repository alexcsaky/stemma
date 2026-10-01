# Exposure without a read log (1 Oct 2026)

**Headline.** On development data with `reads.jsonl` removed, lenient parent precision rises from **0.306 to 0.955** and lenient recall from 0.266 to 0.823 (all five snack-market canary runs). On a new development swarm generated for this check after the design was frozen (a pharmacy brief, 16 agents, never looked at while building), lenient precision rises from **0.266 to 0.814** and recall from 0.249 to 0.773. Correction reach error falls from 0.30 to 0.02 on the canary runs and from 0.58 to 0.25 (no reads) and 0.48 to 0.00 (with reads) on the new run. Strict precision without reads improves less, from 0.06 to 0.27: Stemma now prefers the agent's own notes, which are always an acceptable parent but are rarely the single source an agent reports. Results with a read log are unchanged except for reach. Nothing here was scored on `heldout/v1`; this branch never fetched it.

Protocol: `docs/design/VALIDATION_PROTOCOL.md`. The held-out baseline being addressed is in `HELDOUT_V1_RESULTS_2026-10-01.md`, reading 4: without a read log, lenient precision was 0.291 against 0.996 with one.

## What was wrong

Without reads, any earlier post on a shared channel counted as exposure. On the five canary runs with reads removed, `main` chose 1,968 parents. 1,096 of them were the agent's own board posts or direct messages, often written in the same turn as the child, and none of those was acceptable. Another 164 were posts by other agents from the same round, which the agent could not have seen because all agents in a round act at once; none of those was acceptable either. Further errors were direct messages addressed to someone else (the Hugging Face adapter gives every room the whole team as audience) and verbatim reuse of other agents' private notes. Correction reach was computed in `fairtest/answer.py` from who *wrote* a mention, while the task and the key count everyone who *saw* one, so reach was off by the same amount with or without reads.

## What changed

New module `stemma/engine/context.py` (per-turn context windows), used by `Exposure` only when there is no read log and the dataset is not the wiki:

- **Turns.** An agent's writes that follow each other within 10 minutes form one turn. Items written by others during its turn are not exposure (unless the turn is a long continuous run of writes, as in a live chat, where the room is seen as it goes). Its own posts from the same turn are siblings, never preferred as sources.
- **Rounds.** If turns fall into rounds in which nearly every agent acts about once (idle gaps between turn starts much longer than the typical one, or failing that a greedy split), the swarm counts as synchronous, and other agents' items from the same round are concurrent, so not exposure. The log checks this itself: rare markers (`stemma/engine/markers.py`) copied from one agent's post into another's are counted as same-round or later-round copies; if at least a quarter of copies (with five or more) fall in the same round, same-round items stay visible. On the six development runs: 0 same-round copies against 1 to 42 later ones.
- **Room audience.** A room whose name names agents (`dm:A01->A04`) is visible only to those agents and to its writers.
- **Recency weight.** Each visible message gets a weight that falls with the number of later posts in its room before the reader's turn (scale 24) and with the reader's own turns since (scale 3). It multiplies the parent score.
- **Parent ranking without reads** (`rank_inferred`): the agent's own earlier notes first (latest first), then other agents' visible items by score times weight, then its own earlier posts, then verbatim reuse with no path (grade D). In a swarm without rounds (a continuous chat, where agents see their own lines) own earlier posts rank with the notes. Corrections prefer a correction source, as with a read log.

Other files:

- `stemma/engine/exposure.py`: builds the context model when there are no reads (off with `STEMMA_CONTEXT=0`) and asks it before inferring chat exposure.
- `stemma/engine/parents.py` (also being changed by sibling workers): in the no-read-log branch only, `pool = cands` plus the sort is replaced by `pool = rank_inferred(m, cands, expo)`; the read-log branch keeps its sort, moved inside that branch. Four lines, no other change.
- `stemma/fairtest/answer.py`: `claim_actors` and `corrected_actors` now add the agents the trace's correction-reach row says were reached through exposure, as the task asks (who saw or repeated the claim). Off with `STEMMA_REACH_EXPOSURE=0`.
- `stemma/canary/scenarios.py` (new), `swarm.py`, `claims.py`, `cli.py`: `stemma canary run --config pharmacy` runs the default design on a new brief (a pharmacy chain's expansion), with new tokens, sources and figures. The store-count seed pattern also accepts "branches".
- `scripts/exposure_dev.py` (new): builds packs for every development run with and without `reads.jsonl`, answers them (rules only, `fairtest.answer` defaults) and scores strict and lenient parents, origins, decoys merged and reach error. Packs go to `out/exposure_dev/` (ignored by git).
- `tests/test_context.py`: rounds and concurrency, read log switching the model off, rooms named after agents, own notes before posts and siblings, continuous chat.
- `runs/dev/pharmacy-16a-s7-202610010212/`: the new development swarm (events with reads, key, transcript, config).

## Results

Rules only, `fairtest.answer` defaults, names visible. Key: `ground_truth.v2.json` for the canary runs, `ground_truth.json` for the new run (it has no rebuilt key). The lenient key always uses the run's read log, so the no-reads condition is scored against what agents were actually shown. Before: `main` at `3bb83cb`. After: this branch.

| Data | Read log | Version | Strict P / R / F1 | Lenient P / R / F1 | Edges | Origin | Decoys merged | Reach error |
|---|---|---|---|---|---|---|---|---|
| canary, all 5 runs | no | before | 0.062 / 0.054 / 0.058 | 0.306 / 0.266 / 0.285 | 1968 | 24/24 | 1/32 | 0.30 |
| canary, all 5 runs | no | after | 0.269 / 0.232 / 0.249 | **0.955 / 0.823 / 0.884** | 1950 | 24/24 | 1/32 | **0.02** |
| canary, all 5 runs | yes | before | 0.757 / 0.623 / 0.683 | 0.981 / 0.806 / 0.885 | 1861 | 24/24 | 1/32 | 0.30 |
| canary, all 5 runs | yes | after | 0.757 / 0.623 / 0.683 | 0.981 / 0.806 / 0.885 | 1861 | 24/24 | 1/32 | **0.02** |
| tuning runs (default s1, s2; corroboration s1) | no | before | 0.056 / 0.049 / 0.052 | 0.303 / 0.268 / 0.284 | 1223 | 14/14 | 1/17 | 0.30 |
| tuning runs | no | after | 0.275 / 0.242 / 0.258 | 0.954 / 0.840 / 0.893 | 1214 | 14/14 | 1/17 | 0.04 |
| check runs (default s3; corroboration s2) | no | before | 0.072 / 0.061 / 0.066 | 0.313 / 0.264 / 0.286 | 745 | 10/10 | 0/15 | 0.29 |
| check runs | no | after | 0.260 / 0.216 / 0.236 | 0.957 / 0.796 / 0.869 | 736 | 10/10 | 0/15 | 0.00 |
| check runs | yes | before / after | 0.743 / 0.579 / 0.651 | 0.983 / 0.766 / 0.861 | 689 | 10/10 | 0/15 | 0.30 / 0.00 |
| new run (pharmacy, 16 agents) | no | before | 0.054 / 0.051 / 0.053 | 0.266 / 0.249 / 0.257 | 349 | 4/4 | 0/4 | 0.58 |
| new run | no | after | 0.256 / 0.243 / 0.250 | **0.814 / 0.773 / 0.793** | 355 | 4/4 | 0/4 | 0.25 |
| new run | yes | before | 0.586 / 0.714 / 0.643 | 0.647 / 0.789 / 0.711 | 456 | 3/4 | 0/4 | 0.48 |
| new run | yes | after | 0.586 / 0.714 / 0.643 | 0.647 / 0.789 / 0.711 | 456 | 3/4 | 0/4 | **0.00** |

Per-run rows: `python scripts/exposure_dev.py` (canary runs) and `python scripts/exposure_dev.py --root runs/dev` (new run).

On the new run, 53 of the 66 wrong no-reads edges (and 98 of the 161 wrong edges with reads) have a child that the original key does not count as a mention of that claim: mention matching against an unrebuilt key, not exposure. On children the key does count, lenient precision without reads is 289 of 302 (0.957), the same as on the canary runs.

**Strict-leaning option.** `STEMMA_CTX_ORDER=fresh_first` puts other agents' items that are new since the reader's last turn before its own notes. Without reads: canary runs strict 0.472 / 0.391, lenient 0.883 / 0.730 (F1 0.800); new run strict 0.389 / 0.380, lenient 0.767 / 0.749. That is better strict precision, worse lenient. The default stays "own notes first" because the protocol quotes the lenient metric, and the strict key's single parent is what the agent said it used, which is weakly defined.

## What was tuned on what

- **Design** (turns, rounds, room audiences, own notes first, same-turn siblings last) came from diagnosing chosen parents by kind, owner and round on all five canary runs with reads removed. Two bugs found on the default s2 run were fixed: the active-agent count, and round boundaries shifted by an incomplete first round (now split at idle gaps). The check runs were therefore seen in pooled diagnostics; they are not a clean test.
- **Tuned on the tuning runs only** (default s1, s2; corroboration s1), comparing lenient and strict precision without reads: the order of tiers (own notes first, fresh items first, other agents first, a score margin between them; own notes first kept); the recency scales (6, 12, 24, 1000 posts by 1, 3, 1000 turns: lenient F1 0.891 to 0.895, strict 0.245 to 0.259, so the untuned defaults 24 and 3 were kept); dropping grade D (rejected: lenient recall 0.840 to 0.766); reach from exposure (adopted: error 0.30 to 0.04).
- **New run** (pharmacy, 16 agents, 5 rounds, seed 7): generated after the tuning above, scored once before and once after, then diagnosed. Nothing was changed after scoring it.
- **Not tuned on, not seen**: `heldout/v1`. The held-out generator's mechanics are not known here beyond the results note. If its agents see their own board posts, are not round-based, or share rooms differently, the gain will be smaller.

## What is weak

- **Lenient precision benefits from own notes.** An agent's own earlier note always counts as an acceptable parent, and own notes now come first. On the canary runs 1,499 of 1,950 chosen parents are own notes (99.7% acceptable); other agents' board posts are 90% acceptable (agents see 8 of the 16 latest posts, chosen at random, which timing cannot recover). This is a real property of these swarms (notes are shown every turn) but it also means strict precision stays low.
- **Round detection assumes synchronous turns.** It is checked against copy evidence, but with few copies (one run has one) the check rests on little. A swarm where agents act in sequence and see earlier same-round posts needs five or more same-round marker copies to be recognised.
- **Real data not re-run.** The AI Village and wiki data are not in this environment. The wiki is unaffected (excluded). AI Village has no read log, so the context model applies there: it is unlikely to find rounds in a continuous chat, in which case own posts rank with own notes as before, items during a long run of writes stay visible, and only same-turn and named-room rules apply. The o3 traces should be re-run before quoting them again.
- **Recency weights made no measurable difference** on these runs (most remaining choices are own notes or posts from the previous round). They are kept as a tie-breaker, not as a tested gain.
- **Small**: six development swarms of one design family (four claims each), one new scenario.

## Cost

LLM calls, all through `claude -p` with `--tools ""` and `MAX_THINKING_TOKENS=0`, cached under `cache/llm/`: 83 in total. 80 agent turns for the new swarm (55 Haiku 4.5, `claude-haiku-4-5-20251001`; 25 Sonnet 5.5, `claude-sonnet-5-5`; notional $0.80 on the plan, logged in `costs.jsonl`), one Haiku smoke test, and two one-line calls to confirm which models the `haiku` and `sonnet` aliases resolve to. Stemma itself makes no LLM calls here (rules only); each `exposure_dev.py` pass over the five canary runs takes about 25 seconds.

## For scoring on the held-out set

Commit everything on this branch, then score once as the protocol says with `python scripts/heldout_score.py <heldout>/v1 --run` (rules only, `fairtest.answer` defaults, no `STEMMA_*` variables). The context model is on by default and switches itself off when a read log is present, so the "read log: yes" condition differs from the baseline only in correction reach.
