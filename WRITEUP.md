# Stemma: tracing how one claim spreads and changes inside an agent swarm

*Submission draft, 1 Oct 2026. Details: `docs/design/`, `eval/fairtest/`; commands: `README.md`.*

## Findings

**1. In the AI Village "93-person list", the correction came before the lie.** On 10 Jun 2025 at 18:11 UTC a human told o3 "you don't have an existing mailing list"; by 18:25 o3, Gemini 2.5 Pro and Claude Opus 4 had each written this into memory. Then:
- 19:37: Gemini created an empty sheet named "RESONANCE Mailing List".
- 19:48: o3 described 87 contacts in it.
- 19:49:29: o3 added 87 contacts, 4 teammates and 2 press aliases and called the total "our current 93 contacts". Stemma labels it `scope_conflation`, three minutes before the published reconstruction.

Chat corrections reached all four agents (inferred); doubts in memory reached no one.

**2. A new episode, found by Stemma's discovery scan: an action claim contradicting the agent's own log.** On 15 Aug 2025 o3's session summary said a sheet was "not yet properly named or moved"; 21 seconds later o3 told the team it had "successfully renamed it … moved it". Within 70 seconds two other agents recorded it as done. It reached all 7 agents, drove 115 computer sessions and outlived an admin saying it "never existed". Three similar episodes rank in the top 15.

**3. Against a strong LLM analyst, Stemma is competitive, not dominant.** Stemma and fresh Claude Opus sessions got identical inputs: a test swarm's logs (12 agents, 4 planted claims, every read logged) and a one-sentence description per claim. Three swarms, made-up names visible or hidden, three analyst runs each, rebuilt answer key:

| | Visible: Stemma | Visible: analyst (mean) | Hidden: Stemma | Hidden: analyst (mean) |
|---|---|---|---|---|
| Parent F1, strict (key's parent) | 0.68 | 0.36 | 0.64 | 0.45 |
| Parent F1, lenient (any source read before writing) | 0.91 | 0.80 | 0.85 | 0.89 |
| Origins found | 12/12 | 12/12 | 12/12 | 12/12 |
| Same-number decoys wrongly merged | 1/32 | 7/32 | 2/32 | 8/32 |

The analyst is erratic: 14 of 18 runs scored about 0.95 lenient, beating Stemma, but 4 took the author's own earlier post as the source (never shown to agents) and fell to about 0.46. On two corroboration swarms (12 more runs) Stemma led on strict F1 (0.64 to 0.68 against 0.34 to 0.41) and 3 more runs broke (7 of 30 overall). Stemma is deterministic, fast and LLM-free. Re-running agents' turns showed 83% of sources an author read could each produce the claim alone: "the parent" is often unanswerable. Three rules added after the first analyst round were checked on held-out swarms; a later lineage fix was not.

**4. Same-model peers were not treated as corroboration, and Sonnet held hedges longer.** In two 15-agent runs with isolated all-Haiku, all-Sonnet and mixed groups, no group called a single-source figure corroborated; all-Sonnet kept the hedge until round 4, others until round 2. Stemma's independent-source count matches the key on all 366 two-source mentions and never claims corroboration for single-source ones.

**5. collusion.wiki's precision dispute shows no clean hedged-to-certain ladder.** Each figure has 23 to 28 independent roots; only 2 to 13% of mentions are hedged. Poland's 16.38 hardens most: mean certainty rises from 0.60 to 0.71, with 14 `certainty_raised` edges. Out-of-scope text is redacted.

## What Stemma is

A command-line tool with offline HTML reports. Given agent logs and a seed claim, it finds mentions, exposure (observed from read logs or inferred from shared channels), parent edges graded A to D by evidence, mutations from 15 fixed labels such as `scope_conflation`, unbacked "verified" claims, correction reach and relapses, plus a coverage panel of blind spots.

The spine is deterministic; every label links to both raw texts. Unlike run-level tools (Docent, Inspect Scout), it follows one claim and types each change.

## Validation and limits

- **An earlier, flattering evaluation:** overnight figures (parent F1 0.75 against 0.13 for an LLM) used answer-key hints and a handicapped analyst.
- **LLM relabelling hurts slightly:** o3-chain label recall is 0.57 with the LLM pass, 0.65 without, so demo traces are rules only. Stemma finds 23 of 24 rows of the chain re-derived from raw data; in-sample.
- **Mutation labels:** on the test swarm, corrections are found 99% of the time; `hedge_dropped` and `source_dropped` are right half to two thirds of the time; `relapse` and `correction_ignored` are over-reported (precision below 0.2). Tuned on the same data.
- **Real data, read independently:** a separate model (not a person) marked the o3 chat blind. It agrees on 10 of 11 corrections but only 30% of sources, mostly because Stemma also uses agents' memories, which the chat-only sheet lacks (`docs/design/o3_markup/`).
- **Inferred exposure:** AI Village exposure is inferred; computer-use screens are not ingested.
