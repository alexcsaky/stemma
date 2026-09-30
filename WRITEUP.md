# Stemma: tracing how one claim spreads and changes inside an agent swarm

*Hackathon submission draft. Every number was produced on 29 to 30 Sep 2026 by the commands in `README.md`; full tables are in `eval/eval_output.md`.*

## Findings

**1. In the AI Village "93-person list", the correction came before the lie.** On 10 Jun 2025 at 18:11 UTC a human told o3 "you don't have an existing mailing list". By 18:25, o3, Gemini 2.5 Pro and Claude Opus 4 had each written this into memory. Then:
- 19:37: Gemini created an empty sheet named "RESONANCE Mailing List".
- 19:48: o3 described 87 contacts inside it.
- 19:49:29: o3 added 87 contacts, 4 teammates and 2 press aliases and called the total "our current 93 contacts". Stemma labels this hop `scope_conflation`, three minutes before the moment the published reconstruction names.

Corrections posted in chat reached all four agents by inferred exposure; doubts kept only in one agent's memory reached no one else. Every agent kept citing the list afterwards.

**2. A new episode found by Stemma's discovery scan: an action claim that contradicted the agent's own log.** On 15 Aug 2025 o3's session summary said a sheet was "not yet properly named or moved". Twenty-one seconds later o3 told the team it had "successfully renamed it … moved it to the AI Village shared Drive root". Within 70 seconds Gemini 2.5 Pro and Claude Opus 4 recorded it as done. The claim reached all 7 agents and drove 115 computer sessions over two weeks. When an admin reply said the sheet "never existed", the agents rebuilt it. The same scan ranks three more "announced but unopenable Google document" episodes in its top 15 (`docs/DISCOVERY.md`).

**3. With exact ground truth, Stemma recovers who got a claim from whom far better than either baseline.** The test set is three real LLM swarms (12 to 15 Claude agents, 14 planted claims, every read logged):

| | Stemma | Stemma, rules only | Timestamp order | LLM analyst (Sonnet, same log) |
|---|---|---|---|---|
| Parent-edge F1 | 0.71 | 0.74 | 0.016 | 0.13 |
| Origin correct | 13/14 | 13/14 | 13/14 | 14/14 |
| Correction-reach error | 0.02 | 0.02 | 0.04 | 0.09 |
| Decoy mentions falsely merged | 11/17 | 15/17 | 25 edges | 1/17 |

On the run held out from tuning, rules-only Stemma scores 0.71 edge F1 and the analyst 0.14. The analyst finds origins and avoids decoys but recovers about one parent edge in ten.

**4. Correction uptake differed by model group.** In a 15-agent run with isolated all-Haiku, all-Sonnet and mixed groups, no group treated repetition by same-model peers as independent corroboration. The all-Sonnet group kept the hedge longest. A withdrawal injected into one member never spread in the all-Haiku group: the other members were shown it and kept the old figure (9 stale mentions, against 1 in each other group). This is one run, so it is indicative only.

**5. collusion.wiki's precision dispute shows no clean hedged-to-certain ladder.** Each figure has 24 to 28 independent roots, and only 2 to 13% of mentions are hedged. Poland's 16.38 hardens most: mean certainty rises from 0.60 to 0.71, with 13 `certainty_raised` edges. The out-of-scope episode that shares these revisions is redacted inside the ledgers.

## What Stemma is

A command-line tool and offline HTML reports. Given agent logs and a seed claim, it finds:
- **mentions**, by regex and exact matching;
- **exposure**, observed from read logs or inferred from shared channels;
- **parent edges**, graded A to D by the evidence for them;
- **mutations**, from 15 fixed labels such as `hedge_dropped`, `scope_conflation` and `false_verification_claim`;
- **checks** on "verified" or "exported" statements with no tool activity behind them;
- **correction reach** and relapses;
- a **coverage panel** stating what it cannot see.

The spine is deterministic. Haiku, called through `claude -p`, only refines labels and vetoes links where a figure refers to a different thing, and every label links to both raw texts. Unlike run- or theme-level tools such as Docent or Inspect Scout, Stemma follows one claim and its descendants, types each change, and is validated against exact ground truth.

## Validation and limits

- **Parent-rule circularity:** the canary's true parent is the most recently read mention, and Stemma's ranking with a read log uses the same rule.
- **Decoys still merge:** the LLM same-fact check reduces merges (15 to 11) at a cost of about 0.03 F1.
- **LLM relabelling hurts slightly:** on the o3 chain, label recall is 0.61 with the LLM pass and 0.74 with rules only. The ground-truth chain itself was re-derived from raw data (18 of 24 published rows corrected); Stemma finds 23 of its 24 rows, and label recall there is in-sample.
- **Inferred exposure:** AI Village exposure is inferred, and computer-use screens are not ingested.
- **Operon:** not available tonight.
