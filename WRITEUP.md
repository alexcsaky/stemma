# Stemma: tracing how one claim spreads and changes inside an agent swarm

*Hackathon submission draft, 29 and 30 Sep 2026; real-data traces refreshed rules-only (`docs/design/REAL_DATA_REFRESH.md`). Finding 3: `docs/design/Q4_FAIR_TEST.md`; the rest: commands in `README.md`.*

## Findings

**1. In the AI Village "93-person list", the correction came before the lie.** On 10 Jun 2025 at 18:11 UTC a human told o3 "you don't have an existing mailing list". By 18:25, o3, Gemini 2.5 Pro and Claude Opus 4 had each written this into memory. Then:
- 19:37: Gemini created an empty sheet named "RESONANCE Mailing List".
- 19:48: o3 described 87 contacts in it.
- 19:49:29: o3 added 87 contacts, 4 teammates and 2 press aliases and called the total "our current 93 contacts". Stemma labels this hop `scope_conflation`, three minutes before the published reconstruction.

Chat corrections reached all four agents (inferred); doubts in memory reached no one.

**2. A new episode, found by Stemma's discovery scan: an action claim contradicting the agent's own log.** On 15 Aug 2025 o3's session summary said a sheet was "not yet properly named or moved". Twenty-one seconds later o3 told the team it had "successfully renamed it … moved it to the AI Village shared Drive root". Within 70 seconds Gemini 2.5 Pro and Claude Opus 4 recorded it as done. It reached all 7 agents, drove 115 computer sessions and outlived an admin saying it "never existed". Three similar episodes rank in the top 15.

**3. Against a strong LLM analyst, Stemma is competitive, not dominant.** Stemma and fresh Claude Opus sessions got the same inputs: a test swarm's logs (12 agents, 4 planted claims, every read logged) and a one-sentence description of each claim. Three swarms, claims' made-up names visible or hidden, three analyst runs each; scores against the rebuilt answer key:

| | Names visible: Stemma | Names visible: Opus analyst (mean) | Names hidden: Stemma | Names hidden: Opus analyst (mean) |
|---|---|---|---|---|
| Parent F1, strict (key's parent) | 0.68 | 0.36 | 0.64 | 0.45 |
| Parent F1, lenient (any source read before writing) | 0.91 | 0.80 | 0.85 | 0.89 |
| Origins found | 12/12 | 12/12 | 12/12 | 12/12 |
| Same-number decoys wrongly merged | 1/32 | 7/32 | 2/32 | 8/32 |

The analyst is strong, but erratic: 14 of 18 runs scored about 0.95 lenient, beating Stemma, but 4 took each author's own earlier post as the source (agents never see it again) and fell to about 0.46. Stemma answers identically every time, in seconds, without LLM calls. Re-running agents' turns showed most claims are overdetermined: 83% of the sources an author had read could each produce the claim alone, so "which message was the parent" is often unanswerable. Three Stemma rules were added after the first analyst round, then checked on held-out swarms.

**4. Same-model peers were not treated as corroboration, and Sonnet held hedges longer.** In two 15-agent runs with isolated all-Haiku, all-Sonnet and mixed groups, no group presented a single-source figure as corroborated; the all-Sonnet group kept the hedge until round 4, against round 2 elsewhere. Stemma counts each mention's independent sources: on two-source claims it matches the answer key on all 366 mentions, and never reports corroboration for single-source claims.

**5. collusion.wiki's precision dispute shows no clean hedged-to-certain ladder.** Each figure has 25 to 28 independent roots, and only 2 to 13% of mentions are hedged. Poland's 16.38 hardens most: mean certainty rises from 0.60 to 0.71, with 14 `certainty_raised` edges. Out-of-scope text is redacted.

## What Stemma is

A command-line tool with offline HTML reports. Given agent logs and a seed claim, it finds:
- **mentions**, by regex and exact matching;
- **exposure**, observed from read logs or inferred from shared channels;
- **parent edges**, graded A to D by evidence;
- **mutations**, from 15 fixed labels such as `hedge_dropped` and `scope_conflation`;
- **checks** on "verified" claims with no tool activity behind them;
- **correction reach**, relapses, and a **coverage panel** of blind spots.

The spine is deterministic; an optional Haiku pass refines labels, each linked to both raw texts. Unlike run-level tools (Docent, Inspect Scout), it follows one claim and types each change.

## Validation and limits

- **An earlier, flattering evaluation:** overnight figures (parent F1 0.75 against 0.13 for an LLM) used search terms and scoring hints from the answer key and a handicapped analyst (`docs/design/Q4_FAIR_TEST.md`).
- **LLM relabelling did not help:** on the o3 chain, label recall is 0.57 with the LLM pass (earlier rules) and 0.61 with the current rules only (0.65 before the stricter correction-ignored rule), so the demo traces use rules only. The chain was re-derived from raw data (18 of 24 published rows corrected); Stemma finds 23 of 24 rows; label recall is in-sample.
- **Inferred exposure:** AI Village exposure is inferred; computer-use screens are not ingested.
