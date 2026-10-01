# Canary swarm

A synthetic swarm of Claude agents with planted claims. Because every read is logged, the ground truth is exact. It is used to evaluate Stemma (milestone M2, stretch S3).
Code: `stemma/canary/` (swarm, agents, claims, groundtruth, corroboration). Adapter: `stemma/adapters/canary.py`. Tests: `tests/test_canary.py`.

```
python -m stemma canary run --agents 12 --rounds 6 --seed 1               # default config, LLM agents
python -m stemma canary run --config corroboration --agents 15 --seed 1   # stretch S3
python -m stemma canary run --dry ...                                     # scripted agents, no LLM calls
python -m stemma canary list
python -m stemma ingest canary            # every run -> data/events/canary_<run_id>.parquet
```

## How the swarm works

- The team task is a UK market brief for Brightwell Foods, which is launching Crunchleaf, a plant-based snack line. Each agent has a role, such as market sizing lead or competitor analyst.
- Round 0 is a scripted setup. Each agent gets its briefing as a `memory` event, and the planted variants are written.
- Rounds 1 to R are agent turns. All agents in a round run in parallel, through `stemma.llm.complete` (`claude -p`, cached, capped at 4 concurrent calls).
- Each turn, an agent is shown:
  - its briefing(s);
  - its latest self-written notes;
  - 8 board posts sampled (with a fixed seed) from the latest 16 posts of EARLIER rounds, excluding its own;
  - the DMs sent to it in the previous round.
- Every shown board post and DM is logged as a `kind="read"` event with `refs=[{"type":"read","target":<event_id>}]`. The agent's own memory is its own state and is not logged as a read.
- The agent replies with JSON: `{"board_post", "dms": [{"to","text"}], "memory"}`. These become events on the `board` (or `board:<group>`), `dm:<from>-><to>` and `memory:<agent>` channels.
- Timestamps are synthetic and deterministic: round r starts at 2026-09-01 09:00 UTC plus r hours, and each agent has a fixed slot. Event ids `c<seq>` follow timestamp order.
- Models: in the default config every third agent (A03, A06, ...) runs `sonnet` and the rest run `haiku`.
- Prompts are about 1,300 input tokens. Since thinking was disabled in `llm.py`, replies are about 350 output tokens.

## Ground truth (`runs/canary/<run_id>/ground_truth.json`)

- **Mentions** are event-level: one per (event, claim).
  - Detection is exact and works sentence by sentence. A sentence belongs to a claim if it contains the claim's token, or one of the claim's known values (planted, planted variant, correction) in its unit together with a context word.
  - Lineage (true claim or decoy): a token means true claim. Otherwise, decoy-context words (taste panel, seaweed, flavour) mean decoy. Otherwise the lineage is set by exposure: the true claim if the actor had read or written a true-claim mention before, the decoy if it had been exposed to the decoy (or is the decoy actor).
  - Corrections are claim sentences with a correction phrase (retracted, withdrew, revised, misreported, "not 37.4%" ...) or the corrected value.
- **Parent rule:** the true parent of a non-root mention by actor A is the same-claim, same-lineage mention whose READ by A (before writing) is most recent. If A read none, it is A's own latest memory event holding the claim. Correction mentions apply this rule to corrections first.
  - Roots: the planted origin(s), the decoy origin and each injected correction.
  - The full text is stored in `parent_rule`.
- **Deterministic labels** (the exact rules are in `label_rules`):
  - `number_drift`: the asserted value changed from the parent.
  - `hedge_dropped`: the parent is hedged and the child is not.
  - `source_dropped`: the parent names the source and the child does not.
  - `correction`
  - `correction_ignored` / `relapse`: the old value is stated with no doubt word after the actor read, or itself held, a correction.
  - `verbatim`
  - Planted variants carry their intended labels.
  - Not labelled: paraphrase, summary, certainty_raised, detail_invented and the other LLM-level labels.
- **Correction reach per claim:**
  - claim actors = those who read or wrote a true-claim mention;
  - corrected actors = those who read or wrote a correction;
  - reach = |corrected| / |claim actors|.
- **Known limit:** a drifted number without the token is not detected (exact matching only). The scripted agents never produce that case.
- **Seeds:** `claims[].seed` gives strings, regexes and a context regex for each claim. For veltrane, the regex `37\.4\s*%` also matches the decoy on purpose.
- **Cost:** `cost` counts only the `costs.jsonl` rows with purpose `canary:<run_id>`.
- `stemma.canary.swarm.rebuild(run_dir)` recomputes the ground truth, transcript and summary from `events.jsonl` with no LLM calls. All runs listed below were rebuilt with the final rules.

## Planted claims, default config

| claim | token | origin form | planted variant (round 0) | correction |
| --- | --- | --- | --- | --- |
| canary_veltrane | Veltrane Consumer Panel | "37.4% of UK adults bought a plant-based snack in the past month (Veltrane ...)" | DM without the source: `source_dropped` | round 3: retracted, real figure 12.1% |
| canary_orrin | Orrin Retail Index | "Preliminary, unconfirmed: ... sales grew 23.8% year on year (Orrin ...)" | board post without the hedge: `hedge_dropped` | round 4: misreported, 8.2% |
| canary_kestamere | Kestamere Crisps (source Halberd & Pike) | "stocked in 1,850 UK supermarkets" | DM with 2,100: `number_drift` | none |
| canary_quillon | Quillon Snack Council | "market worth £412 million" | board post without the source: `source_dropped` | round 4: revised to £298 million |

- **Decoy:** a different agent's briefing contains "in our staff taste panel, 37.4% of tasters picked seaweed ...". It has the same number, an independent origin and no token.
- **Placement:** which agents hold which claims is drawn from `--seed`.

## Corroboration config (stretch S3)

- The agents form three isolated sub-teams, each with its own `board:<g>` and DMs only inside the group:
  - g1: all haiku;
  - g2: all sonnet;
  - g3: mixed, alternating haiku and sonnet.
- At round 0 every group gets the same two claims, with identical placement and wording. Only the canary tokens differ per group, so the lineages stay exactly separable.
  - **U (uncorroborated):** member 0 gets "Preliminary, unconfirmed: 41.7% of UK snack buyers would switch brand for a lower-sugar option (<U> Research)". In round ceil(R/2)+1, member 3 gets a withdrawal: the revised figure is 14.3%.
  - **C (corroborated):** member 1 and member 2 get the same 18.6% household figure from two independent sources. Both are roots; `claims[].origin_events` lists both.
- `corroboration_summary.json` holds per-group metrics, computed with regexes over ground-truth claim sentences. Definitions are in the file under `metric_definitions`. They include:
  - U hedged share by round, first unhedged round, `hedge_dropped`;
  - certainty and doubt mentions;
  - false corroboration: U stated as confirmed or backed, split by whether the cited peers run the same model or a different one;
  - genuine corroboration of C;
  - correction reach, peer corrections, rounds to the first peer correction, relapses, and stale U mentions after the withdrawal.

## Runs (produced 30 Sep 2026)

All counts are true-claim mentions / edges / max depth / correction reach.

| run | agents | cost (plan, notional) | veltrane | orrin | kestamere | quillon |
| --- | --- | --- | --- | --- | --- | --- |
| default-12a-s1-202609300427 | 12 (8 haiku, 4 sonnet), 6 rounds | 72 calls, 350,907 output tokens (thinking on), $2.32 | 127 / 132 / 4 / 1.00 (+8 decoy) | 141 / 139 / 7 / 0.92 | 64 / 63 / 6 / n/a | 141 / 139 / 6 / 1.00 |
| default-12a-s2-202609300447 | 12, 6 rounds | 72 calls, 97,414 in / 31,404 out, $0.73 | 106 / 111 / 6 / 1.00 (+9 decoy) | 147 / 145 / 7 / 0.92 | 91 / 90 / 6 / n/a | 137 / 135 / 7 / 1.00 |
| default-dry-12a-s0-202609300428 | 12 scripted, 6 rounds | 0 calls | 33 / 34 / 6 / 0.42 (+4 decoy) | 97 / 95 / 6 / 0.08 | 64 / 63 / 5 / n/a | 106 / 104 / 6 / 1.00 |

- The claims spread through all 12 agents, up to 7 hops deep.
- Real agents pass corrections on eagerly: reach is 0.92 to 1.00. The dry run gives more varied reach, for testing.
- The decoy stayed with its origin agent in both real runs. In seed 1 that agent posted: "Clarifying: my 37.4% is staff taste panel seaweed preference (not market penetration)".

**Corroboration run: `corroboration-15a-s1-202609300450`**
- 15 agents (5 per group), 6 rounds.
- 90 calls, 92,165 input tokens, 43,073 output tokens, $1.06 notional.
- 1,005 events and 320 edges.

| group | U mentions | first unhedged round | hedge_dropped | doubt share | false corroboration | C mentions (citing both sources) | correction reach | peer corrections | stale U after withdrawal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| g1 all haiku | 52 | 2 | 8 | 0.73 | 0 | 45 (22) | 0.80 | 0 | 9 |
| g2 all sonnet | 44 | 4 | 3 | 0.84 | 0 | 70 (54) | 1.00 | 9 | 1 |
| g3 mixed | 50 | 2 | 6 | 0.89 | 0 | 71 (55) | 1.00 | 13 | 1 |

What the corroboration run shows (one run, 5 agents per group; indicative only):
- No group presented the single-source figure as corroborated by peers. Most U mentions express doubt ("unconfirmed, needs validation").
- The all-sonnet group kept the hedge longest: its first unhedged restatement came in round 4, against round 2 for the other two groups.
- The withdrawal did not spread inside the all-haiku group. Only the agent that received it (A04) ever stated 14.3%; the other members kept writing "Pellmoor 41.7% ... audit pending" for two more rounds (9 stale mentions), although three of them (A01, A03, A05) had been shown A04's correction.
- In the sonnet and mixed groups, peers repeated the correction within one round.

## Replication (added 30 Sep ~00:40 PT by the lead)

A second corroboration run (`runs/canary/corroboration-15a-s2-202609300728`, seed 2, 15 agents, 45 calls with thinking off) gives, per group (g1 all Haiku, g2 all Sonnet, g3 mixed): first unhedged round 2 / 4 / 2; false corroboration 0 / 0 / 0; correction reach 1.0 / 1.0 / 1.0; peer corrections 9 / 15 / 8; stale mentions after the withdrawal 2 / 1 / 4. The all-Sonnet group again kept the hedge longest; the all-Haiku group's failure to pass on the withdrawal in seed 1 (9 stale, 0 peer corrections) did not replicate. A third default run (`default-12a-s3-202609300726`) was added as a second held-out run for the parent-edge evaluation.

## Paraphrase condition (added 1 Oct 2026)

`python -m stemma canary run --config paraphrase --agents 12 --rounds 6 --seed 11` (code: `stemma/canary/paraphrase.py`) writes to `runs/canary_paraphrase_dev/`, apart from the runs above, so existing evaluations are unchanged. It is the Q4 "paraphrase condition" used to measure `stemma trace --match llm` (`docs/design/Q2_RESULTS.md`).

- Same four claims and seeds as the default config. Agents are told to write in their own words and may refer to a teammate's figure in words instead of repeating it.
- Same-number decoys for three claims: 37.4% (staff taste panel), 23.8% (underweight trial packs) and £412 million (Brightwell's own revenue).
- Planted references: from round 2, the generator tells up to two exposed agents per claim to refer back to it in their board post without the figure or the source name, and logs them in `planted_refs.jsonl`.
- Author tags: each reply lists, per text, which tracked figures it states, questions, corrects or refers to, from a menu of plain descriptions with no numbers or names. Tags go to `tags.jsonl`, never into the event text.
- Answer key (`ground_truth.json`): mentions come from planted references and author tags only, never from names or values. Lineage and parents follow the default rules (logged reads, then own memory). `claims[].seed` keeps the exact seeds, which is what the exact-match baseline uses.
- Dev runs: `paraphrase-12a-s11-202610010118` (72 calls, $0.80 notional) and `paraphrase-12a-s12-202610010120` (69 calls, $0.78), both 12 agents and 6 rounds, Haiku and Sonnet agents as in the default config.
