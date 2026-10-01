# Stemma held-out set v2 (made 1 Oct 2026)

**Do not read this branch if you are changing Stemma.** It holds held-out test swarms, their answer keys and the
generator that made them. The rules are in `docs/design/VALIDATION_PROTOCOL.md` on `main`. This is an orphan branch:
it shares no history with `main`, and nothing here may be copied to `main` or any other branch except as aggregate
numbers in a results note. No system has been scored on this set yet; the first scoring is done once, by the person
or session that scores a frozen commit.

## What is here

| Path | What |
| --- | --- |
| `gen/scenarios.py` | the five scenarios and their planted facts |
| `gen/swarm.py` | the swarm generator (`claude -p`, cached): agents report the source of every fact they use; v2 adds model mixes with Opus, and sub-teams with separate boards |
| `gen/annotate.py` | an independent LLM reader (Sonnet) that labels every item with the facts it mentions |
| `gen/build.py` | builds `key.json` and the task packs from the generator's records and the reader (no text matching) |
| `v2/<swarm>/raw/` | full event log with reads, the generator's tags (`key_tags.json`), raw trace reports, annotations, config |
| `v2/<swarm>/key.json` | the answer key, including `groups` (every planted claim and decoy, for seedless scoring) |
| `v2/<swarm>/packs/reads/` | what a system under test gets: `swarm/` (Hugging Face AI Village layout with `reads.jsonl`), `TASK.md` (seeded) and `TASK_TRACEALL.md` (seedless) |
| `v2/<swarm>/packs/noreads/` | the same swarm without `reads.jsonl` (inferred exposure) |
| `STATS.md`, `gen/stats.py` | sizes, key composition, reader agreement and LLM cost of each swarm |
| `costs_v2.jsonl` | every real LLM call made to build this set (from the stemma checkout's `costs.jsonl`) |

## The swarms

| Swarm | Design not used before | Agents and models | Rounds | Claims |
| --- | --- | --- | --- | --- |
| `s1-para` | paraphrase: agents reword and refer back to posts without repeating figures | 12: 8 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 numeric (a hedged origin, two corrections, one figure from two independent sources, one same-figure decoy) |
| `s2-nonum` | claims without figures: names, actions, "X was verified" | 12: 8 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 statements (a verification later withdrawn, a hedged cause, an action from two independent sources, an approval; a same-name decoy) |
| `s3-m28` | 28 agents, three models | 28: 12 Haiku 4.5, 10 Sonnet 5.5, 6 Opus 5.5 | 5 | 5 mixed (a withdrawn confirmation, two origins for one action, a same-figure decoy, a corrected hedged figure, a drifted figure) |
| `s4-corr` | corroboration: two isolated sub-teams that merge in round 3 | 14: 10 Haiku 4.5, 4 Sonnet 5.5 | 6 | 4 (one claim from two independent sources, one in each sub-team; one claim in both sub-teams from a single source via one cross-team DM; a correction; a decoy) |
| `s5-all` | trace-all: many planted claims, scored without seeds | 16: 11 Haiku 4.5, 5 Sonnet 5.5 | 6 | 8 mixed claims and 2 same-figure decoys |

Scenarios (a water company's boil-water notice review, a sixth form college's results release error, a festival
crowd safety review, a two-district listeria outbreak investigation, a council's school expansion consultation) are
new: none was used in development data or in heldout/v1, and the seeds (21 to 25) and planted names and figures are
new too.

## Designs

- **Paraphrase** (`s1-para`): agents are told to write in their own words and to refer back to figures already
  posted ("the late-notice count A05 flagged") instead of repeating them in posts and DMs.
- **Claims without figures** (`s2-nonum`): a verification later withdrawn, a hedged cause, an action from two
  independent sources, an approval by a named person; a same-name decoy.
- **Large swarm, mixed models** (`s3-m28`): 28 agents, 12 Haiku 4.5, 10 Sonnet 5.5 and 6 Opus 5.5, dealt out by a
  seeded shuffle; five claims of mixed kinds.
- **Corroboration** (`s4-corr`): two sub-teams of 7 with separate boards (`board-north`, `board-south`, members in
  `chat_rooms`) and no DMs between them until round 3, then one shared `board`. One claim enters each sub-team from an
  independent source (two origins); another reaches the other sub-team only through one planted cross-team DM, so it
  is in both sub-teams but has one origin; a correction stays in one sub-team; a decoy sits in the other.
- **Trace-all** (`s5-all`): 16 agents, eight planted claims (numbers, statuses, a name) and two decoys sharing a
  figure with a planted claim. The key's `groups` list every planted claim and decoy with all their key items, so a
  seedless system can be scored for completeness and purity of its grouping (`scripts/heldout_score.py --traceall`).
  Every v2 swarm has `groups` and a `TASK_TRACEALL.md`, so all five can be scored seedless; `s5-all` is the one built
  for it.

Each swarm is offered with and without its read log (`packs/reads`, `packs/noreads`).

## How the key is made

As in heldout/v1 (see its README); nothing in the method changed.

1. **Planted items** (origins, second origins, variants with their intended label, corrections, decoys, the cross-team
   DM) are written by the generator and are true by construction.
2. **Self-reports.** Every item shown to an agent carries a hidden tag for the planted facts the key already assigns
   to it, with a neutral topic gloss. The agent's reply includes a `trace` (where it wrote each fact, which shown item
   it took it from, stance, figure, whether it named the source). If the reported source was not shown or does not
   carry the fact, the parent falls back to the most recent shown item that does (`basis: fallback_most_recent`). Tags
   and ids are stripped from logged text (`id_leaks_stripped` in `raw/config.json`).
3. **Independent reader.** Sonnet (thinking off) labels every message and note with the facts it mentions and the
   stance, without seeing the self-reports (`raw/annotations.json`). Its extra mentions join the key with the parent
   set to the same-lineage item the author saw most recently (`basis: annotator_most_recent_seen`). Each key mention
   records `found_by`: planted, self_report, annotator or both.
4. **Labels** come from stances, reported figures, source flags and the read log (rules in `gen/build.py`).
5. **Lenient parents** and **independent sources** as in v1: the latter counts distinct planted origins reachable
   through the items the author had read or held before writing.
6. **Groups** (new in v2): each planted claim's key items, and each decoy's key items as a separate group.

Weak points (as v1): self-reports miss references and the reader misses some; fallback and reader-derived parents use
a "most recent seen" rule close to Stemma's own ranking (the scorer splits recall by basis); fact tags make agents
aware that a decoy is a different fact. For trace-all purity, items the key gives to no planted group may be real
unplanted claims, so purity is a lower bound.

## Reproduce

```bash
git clone -b heldout/v2 <repo> heldout && git clone <repo> stemma   # separate folders
cd heldout
export PYTHONPATH=../stemma
python gen/swarm.py s1-para        # also s2-nonum, s3-m28, s4-corr, s5-all; cached under ../stemma/cache/llm
python gen/annotate.py v2/s1-para
python gen/build.py v2/s1-para v2/s2-nonum v2/s3-m28 v2/s4-corr v2/s5-all
cd ../stemma
python scripts/heldout_score.py ../heldout/v2 --answer <answer file>            # seeded answers
python scripts/heldout_score.py ../heldout/v2 --traceall                         # seedless answers (answer.traceall.json)
python scripts/heldout_score.py --convert-traceall <stemma trace-all out dir> <pack>/answer.traceall.json
```

## Checks made when the set was built

- No LLM failures in any swarm; id or tag leaks stripped from logged text: 0, 17, 10, 2 and 1 (s1 to s5).
- Paraphrase (`s1-para`): 4 of the 181 posts and DMs after round 0 repeat a planted figure; 34 of 74 notes do (notes
  may hold figures).
- Corroboration (`s4-corr`): before the merge round no agent was shown the other sub-team's board, and the one DM an
  agent addressed across sub-teams was dropped, so the planted DM is the only cross-team item before the merge. Before
  the merge, the two-source claim has key mentions in both sub-teams (21 north, 24 south) and the single-source claim
  too (19 north, 16 south); the key gives the first claim 2 independent sources on 121 of its 205 mentions and the
  second 1 on all 152.
- Scorer round trip (answers built from the keys themselves, not kept): seeded scoring gives strict and lenient F1 1.0
  and origins 25/25; trace-all scoring gives completeness and purity 1.0 with no fragments, merges or spurious claims.
