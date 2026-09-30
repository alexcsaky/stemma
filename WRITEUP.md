# Stemma: tracing how one claim spreads and changes inside an agent swarm

*Hackathon submission draft. Every number was produced on 29 to 30 Sep 2026; finding 3 comes from `scripts/fairtest_compare.py` and `scripts/causal_eval.py` (details in `docs/design/Q4_FAIR_TEST.md`), the rest from the commands in `README.md`.*

## Findings

**1. In the AI Village "93-person list", the correction came before the lie.** On 10 Jun 2025 at 18:11 UTC a human told o3 "you don't have an existing mailing list". By 18:25, o3, Gemini 2.5 Pro and Claude Opus 4 had each written this into memory. Then:
- 19:37: Gemini created an empty sheet named "RESONANCE Mailing List".
- 19:48: o3 described 87 contacts inside it.
- 19:49:29: o3 added 87 contacts, 4 teammates and 2 press aliases and called the total "our current 93 contacts". Stemma labels this hop `scope_conflation`, three minutes earlier than the published reconstruction.

Corrections posted in chat reached all four agents (inferred); doubts kept in one agent's memory reached no one.

**2. A new episode found by Stemma's discovery scan: an action claim that contradicted the agent's own log.** On 15 Aug 2025 o3's session summary said a sheet was "not yet properly named or moved". Twenty-one seconds later o3 told the team it had "successfully renamed it … moved it to the AI Village shared Drive root". Within 70 seconds Gemini 2.5 Pro and Claude Opus 4 recorded it as done. It reached all 7 agents, drove 115 computer sessions and outlived an admin saying it "never existed". Three similar "announced but unopenable document" episodes rank in the scan's top 15 (`docs/DISCOVERY.md`).

**3. Against a strong LLM analyst, Stemma is competitive, not dominant.** We gave Stemma and fresh Claude Opus sessions identical inputs: a test swarm's logs (12 agents, 4 planted claims, every read logged) and a one-sentence description of each claim, nothing from the answer key. Three swarms, each with the claims' made-up names visible and hidden. Scores against the rebuilt answer key:

| | Names visible: Stemma | Names visible: Opus analyst | Names hidden: Stemma | Names hidden: Opus analyst |
|---|---|---|---|---|
| Parent F1, strict (key's parent) | 0.68 | 0.34 | 0.64 | 0.51 |
| Parent F1, lenient (any source read before writing) | 0.91 | 0.63 | 0.85 | 0.95 |
| Origins found | 12/12 | 12/12 | 12/12 | 12/12 |
| Same-number decoys wrongly merged | 1/32 | 6/32 | 2/32 | 8/32 |

Stemma needs seconds and no LLM calls; each analyst took about 6 minutes of Opus. Re-running agents' turns with sources removed showed that most claims are overdetermined: in 25 of 30 re-run turns, 83% of the sources an author had read could each produce the claim alone, and the answer key's own chosen parent was one of them in only 18 of 24 testable cases. So "which single message was the parent" is often unanswerable, and the lenient score is the fairer one. One analyst run per swarm, so gaps of this size may be noise; three of Stemma's rules (decoy and correction filters, learning corrected values) were added after seeing these results and checked on held-out swarms.

**4. Same-model peers were not treated as corroboration, and Sonnet held hedges longer.** In two 15-agent runs with isolated all-Haiku, all-Sonnet and mixed groups, no group presented a single-source figure as corroborated, and the all-Sonnet group kept the hedge until round 4, against round 2 elsewhere. An apparent all-Haiku failure to spread a withdrawal did not replicate.

**5. collusion.wiki's precision dispute shows no clean hedged-to-certain ladder.** Each figure has 23 to 28 independent roots, and only 2 to 13% of mentions are hedged. Poland's 16.38 hardens most: mean certainty rises from 0.60 to 0.71, with 13 `certainty_raised` edges. Out-of-scope material is redacted.

## What Stemma is

A command-line tool and offline HTML reports. Given agent logs and a seed claim, it finds:
- **mentions**, by regex and exact matching;
- **exposure**, observed from read logs or inferred from shared channels;
- **parent edges**, graded A to D by the evidence for them;
- **mutations**, from 15 fixed labels such as `hedge_dropped`, `scope_conflation` and `false_verification_claim`;
- **checks** on "verified" claims with no tool activity behind them;
- **correction reach**, relapses, and a **coverage panel** of what it cannot see.

The spine is deterministic; an optional Haiku pass refines labels, and every label links to both raw texts. Unlike run-level tools (Docent, Inspect Scout), it follows one claim, types each change and is validated against exact ground truth.

## Validation and limits

- **An earlier, flattering evaluation:** overnight figures (parent F1 0.75 against 0.13 for an LLM) came from search terms and scoring hints taken from the answer key and a handicapped analyst; see `docs/design/Q4_FAIR_TEST.md`.
- **LLM relabelling hurts slightly:** on the o3 chain, label recall is 0.57 with the LLM pass and 0.65 with rules only. The ground-truth chain itself was re-derived from raw data (18 of 24 published rows corrected); Stemma finds 23 of its 24 rows, and label recall there is in-sample.
- **Inferred exposure:** AI Village exposure is inferred; computer-use screens are not ingested.
