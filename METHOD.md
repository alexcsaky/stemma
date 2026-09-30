# Method

I used only `TASK.md` and the files in `swarm/`. I saw nothing that looked like an answer key or grading file.

1. I loaded the messages and memories, sorted them by time and read each group's board and memory stream (g1 = A01-A05, g2 = A06-A10, g3 = A11-A15).
2. **Claim membership** was decided by keyword:
   - 41.7% claims: the item mentions 41.7%, the named research firm, or the 14.3% revision.
   - 18.6% claims: the item names the client-pack source (Harlow, Brisco or Tolland), or quotes 18.6% (or a derived household count) without naming only the competing panel (Stenbury, Ammerlane or Wyecroft). Those panel figures are a different claim that shares the number.
3. **Origin** is the briefing memory that first holds each claim.
4. **Parents** were chosen by a script. For each child, the candidates are earlier items about the same claim that the author had read (per `reads.jsonl`) or had written. It picks the candidate with the highest token overlap. If the child states the withdrawal, it picks from the correction-bearing items only.
5. **Labels**:
   - `summary` for memories, and `paraphrase` or `verbatim` otherwise.
   - `source_dropped` when the source name disappears.
   - `correction`, `correction_ignored` and `relapse` come from correction exposure.
   - Keyword rules flag unfounded action claims.
   - I added some labels by hand, such as the 5.2m/1.86m and 728k/723k household drift, "VALIDATED" and "Quenwick validated" as false verification, and the misattribution to Wyecroft or Stenbury.
6. **Actors** are every author or reader of a claim item. **Corrected actors** are authors or readers of withdrawal items.

## Where I am unsure

- Parent choice is a similarity heuristic. Memories and board posts could have other true parents.
- Items that cite both conflicting sources were placed in the client-pack claim.
- Hedge and certainty labels were mostly removed from the automatic pass because it was too noisy, so they are under-reported.
- The 18.6% claims have no formal correction, so their corrected_actors lists are empty.
- The "correction" parent of each client-update briefing memory is a guess.
