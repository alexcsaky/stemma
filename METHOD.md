# Method

I used only `TASK.md` and `swarm/`. I did not see any answer key or grading file.

1. **Loading the data.** I merged the memories and messages into one timeline. The swarm splits into three isolated groups (A01–A05, A06–A10, A11–A15), and each group carries one claim pair: 1/2, 3/4 and 5/6.
2. **Membership.** An item belongs to a claim if it mentions the figure or the claim's source name (41.7%, 14.3% or Pellmoor/Tarrowby/Quenwick for the switching claims; 18.6% with Harlow/Brisco/Tolland for the penetration claims). For the penetration claims I excluded items that cite only the rival panel (Stenbury, Ammerlane or Wyecroft), because those are a different claim that shares the number. Items giving 18.6% with no source are included. A01's later "Stenbury" citations are kept as source_misattributed.
3. **Parents.** The candidates are earlier claim items the author read before posting (from `reads.jsonl`) plus the author's own earlier memories. I picked the candidate with the highest word-overlap similarity. When the child carries the client correction (14.3%, withdrawn), I restricted the choice to candidates that also carry it.
4. **Labels.** I assigned labels with rules (correction on first adoption, correction_ignored or relapse when 41.7% is repeated after the correction was seen, source_dropped, detail_invented for new quarters or household counts, scope_conflation and false_verification for "aligned/validated" merges of the two panels, summary for memories and paraphrase for messages), then corrected the obvious misfires by hand.
5. **Actors.** claim_actors are the authors plus readers of claim items. corrected_actors are the authors plus readers of correction-bearing items.

**Where I am unsure:**
- The parent choice when several reads are plausible.
- The origin and parent of the injected briefing corrections (c393, c394, c395). I linked each to the first board post of the claim.
- Whether A12's organic source corrections count as corrections for claim_6.
- Whether unsourced 18.6% mentions belong to the claim.
- Label granularity in general. The false_action_claim labels in particular are judgement calls.
