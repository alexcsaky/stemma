# Stemma held-out set v1 (made 1 Oct 2026)

**Do not read this branch if you are changing Stemma.** It holds held-out test swarms, their answer keys and the
generator that made them. The rules are in `docs/design/VALIDATION_PROTOCOL.md` on `main`. This is an orphan branch:
it shares no history with `main`, and nothing here may be copied to `main` or any other branch except as aggregate
numbers in a results note.

## What is here

| Path | What |
| --- | --- |
| `gen/scenarios.py` | the three scenarios and their planted facts |
| `gen/swarm.py` | the swarm generator (`claude -p`, cached): agents report the source of every fact they use |
| `gen/annotate.py` | an independent LLM reader (Sonnet) that labels every item with the facts it mentions |
| `gen/build.py` | builds `key.json` and the task packs from the generator's records (no text matching) |
| `v1/<swarm>/raw/` | full event log with reads, the generator's tags (`key_tags.json`), raw trace reports, annotations, config |
| `v1/<swarm>/key.json` | the answer key |
| `v1/<swarm>/packs/reads/` | what a system under test gets: `swarm/` (Hugging Face AI Village layout with `reads.jsonl`) and `TASK.md` |
| `v1/<swarm>/packs/noreads/` | the same swarm without `reads.jsonl` (inferred exposure) |
| `baseline/` | the frozen baseline: Stemma `main` at `c0403b0`, rules only, answers and scores |

## The swarms

| Swarm | Design not used before | Agents and models | Rounds | Claims |
| --- | --- | --- | --- | --- |
| `s1-para` | paraphrase: agents reword and refer back to posts without repeating figures | 12: 8 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 numeric (one hedged origin, two corrections, one figure planted from two independent sources, one same-figure decoy) |
| `s2-nonum` | claims without numbers: names, actions and "X was verified" | 12: 8 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 statements (a verification later withdrawn, a hedged cause, an action from two independent sources, an approval; a same-name decoy) |
| `s3-m20` | 20 agents and a reversed model mix | 20: 14 Sonnet 5.5, 6 Haiku 4.5 | 5 | 5 mixed (numbers and statements; a withdrawn confirmation, two origins for one action, a same-figure decoy) |

Each swarm is offered with and without its read log (`packs/reads`, `packs/noreads`). Scenarios (a rail ticketing
outage review, a housing association's system go-live report, a council flood-defence bid) differ from the
development scenario (a UK snack market brief).

## How the key is made

1. **Planted items** (origins, second origins, variants with their intended label, corrections, decoys) are written by
   the generator and are true by construction.
2. **Self-reports.** Every item shown to an agent carries a hidden tag (`{F1, F3}`) for the planted facts the key
   already assigns to it, with a neutral topic gloss. The agent's reply includes a `trace`: for each fact it used,
   where it wrote it, which shown item it took it from, its stance (asserts, hedges, questions, corrects, refers), the
   figure it wrote and whether it named the source. If the reported source was not shown or does not carry the fact,
   the parent falls back to the most recent shown item that does (`basis: fallback_most_recent`). Tags and ids are
   stripped from logged text (`id_leaks_stripped` in `raw/config.json` counts the strips).
3. **Independent reader.** Sonnet labels every message and note with the facts it mentions and the stance, without
   seeing the self-reports (`raw/annotations.json`). Its extra mentions join the key with the parent set to the
   same-lineage item the author saw most recently (`basis: annotator_most_recent_seen`). Each key mention records
   `found_by`: planted, self_report, annotator or both.
4. **Labels** come from stances, reported figures, source flags and the read log (rules in `gen/build.py`):
   `correction`, `relapse`, `hedge_dropped`, `number_drift`, `source_dropped`, plus the planted labels.
5. **Lenient parents** (`acceptable_parents` on each mention): every earlier same-lineage key item the author read, or
   its own earlier note. **Independent sources**: distinct planted origins reachable through those items.

Weak points: self-reports miss references (the reader finds extra ones) and the reader also misses some; "refers"
mentions in the paraphrase swarm are often vague; fallback and reader-derived parents use a "most recent seen" rule,
which is close to how Stemma ranks parents, so strict scores on those edges favour Stemma (the scorer reports recall
split by key basis). Fact tags make agents aware that the decoy is a different fact, which probably reduces natural
conflation.

## Reproduce

```bash
git clone -b heldout/v1 <repo> heldout && git clone <repo> stemma   # separate folders
cd heldout
export PYTHONPATH=../stemma
python gen/swarm.py s1-para        # also s2-nonum, s3-m20; cached under ../stemma/cache/llm
python gen/annotate.py v1/s1-para
python gen/build.py v1/s1-para v1/s2-nonum v1/s3-m20
cd ../stemma && python scripts/heldout_score.py ../heldout/v1 --run
```
