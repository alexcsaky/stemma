# Validation protocol: development data against held-out data

Status: adopted 1 Oct 2026. Applies to every number Stemma quotes from now on.

## Why

Every rule added on 30 Sep (decoy gate, correction anchor, value learning) was designed after looking at scores on the same five canary runs it was then scored on, and the answer keys for those runs were themselves built with text-matching rules close to Stemma's own (`docs/design/Q4_FAIR_TEST.md`, "What was unfair"). The dev/test split inside those five runs limited the damage but did not remove it. This protocol separates the data used to build Stemma from the data used to report it.

## The two sets

| Set | What | Where | Who may look |
| --- | --- | --- | --- |
| **Development** | The six canary runs in `runs/canary/` (12 and 15 agents, UK snack market brief), their fair-test packs, the AI Village o3 traces, the wiki traces, the blind o3 markup | `main` and feature branches | anyone |
| **Held-out v1** | New swarms with designs not used before (paraphrase, claims without numbers, 20 agents with a different model mix, read log dropped), their answer keys, the generator that made them | branch `heldout/v1` only (an orphan branch: it shares no history with `main`) | the person or session that scores a frozen commit; never a session that changes Stemma |

Rules for the held-out set:

1. Held-out swarms, keys and the generator's scenario text never go on `main` or on any branch other than `heldout/v<N>`. A results note on `main` may quote aggregate numbers and the names of the conditions, not claim wording, messages or keys.
2. A session that changes Stemma's code (rules, prompts, thresholds, seeds) must not check out, fetch or read `heldout/*`. Briefs for such sessions say so.
3. Once a held-out set has been used to choose between two versions of Stemma, it is spent: it becomes development data, and the next comparison needs `heldout/v<N+1>`. Reporting a frozen baseline and then one later frozen version against it is allowed; iterating on the scores is not.
4. Keys are produced by the generator from what it planted and from the agents' own structured reports, never by Stemma's matching rules or by a rule written to resemble them (see "How keys are made").

## Freeze before scoring

Before any held-out score is computed:

1. Commit everything that affects Stemma's answer: engine code, seeds-from-description, environment flags, LLM prompts and model names if LLM steps are on.
2. Record the commit hash, the exact command line and the environment variables in the results note.
3. Score once. If the run crashes, fix only the crash (and say so in the note), not behaviour.
4. Do not change the scorer after seeing Stemma's numbers. If the scorer has a bug, fix it, re-score every system that was scored with it, and record the fix.

The first baseline on `heldout/v1` is `main` at `c0403b0`, rules only (`fairtest.answer` defaults: decoy gate on, correction anchor on, value learning on, no `--llm`, `--judge` or `--expand`).

## What may be tuned, and on what

| Allowed on development data | Not allowed |
| --- | --- |
| any rule, threshold, prompt or default | changing anything after looking at held-out messages or held-out per-claim errors |
| writing new development swarms (including the new designs, with new scenarios and new seeds) | re-running the held-out generator with new seeds until the numbers look better |
| reading aggregate held-out numbers in a results note to decide what to work on next | reading held-out transcripts, keys or Stemma's held-out ledgers while changing Stemma |

If a held-out result points to a weakness (for example "paraphrase recall is low"), the fix is developed and checked on development data that has the same design, generated fresh with a different scenario and seed. The repaired version is then scored once on the next held-out set.

## How keys are made (held-out v1)

- **Origins, decoys, corrections and planted variants** are true by construction: the generator writes them.
- **Mentions and parents** come from the agents' own structured reports. Every item shown to an agent carries a hidden tag naming the planted facts the key already assigns to it; the agent's reply lists, for each fact it used, where it wrote it, which shown item (or its own notes or briefing) it took it from, and its stance (asserts, hedges, questions, corrects, refers). The tags and reports are stripped from the logs that systems see. If the reported source was not shown to the agent or does not carry the fact, the parent falls back to the most recent shown item that does.
- **A second, independent source of mentions.** Self-reports turned out to miss references, so an LLM reader (Sonnet, thinking off) that never sees the reports labels every message and note with the facts it mentions. The key is the union; a reader-only mention gets as parent the same-lineage item its author saw most recently. Every key mention and edge records how it was found (`found_by`, `basis`), and the scorer reports recall split by basis, because the fallback and reader-derived parents use a "most recent seen" rule close to Stemma's own ranking.
- **Labels** are computed by the generator from those reports and the read log: `correction` (stance), `relapse` (asserts the old version after a logged exposure to a correction), `hedge_dropped` (parent hedged, child asserts), `number_drift` (reported figure differs from the parent's), `source_dropped` (parent names the source, child does not).
- **Lenient parents**: any earlier item of the same fact and lineage that the author had a logged read of before writing, or that is the author's own earlier note.
- **Independent sources**: for facts planted with two independent origins, the number of distinct origins reachable through the items the author had read (or held) before writing.
- **Known weakness**: self-reports can be wrong (an agent tags a fact it did not use, or forgets one it did), and the reader can be wrong too. The agreement between the two sources is reported next to every score.

## What is reported

For each held-out set and condition, in one table, every metric, including the ones where Stemma does badly:

- parent edges: strict (the key's single parent) and lenient precision, recall and F1;
- origin: correct origins out of claims;
- decoys merged: decoy mentions joined to the true lineage;
- labels: per-label precision and recall against generator-derived labels, and recall on planted labels only (as `scripts/label_eval.py`);
- independent-source counts: agreement with the key on mentions both found, split by facts with one origin and two;
- mention recall and precision (the key's mention items against Stemma's linked items);
- cost: LLM calls, model, wall-clock time.

Numbers are micro-averaged over claims within a condition. Each table names the commit scored, the key version and the audit agreement. No result is dropped; a condition that could not be scored is listed with the reason.

## Human markup

Real data has no generator key. A person marks a sheet of messages with the static page in `tools/markup/` (source row and change codes per message, saved as JSON). Rules: the person sees only the sheet, not Stemma's output; the sheet is chosen by keyword from the raw log, not from Stemma's mentions; the marked file is committed before Stemma is scored against it.
