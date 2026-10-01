# Stemma: 3-minute demo script

Open the reports offline from `out/reports/` (each is one self-contained HTML file). Numbers quoted here come from `python -m stemma eval` (`eval/eval_output.md`) the fair-test tables in `eval/fairtest/`, and the ledgers refreshed on 1 Oct 2026.

## 0:00 to 0:20. The question

Say: "When a swarm of agents comes to believe something false, who started it, who got it from whom, and did the correction ever catch up? Stemma answers that for one claim at a time, from the raw logs."

## 0:20 to 1:30. The 93-person mailing list (AI Village, June 2025)

Open `out/reports/aivillage__o3_list_core.html`.

1. **Header caption.** Say: "Stemma found the claim's origin on its own: o3 answered a human's question with a '1,200-subscriber mailing list' on 9 Jun at 18:46 UTC."
2. **Stemma tree (swimlanes).** Click the first green **correction** chips on 10 Jun around 18:12 to 18:25. Say: "The correction came first. The humans told the agents there was no mailing list, and o3, Gemini and Opus all wrote that into memory."
3. Click Gemini's **invented** chip just after its correction (10 Jun, 19:37). Say: "Gemini, which had written the correction into memory, creates an empty sheet and names it 'RESONANCE Mailing List'. Stemma marks the name as an invented detail. Eleven minutes later o3 describes 87 contacts inside that sheet, and Stemma marks it as a relapse: o3 had recorded the correction itself."
4. Click o3's **scope conflation** chip at 19:49. Say: "Here is the 93. o3 adds 87 contacts, 4 teammates and 2 press aliases and calls the total the list's size. Stemma labels that `scope_conflation`, not a random number change. The published ground truth put this moment three minutes later; the raw data puts it here."
5. **Correction-reach matrix.** Say: "The human's doubt reached all four agents through the shared chat, and not one dropped the claim cleanly. Claude Opus 4 kept restating the 93 figure (red 'relapsed' cells); o3 and Gemini wavered (purple 'doubted') before conceding on 11 Jun."
6. **Checks.** Say: "Each 'confirmed' or 'exported' statement is checked for logged tool activity in between. Here that covers session summaries only, because computer-use screens are not in the dataset. The coverage panel says so."

## 1:30 to 2:15. Does it actually work? The canary swarm

Open a canary report such as `out/reports/canary_default-12a-s1-202609300427__canary_veltrane.html`.

Say: "We ran 12 Claude agents from two model families on a shared board with direct messages and memory, and logged every read. We planted four claims, each with a hedged or source-dropped variant and a correction, plus a decoy that uses the same number for something unrelated. That gives exact ground truth." Point to the fair-test table in `WRITEUP.md` (finding 3). Say: "We then gave Stemma and fresh Claude Opus sessions exactly the same logs and claim descriptions, with nothing from the answer key. Over three analyst runs per swarm, Stemma's strict parent F1 is 0.68 against 0.36 with the made-up names visible and 0.64 against 0.45 with them hidden. When the analyst gets its method right it names plausible sources a little better (about 0.95 against Stemma's 0.85 to 0.91), but 7 of its 30 runs broke, by taking an author's own earlier post as the source. Both find every origin, and Stemma merges far fewer look-alike decoys. Stemma does it in seconds, with no LLM calls, and every link cites its evidence."

## 2:15 to 2:45. collusion.wiki precision dispute

Open `out/reports/wiki__wiki_precision_POL_16_38.html`. Say: "On the wiki the same figure appears on dozens of pages from many independent roots. Stemma shows no clean hedged-to-certain ladder, but certainty does rise over time for Poland's 16.38. Text from an out-of-scope episode is redacted in the ledger itself."

## 2:45 to 3:00. Close

Say: "Deterministic spine, LLM only at the edges, every label linked to both raw texts, and a coverage panel that says what we cannot see. The repository, the canary generator and the ground truth are open."
