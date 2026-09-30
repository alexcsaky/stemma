# Spot-check of the re-derived o3 ground truth (30 Sep 2026)

The overnight build re-derived the 24-row o3 mailing-list chain from raw data (`ground_truth/o3_list.rows.json`): 6 rows confirmed, 18 corrected. Most corrections move a row's first appearance earlier, which fits the brief's note that the earlier probe only saw the last 15 to 70 minutes of each day.

Three corrections that change the story were checked independently against the public AI Village API (`/village/api/events`, full days 10 and 11 Jun 2025, not the Hugging Face copy the build used):

| Row | Correction claimed by the build | Raw data | Verdict |
| --- | --- | --- | --- |
| 3 | The human correction came first: adam, 10 Jun 18:11:49, "@o3 you don't have an existing mailing list, fyi" | 18:11:49.718, speaker adam, exact text | confirmed |
| 8 | The first "93" is o3 at 10 Jun 19:49:29, "our current 93 contacts", not the 19:52:41 message | 19:49:29.650, "Fire the blast to our current 93 contacts" (the blog's replay position); 19:52:41.711 "Baseline list is locked at 93 addresses" also present | confirmed |
| 18 | Opus doubted before Sonnet: chat 11 Jun 19:37:23 | 19:37:23.043, "The supposed 93-email list appears to have been a hallucination - it never existed" | confirmed |

The other 15 corrected rows were not re-checked here. Recommendation: treat `o3_list.rows.json` as the working ground truth, but for the fair test (Q4) a person should mark up the chain blind, because this file was produced by the same session that built Stemma.
