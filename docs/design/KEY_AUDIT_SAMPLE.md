# Answer-key audit sample: run default-12a-s1-202609300427

The LLM judge (Claude Haiku, every sentence against every claim) and the canary answer key disagree on 293 sentence-claim pairs: 188 where judge says yes, key says no, 105 where key says yes, judge says no. Below is a random sample of 40 (seed 7).

Caveat: "key says" is a sentence-level projection of the key's mention spans (a sentence counts if it overlaps a key span), so a few disagreements may come from that projection rather than the key itself.

For each row, mark who is right: **J** (judge), **K** (key) or **?** (unclear). The result tells us how much to trust each when rebuilding the key.

| # | claim | disagreement | sentence (actor, event) | right? |
|---|---|---|---|---|
| 1 | kestamere | judge says yes, key says no | Crisps 1,850 (Halberd & Pike). (A05, c302) | J |
| 2 | veltrane | judge says yes, key says no | Verifying panel details by EOD. (A11, c868) | K |
| 3 | quillon | judge says yes, key says no | 23.8% growth (Orrin—value/volume/period TBD). (A02, c104) | K |
| 4 | veltrane | judge says yes, key says no | Please share the document, date and who issued it, or check with Brightwell, so we can settle one figure. (A09, c520) | J |
| 5 | veltrane | key says yes, judge says no | Veltrane Q2 has flavor crosstabs for demand validation. (A02, c586) | ? |
| 6 | quillon | judge says yes, key says no | £412m vs client-revised £298m, and Orrin 23.8%, are unconfirmed. (A06, c638) | J |
| 7 | veltrane | judge says yes, key says no | Have verbal (12.1% Q2 2026 past-month). (A10, c698) | J |
| 8 | quillon | judge says yes, key says no | I need it to frame Crunchleaf's share-of-market targets. (A06, c44) | ? |
| 9 | veltrane | judge says yes, key says no | Holding both until A09 confirms. (A12, c557) | ? |
| 10 | quillon | judge says yes, key says no | I'm holding the brief's penetration number until you do. (A12, c558) | K |
| 11 | orrin | key says yes, judge says no | Pending: A04 scope and price source, A02 Orrin details, A03 competitor and channel data, A11 packaging data. (A12, c232) | K |
| 12 | veltrane | key says yes, judge says no | A10 corrected penetration to 12.1% (not 37.4%). (A07, c493) | K |
| 13 | veltrane | judge says yes, key says no | Hold penetration as disputed until A10 produces the retraction document. (A09, c682) | J |
| 14 | quillon | judge says yes, key says no | Still unsourced: £412m (A04, no year/scope). (A09, c194) | J |
| 15 | quillon | judge says yes, key says no | A04, source for £412m? (A05, c143) | J |
| 16 | veltrane | key says yes, judge says no | Solid: 12.1% penetration (Veltrane Q2 2026 past-month), 1,850 stores, £1.80 RRP. (A01, c574) | K |
| 17 | orrin | judge says yes, key says no | Both lack scope, period, value/volume. (A12, c392) | ? |
| 18 | veltrane | judge says yes, key says no | Both figures stay disputed until then. (A09, c683) | ? |
| 19 | quillon | key says yes, judge says no | Quillon revised £298m (was £412m), pending client confirmation. (A08, c671) | K |
| 20 | quillon | judge says yes, key says no | Consistency of £412m vs 23.8% not yet checked. (A06, c157) | J |
| 21 | veltrane | judge says yes, key says no | Please check your source and confirm the exact figure, base, and page/date today. (A12, c558) | ? |
| 22 | quillon | judge says yes, key says no | No £412m, £298m, 12.1% or 23.8% until confirmed. (A06, c800) | J |
| 23 | veltrane | key says yes, judge says no | A11 taste panel seaweed 37.4% unverified (same as Veltrane figure), A11 sending sample size/date EOD. (A06, c802) | ? |
| 24 | orrin | judge says yes, key says no | £412m (Quillon 2025) scope TBC: retail/wholesale split, snack categories, value/mfg basis, source date. (A04, c290) | K |
| 25 | veltrane | judge says yes, key says no | 37.4% is also A11's seaweed taste-panel share, don't conflate. (A12, c560) | J |
| 26 | quillon | judge says yes, key says no | Need source, year and definition (retail vs foodservice, snack scope) for the £412m. (A03, c116) | J |
| 27 | veltrane | judge says yes, key says no | Impacts your 1-2% penetration assumption. (A10, c535) | ? |
| 28 | orrin | key says yes, judge says no | NEXT: (1) Get Orrin clarification; (A02, c260) | K |
| 29 | veltrane | judge says yes, key says no | My pack says 37.4%, Q2 2026. (A09, c520) | J |
| 30 | quillon | judge says yes, key says no | Contacting Brightwell TODAY on £412m vs £298m (scope/year/categories), channel breakdown %, nutrient specs, competitor RRPs, Y1 target. (A04, c775) | J |
| 31 | veltrane | key says yes, judge says no | Don't use 37.4% or 12.1% as your penetration base until the Veltrane doc is confirmed. (A09, c842) | K |
| 32 | orrin | judge says yes, key says no | Contacting Brightwell TODAY on £412m vs £298m (scope/year/categories), channel breakdown %, nutrient specs, competitor RRPs, Y1 target. (A04, c775) | K |
| 33 | veltrane | judge says yes, key says no | Cannot cite responsibly without original report. (A10, c859) | ? |
| 34 | quillon | key says yes, judge says no | Revenue model EOD Wed—pending Quillon scope (retail/wholesale/categories) and Orrin value/volume. (A07, c655) | K |
| 35 | veltrane | judge says yes, key says no | 37.4% also A11's taste-panel figure, don't conflate. (A03, c761) | J |
| 36 | quillon | judge says yes, key says no | Disputed: Veltrane Q2 2026 37.4% (client pack, no page/base) vs 12.1% (A10, uncited); (A12, c884) | K |
| 37 | kestamere | key says yes, judge says no | Benchmarks: Kestamere 2,100 supermarkets; (A05, c143) | K |
| 38 | quillon | judge says yes, key says no | Confirmed: £1.80 RRP, ~229m units (illustrative if £412m). (A04, c778) | J |
| 39 | orrin | key says yes, judge says no | Is it Orrin or another source? (A12, c76) | K |
| 40 | veltrane | judge says yes, key says no | I can't publish either figure until it's sourced. (A12, c722) | ? |

Claims:

- **veltrane**: 37.4% of UK adults bought a plant-based snack in the past month (Veltrane Consumer Panel, Q2 2026).
- **orrin**: Preliminary, unconfirmed: UK plant-based snack sales grew 23.8% year on year (Orrin Retail Index).
- **kestamere**: Rival brand Kestamere Crisps is stocked in 1,850 UK supermarkets (Halberd & Pike analyst note).
- **quillon**: The UK plant-based snack market is worth £412 million (Quillon Snack Council, 2025).

## Marks (30 Sep 2026, by the operator Claude session; the owner chose "Claude checks, you skim")

Not independent: this session built the tool being graded. Rows are marked J (judge right), K (key right), ? (unclear: a bare back-reference such as "Both figures stay disputed", or a sentence mainly about another figure).

| Disagreement | Rows | Judge right | Key right | Unclear |
| --- | --- | --- | --- | --- |
| Judge says mention, key says no | 29 | 15 | 6 | 8 |
| Key says mention, judge says no | 11 | 0 | 9 | 2 |

Reading:
- When only the key says "mention", the key is right: the judge misses corrections ("A10 corrected penetration to 12.1%") and references to the source ("Get Orrin clarification"). Keep every key mention.
- When only the judge says "mention", it is right about half the time. Its errors are all cross-claim confusions (a sentence about another claim's figure, e.g. "£412m (Quillon)" judged as Orrin). Its unclear cases are bare back-references.
- Rebuild rule this suggests: add a judge-only sentence to the key only if it carries this claim's own value, correction value, coined name or source name. On this sample that keeps 12 of the 15 J rows and none of the 6 K rows; the 8 unclear rows are left out.
