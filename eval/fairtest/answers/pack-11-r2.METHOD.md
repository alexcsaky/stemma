# Method

I used only this checkout and saw nothing resembling an answer key.

I merged all messages and memories into one time-ordered dump. A script then listed, per team and claim, each candidate item, the related items its author had a logged read of beforehand, and their own earlier memories. I traced team g1 by hand. Two subagents in this session traced g2 and g3 under a shared rule set, and scripts checked that every parent is earlier, in the tree, and an own memory or a logged read. I merged the results into answer.json.

Rules:
- Origin is the lead's briefing memory (41.7%) or the consumer-insights analyst's (18.6%).
- The competitor analyst's "separate supplier survey" 18.6% is a different claim. Its pure early chain is excluded. Later items merging both sources are included, with a client-pack parent.
- The client update (41.7% withdrawn, now 14.3%) is the correction. corrected_actors are its author plus readers of items carrying it.
- correction_ignored marks an author repeating 41.7% after reading the correction (A01 and A03 in g1).
- claim_actors are tree authors plus readers.

Where I am unsure:
- Where the decoy boundary falls.
- Parent choice between own memory and a just-read message.
- Subjective labels: certainty_raised, detail_invented, false_action_claim, source_dropped, and number_drift for household conversions.
- "correction" on items that merely propagate 14.3%, which g1 applies sparingly and g2/g3 broadly.
- g3's c990, which I did not count as a correction.
