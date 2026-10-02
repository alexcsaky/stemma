# Q8: Explorer direction after phases 1 and 2

Status: agreed in discussion with the owner on 2 Oct 2026. Not yet built. It revises parts of `Q7_EXPLORER.md` (sections 5, 6 and 10): where the two disagree, this note wins. Stemma principle 4 in the kb records the core rule.

## 1. The bar

Most researchers today review agent transcripts by asking Claude Code (or a similar assistant) about the raw logs. Stemma only has to be **clearly better than that** for the questions researchers ask about how claims spread. It does not have to be a perfect analyst. Two consequences:

- **Speed and flexibility matter as much as rigour.** A researcher can ask Claude Code anything in seconds. If Stemma makes them wait for a view or fight a rigid layout, they will go back.
- **Interpretation is not forbidden, it is labelled.** Claude Code interprets freely and unchecked; anything we add on top of that (grounding, checks, labels) is already an improvement.

Where Stemma has to win, and has evidence that it can:

| | Plain Claude Code on the logs | Stemma |
|---|---|---|
| Completeness | Reads what fits in context; samples the rest (AI Village June is 3,854 events plus 2.4 GB of memories) | Finds every mention it can match: 86 to 87% on held-out v2 with `--match llm` |
| Grounding | Answers checked only by re-reading the logs | Every mark and sentence links to the exact message |
| Consistency | Varies run to run; 7 of 30 strong-model analyst runs broke silently (Q4 fair tests) | Deterministic for the rule parts; LLM parts cached and recorded |
| Overview | Prose | Reach over time, lineage, sources with probabilities, at a glance |
| Flexibility | Any question, any follow-up | Weak today: fixed queries and components |

The plan below keeps the first four and closes the last gap.

## 2. Questions become visible queries, not a fixed list

Researchers will ask questions nobody anticipated. The model **translates** a question into a query over Stemma's data plus a choice of standard chart; the result is computed by code, and the model never sees it.

- **Data as tables:** messages, reads, mentions, links (with grade, probability, labels), reach states, checks, claims. Queried with a small query language or SQL (DuckDB is the obvious candidate).
- **The query is shown** in plain English and as code, and the researcher can edit it. A wrong translation is visibly wrong, not a confident wrong answer.
- **Charts are a small, honest set:** timeline, swimlanes, matrix, table, lineage tree, counts, plus the existing components.
- **Unanswerable questions are said to be unanswerable** ("Stemma has no record of what agents saw on screen"), not approximated.

This replaces Q7's "ask a question produces a composed view" as the default path. Composed views stay as a fallback.

## 3. Description by default, readings flagged

Three layers, treated differently:

1. **Raw logs:** shown as they are.
2. **Stemma's inferences** (mentions, sources and their probabilities, change labels, claim groups): always marked as inferences, with how they were made (rule or LLM), their grade or probability, and the raw text one click away. A label such as "relapse" shows its rule ("restated a figure the corrections rejected, after holding a correction").
3. **Presentation:** what is shown and emphasised.

Rules for presentation:

- **Defaults are neutral:** the same overview for every claim, ordered by time; the swarm home is sortable columns of explicit signals (agents reached, corrections, relapses, figure changes, unbacked verifications) rather than one blended "interest" score.
- **Highlighting comes from rules the researcher can see and change** ("highlight where the figure changed"), not from a model's sense of what is interesting.
- **Summaries are built from a fact list.** Code computes the facts (first statement, reach, corrections, figure changes, with links); the model writes readable prose from that list only, never from the raw logs. Quotes may be trimmed (verbatim, with marked ellipses); a short paraphrase ("gist") is allowed if visibly labelled as one.
- **Readings are allowed but flagged.** A sentence that goes beyond the facts (cause, intent, evaluation, certainty, generalisation) is kept but marked as a reading, with its evidence linked. It is not deleted.

## 4. Oversight: light, and focused on facts

- **Hard checks (block and fall back to the plain template):** every number, name and time in generated text comes from the fact list; every quote is verbatim; every attribution names the right agent; every sentence links to evidence.
- **Soft checks (flag, do not block):** a small model marks sentences that read beyond the facts.
- **Record:** every generated sentence with its facts and check results, so we can see whether flagged readings tend to be wrong, and tighten only if they do.
- **Regression set:** a handful of "tempting" traces (an obvious villain, an apparent cause), rerun when prompts or models change.

This replaces Q7 section 6's provenance check (which accepted a number found anywhere in the data) and its critique round on emphasis.

## 5. Plug into Claude Code, not only compete with it

Expose Stemma as a tool Claude Code can call: an MCP server (or the existing CLI) with queries such as "mentions of claim X by agent Y after time T", "candidate sources of this message, with probabilities", "who held the claim but never saw a correction", "trace this claim from a description". Answers carry explorer links.

The researcher keeps their current workflow, but the assistant's answers rest on complete, grounded data instead of whatever fitted in its context. The explorer becomes the place to see and check, not something to adopt wholesale. This is a parallel track to the explorer work and probably the fastest route to "better than default Claude Code".

## 6. What changes in the code

| Item | Today | Change |
|---|---|---|
| AI takeaways on generated views | Free prose, lenient number check | Fact list, prose from the list only, hard checks, readings flagged |
| Default views | LLM-chosen layout with a "why" | Neutral default per claim; LLM choice only on request |
| Swarm home | One blended score | Sortable explicit signals |
| Ask a question | LLM composes a view | Question to visible, editable query plus standard chart; composition as fallback |
| Inference marking | Grades and probabilities, inconsistently | Every inferred element marked, with method and rule |
| Query layer | 10 named queries, fixed filters | Tables plus a query language |
| Claude Code access | CLI only | MCP server with grounded queries and explorer links |

Two worker rounds, roughly: (1) tables, query layer, question-to-query translation and the MCP server; (2) explorer changes (query panel, neutral defaults, fact-list summaries and checks, inference marking), shaped by the design session.

## 7. How we will know it works

Compare against the real baseline: researchers (or, until we have them, strong-model stand-ins with a fixed protocol) answering the same questions about the same traces, once with plain Claude Code on the logs and once with Stemma (explorer, and Claude Code with the Stemma tool). Measure:

- **correctness** against the answer key on test swarms, and against careful human reading on real data;
- **time to answer**;
- **how often the shown query had to be corrected**;
- **unsupported statements** in the final answer (claims with no evidence behind them).

Questions should be written by someone other than the people building it, and include ones nobody planned for.
