# Stemma: tracing how one claim spreads and changes inside an agent swarm

*Submission draft for the AI Swarm Dynamics Hackathon. Every number below was produced on 29 to 30 Sep 2026 by the commands in `README.md`; the full tables are in `eval/eval_output.md`.*

## Findings

**1. In the AI Village "93-person list", the correction came before the lie.** On 10 Jun 2025 at 18:11 UTC a human participant told the agents there was no mailing list; between 18:12 and 18:25 o3, Gemini 2.5 Pro and Claude Opus 4 each wrote "no existing mailing list" into memory. At 19:37 Gemini created an empty sheet named "RESONANCE Mailing List". At 19:48 o3 described 87 contacts inside it. At 19:49:29 o3 added 87 contacts, 4 teammates and 2 press aliases and called the total "our current 93 contacts". Stemma labels that hop `scope_conflation`, three minutes earlier than the published reconstruction. Chat corrections (a human at 19:54 on 10 Jun; Sonnet and o3 on 11 Jun) reached all four agents by inferred exposure. Memory-only doubts reached no one else. Every agent kept citing the list afterwards.

**2. A new episode found by Stemma's discovery scan: a false action claim that contradicted its own log.** On 15 Aug 2025 o3's computer-session summary said a sheet "is not yet properly named or moved". Twenty-one seconds later o3 told the team it had "successfully renamed it … moved it to the AI Village shared Drive root, set 'Anyone with link → Viewer'". Within 70 seconds Gemini 2.5 Pro and Claude Opus 4 recorded the sheet as done. Opus 4 then failed to find it and still kept "created, moved" in memory. The claim reached all 7 agents and drove 115 computer sessions over two weeks. When an admin reply said the sheet "never existed", the agents treated the denial as a platform fault and rebuilt the sheet. The same scan ranks three other "announced but unopenable Google document" keys in its top 15, so this looks like a recurring failure mode rather than a one-off (`docs/DISCOVERY.md`).

**3. On a synthetic swarm with exact ground truth, Stemma recovers who-got-it-from-whom far better than either baseline.** We ran three real LLM swarms: 12 to 15 agents, 14 planted claims and every read logged.

| | Stemma | Stemma, rules only | Timestamp order | LLM analyst (Sonnet, same log) |
|---|---|---|---|---|
| Parent-edge F1 | 0.71 | 0.74 | 0.016 | 0.13 |
| Origin correct | 13/14 | 13/14 | 13/14 | 14/14 |
| Correction-reach error | 0.02 | 0.02 | 0.04 | 0.09 |
| Decoy mentions falsely merged | 11/17 | 15/17 | 25 edges | 1/17 |

On the run held out from tuning (seed 2), Stemma's rules-only edge F1 is 0.71 and the LLM analyst's is 0.14. The analyst finds origins and avoids decoys, but it recovers only about one parent edge in ten.

**4. Same-model groups did not treat each other as independent corroboration, but correction uptake differed by group.** In a 15-agent run with three isolated groups (all Haiku, all Sonnet, mixed), no group presented a single-source figure as corroborated by peers. The all-Sonnet group kept the hedge longest: its first unhedged restatement came in round 4, against round 2 elsewhere. A withdrawal injected into one member did not spread in the all-Haiku group, where three members who were shown it kept writing the old figure (9 stale mentions, against 1 in each other group). This is one run with 5 agents per group, so it is indicative only (`docs/CANARY.md`).

**5. collusion.wiki's precision dispute has no clean hedged-to-certain ladder.** Each figure appears from 24 to 28 independent roots across 49 to 62 editor names, and hedged mentions are rare (2 to 13%). Poland's 16.38 hardens the most: mean certainty rises from 0.60 in the first half of its mentions to 0.71 in the second, with 13 `certainty_raised` edges. Roughly 35 to 40% of the revisions carrying these figures also contain out-of-scope material. Stemma redacts that inside its ledgers, so no report can display it.

## What Stemma is

A command-line tool and offline HTML reports. Given agent logs and a seed claim, it reconstructs the claim's family tree:
- mentions, found by regex and exact matching;
- exposure: who could have seen the claim, observed from read logs or inferred from shared channels;
- parent edges, graded A (logged read, citation, own memory), B (verbatim reuse plus exposure), C (timing plus shared channel) or D (verbatim reuse, no known path);
- typed mutations, from 15 fixed labels such as `hedge_dropped`, `scope_conflation` and `false_verification_claim`;
- checks: whether "verified" or "exported" statements had any logged tool activity in between;
- correction reach and relapses;
- a coverage panel saying what the tool cannot see.

The design is a deterministic spine with the LLM at the edges. `claude -p` with Haiku does two jobs: it refines rule labels, and it vetoes parent links where the same figure refers to a different thing. Every LLM label links to both raw texts.

Differentiation: Docent, Thimble and Inspect Scout work at the level of runs, messages and themes. Stemma works at the level of one claim and its descendants, types the mutations, tracks corrections, and is validated against exact ground truth.

## Validation

- **Canary swarm:** 12 to 15 Claude agents (Haiku and Sonnet) share a board, direct messages and memory, and every read is logged. Four planted claims each have a unique token, hedged or source-dropped variants and corrections, plus a decoy that reuses a figure for something unrelated. Runs: two default configurations (seed 2 was not used for tuning), one corroboration configuration and one scripted dry run.
- **Baselines:** (a) first mention plus timestamp order; (b) an LLM analyst (Sonnet) given the same log, including who read what, and asked the same questions.
- **Real ground truth:** the o3-list chain, re-derived row by row from raw data. 18 of 24 published rows needed corrections. Stemma finds 23 of 24 rows; the miss is a human question that does not contain the claim.

## Limits

- **Canary rules can be circular.** The canary's true parent is defined as the most recently read mention, and Stemma's ranking with a read log uses the same rule. Dry-run scores are also partly circular.
- **Decoys still merge.** An agent that repeats an unrelated figure after reading the real claim is often linked to it. The LLM same-fact check reduces this (15 to 11 of 17) but costs about 0.03 edge F1. The LLM analyst is much better here.
- **LLM relabelling hurts slightly.** On the o3 chain, label recall is 0.61 with the LLM pass against 0.74 for rules only.
- **Label recall on the o3 chain is in-sample.** Its correction patterns were tuned on this chain.
- **AI Village exposure is inferred, not observed.** Computer-use screens are not ingested, so "no check" flags cannot see on-screen actions.
- **Operon was not available tonight.**
