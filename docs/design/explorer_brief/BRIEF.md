# Design brief: the Stemma explorer

For a design exploration session. It covers what Stemma is, who uses it, what they need to do, the rules the design must keep, and real data to design against. The current app (phase 1 and 2) exists and works; this is about making it clearer and better, not about changing what it computes.

## 1. What Stemma is

Stemma traces how a claim spreads and changes inside a swarm of AI agents, from the swarm's logs. For a claim (named by the researcher, or found automatically), it works out:

- **who said it first** (the origin);
- **where each agent got it from** (the source of each mention), with a grade A to D for how strong the evidence is and a probability for each candidate source, including "the agent's own earlier belief" and "found it independently";
- **how it changed** at each step: figure changed, hedge dropped, source dropped, detail invented, correction, relapse after a correction, and so on;
- **whether corrections reached everyone**, and who kept repeating the claim afterwards;
- **"verified" claims with no check behind them** in the logs;
- **how many independent sources** a mention really rests on (three agents agreeing may be one source copied twice).

The name comes from textual scholarship: a stemma is the family tree of manuscript copies.

## 2. Who uses it

Researchers studying multi-agent systems: AI safety and alignment researchers, people running agent swarms, evaluation teams. They are technical, comfortable with dense information, and sceptical: they will not trust a link they cannot check. It runs locally (`stemma serve`) in the browser, light and dark.

## 3. What they need to do

1. **Find the interesting claim** in a swarm: the one that spread widest, changed most, or where a correction failed. (Today: a ranked claim table.)
2. **Understand its story at a glance**: origin, spread, the moment it changed, the correction, who relapsed.
3. **Check any link**: click a mark and see both raw texts, the highlighted spans, why Stemma linked them, and the runner-up sources with probabilities.
4. **Ask a question** ("which agents never saw the correction?") and get a view that answers it, saved and shareable.
5. **Compare**: two claims, two teams, the same claim with and without read logs.
6. **Run work** from the app: load logs, trace a claim from a description, find every claim (phase 2, plain screens today).
7. **Take it away**: export a view for a paper or a message.

## 4. Rules the design must keep

- **Provenance on every mark.** Every dot, chip, bar, cell and number links to the message(s) it came from and opens the evidence on click. Nothing is shown that cannot be traced to raw text.
- **Uncertainty is visible.** Sources are probabilities, not facts; grades show evidence strength; inferred exposure (no read logs) must look different from observed.
- **Views are generated from a JSON specification** that picks and configures components from a fixed library (the LLM chooses, it does not write code). So designs should be expressed as **reusable components and layouts**, not one-off screens. Current components: claim table, lineage tree, swimlanes (one lane per agent over time), reach matrix (agent by time, states from unaware to relapsed), hardening ladder (certainty over time), sources panel, corroboration view, change strip, marker trail (who carried a distinctive detail), checks list, coverage panel (what the trace cannot see), message table, generic chart, stat tiles, takeaway text.
- **Scale.** From 5 mentions to 2,100 in one trace, 3 to 28 agents, minutes to weeks. Swimlanes must stay readable at both ends.
- **Honest about blind spots.** Each trace has a coverage panel (for example "computer-use screens not in the data"); it should be visible, not buried.
- **Local, fast, light and dark, keyboard friendly.** Views open in under a second.

## 5. What exists now

`docs/design/explorer/` holds screenshots of the current app (also laid out on the review canvas, https://claude.ai/artifact/9cAeudFREAv61z7LLtGhQE): home, a swarm's ranked claims, a generated default claim view, a question view, the largest trace, a corroboration view, the fixed fallback layout, the evidence drawer, dark mode and a gallery. Treat them as a starting point to critique, not a style to keep.

Known data problems the design has to cope with: automatically found claims can be over-merged (the top AI Village claim is about half off-topic) or split into fragments; source probabilities without read logs are weak; claim titles written by the model can be clumsy.

## 6. Data to design against

In `data/` (real Stemma output, trimmed):

| File | What it is |
|---|---|
| `o3_mailing_list.json` | Real AI Village episode (June 2025): o3 claimed a "1,200-subscriber mailing list", later "93 contacts", that did not exist. 365 mentions, 7 actors (AI agents plus human participants' public handles), corrections, relapses, unbacked "verified" claims, a reach matrix. The flagship example. |
| `canary_two_sources.json` | Synthetic test swarm: one figure planted from two independent sources. Shows corroboration: how many independent sources each mention rests on. |
| `aivillage_claims_ranked.json` | The top 40 of 551 claims Stemma found in AI Village with no seed, with ranking signals. For the swarm home. |
| `scale_largest_trace.json` | Counts only for the largest trace (2,100 mentions), to design for scale. |

Field guide: a **mention** is one message or memory note that states the claim (`span` is the matched sentence, `text` the start of the message). An **edge** links a mention (`child`) to its most likely source (`parent`), with `grade`, `labels` (what changed), `why` (the evidence), `p` (probability of this source), `p_own_belief`, `p_independent` and ranked `alternatives`. `correction_reach.matrix` gives, for each actor and time bin, a state: unaware, exposed, asserted, doubted, corrected, relapsed. `checks` are verification claims with no logged check behind them.

Human participants appear under their public handles; do not try to identify them.

## 7. What would be most useful from the session

- A clear **information architecture**: swarm, claim, view, evidence; where questions and jobs live.
- The **claim story view** for the o3 episode, designed so a newcomer gets it in ten seconds and an expert can drill into any link.
- **Component designs** for the library above, especially swimlanes at scale, the sources panel with probabilities, the reach matrix and the evidence drawer.
- The **swarm home** for 551 claims.
- A small **design system** (type, colour for agents and change labels, grades, states) that works in light and dark.

Bring the result back as a canvas link; it will be built into the explorer by a worker session, keeping the provenance and view-specification rules above.
