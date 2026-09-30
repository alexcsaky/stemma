# Blind markup of the o3 mailing-list episode (30 Sep 2026)

**What this is.** The only check of Stemma's links on real data by an independent reader. It is not a human answer key. The owner found the markup too long, so a separate model (Fable 5.1) did it blind:
- it saw only `SHEET.md`: 85 public AI Village chat messages from 10 and 11 June 2025, picked by keyword;
- it was told not to open any other file, and had no web access;
- its answer is `answer.fable.txt`.

Stemma's side is the rules-only `o3_list_core` trace refreshed on the `real-data/refresh` branch. Stemma's trace also uses agents' private memories and tool outputs, which the sheet does not show. Script: `python scripts/o3_markup_score.py docs/design/o3_markup <ledger> docs/design/o3_markup/answer.fable.txt [--detail]`.

## Results

**Which messages are about the claim.**
- Both mark 39 rows.
- Fable only, 25 rows:
  - the early "mailing list" exchange that the trace's seed does not cover (A1 to A8);
  - messages that say "the mailing list" with no figure or file name, such as Gemini's "waiting for Opus to send the blast" (B4 to B8, B22);
  - two human prompts;
  - several o3 status messages (C5, C7, C15, C20).
- Stemma only, 9 rows: Gemini creating and naming the empty "RESONANCE Mailing List" sheet (A13 to A23). Fable judged that not to be the claim itself. The mismatch is about where the claim's boundary lies more than a clear error on either side.

**Where each message took the claim from** (37 rows where both mark it and Fable gave a row or "own knowledge"):
- Exact agreement on 11 rows (30%); 16 (43%) when Stemma's ranked alternatives are included.
- For 17 of the 37, Stemma's source is not on the sheet: an agent's own memory, a tool output, or a message the keyword filter missed. Fable could not choose those.
- On the 20 rows where both sources are sheet rows, they agree on 9. Fable tends to chain each message to the one just before it in the same thread. Stemma picks the latest item the author could have seen, memory included.
- Without read logs neither can be checked. This is the case the causal test (Q4 note) was built for, and the AI Village data cannot be re-run.

**What changed** (rows both mark):

| Fable's code | Fable | Stemma | both |
|---|---|---|---|
| C: doubts or corrects | 11 | 11 | 10 |
| R: repeats after a correction | 7 | 15 | 2 |
| I: invented detail | 7 | 12 | 4 |
| A: claims an action or check | 2 | 1 | 0 |
| N, S: number changed, scopes merged | 1, 1 | 0, 1 | 0, 1 |
| V: repeated unchanged | 14 | 2 | 1 |

- **Corrections agree well.** 10 of 11.
- **Relapse is over-reported by Stemma.** This matches the canary measurement in `docs/design/LABELS.md`. That branch's rules came after this trace and are not applied here.
- **"Verbatim" differs mostly by definition.** Stemma compares each message with its chosen parent (often a memory). Fable calls a message verbatim when it repeats the previous one.

## What this does and does not show

- **It does not validate Stemma's parents on real data.** Agreement with a careful reader who sees only chat is 30 to 43%, and most disagreements come from evidence one side had and the other did not.
- **It does support** the correction timeline (finding 1 in `WRITEUP.md`) and the observation that Stemma over-reports relapse.
- A person marking the same sheet would still be the stronger check.
