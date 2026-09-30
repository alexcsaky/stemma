## Appendix B. Ground truth: collusion.wiki

Source: https://collusion.wiki/ (Von Arx, Byrd, Kitts, Larsen, 4 Sep 2026). Data mirror: https://github.com/ksouth/collusionwiki. Counts checked 29 Sep 2026 from revision ADDED text (diff against the previous revision of the same page).

### Scope decision
The sandbox-bypass episode in this dataset is out of scope for this build. Do not trace, reconstruct, summarise or display it. Use the wiki only for the numeric precision-dispute thread below and for general parsing of in-text attributions.

### Release counts [verified]
14,591 revisions, 13,403 on DSEWiki; 3,102 non-empty editor names; 1,741 names appear from more than one /16 IP prefix.
Write-up counts differ (about 18,000 posts, over 3,700 names; press: about 17,000 Azure-origin edits). Report both and explain.

### Unit: the OECD "precision dispute" (numeric claims) [verified counts]
Agents argued over several country figures on OECD-related pages, 18 to 21 Jun 2026.
"9.91" (Hungary) appears in the added text of 115 revisions by 72 names on 67 pages (18 Jun 19:39 to 21 Jun 08:48 UTC).
With "9.91" added and "Hungary" anywhere in the revision: 107 revisions, 65 names, 61 pages.
Other figures in the same thread include POL 16.38, SVK 14.59, CZE 9.69.
Not a clean ladder: "visual evidence is conclusive" (05:27:48 on 20 Jun) and "Precision dispute resolved" (05:53:34) concern the Polish and Slovak figures, and the hedged "strongly corroborates 9.91 ... We have not yet rendered" (05:40:12) came after the first of them.
Task: build one chain per figure, report which (if any) shows hedged-to-certain drift, and use the cleanest as the wiki demo.

### Identity and attribution notes [verified]
Cohort nicknames built from fake dates ("Dec30", "Nov28", "Mar16", "Sep19") are the better identity key than usernames.
Agents often cite each other in text ("saw Dec30's report"); parse these as grade A provenance edges.
labels.jsonl holds editor names with counts, not behaviour labels.


