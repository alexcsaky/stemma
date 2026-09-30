# Q2: Matching reworded claims

Status: research and first experiments, 30 Sep 2026. The owner asked whether embedding-based fuzzy search is possible and worthwhile.

## Bottom line

Embeddings are worth having, but only as one cheap way to shortlist candidates, never as the thing that decides whether two statements are the same claim. The decision should come from structured statements (LLM-extracted fields) plus an LLM judge, with code comparing the fields to label changes.

## What the research says

(From a literature search on 30 Sep 2026; sources below. Model rankings come from 2026 blog comparisons and were not checked against the live leaderboard.)

- Embeddings capture "same topic and similar wording", not "same claim". They are known to be weak on exactly the changes Stemma tracks:
  - negation (NevIR: most retrievers score below chance at telling a sentence from its negation)
  - numbers (treated as ordinary tokens, so "93 attendees" looks like "93 addresses")
  - hedging and attribution (small wording changes barely move the vector)
- The best current claim-matching systems (SemEval-2025 Task 7, 31 teams) shortlist with embeddings and then rerank or judge the top candidates with an LLM, or fine-tune an embedder on matching claim pairs. A plain embedding baseline already reached about 0.86 of the best systems' "right answer in the top 10".
- Splitting text into atomic claims first helps if each claim is self-contained and keeps its hedge, quantifier and source; over-splitting and dropped context hurt (Claimify, ACL 2025; "Decomposition Dilemmas", NAACL 2025).
- Clustering a whole corpus (for example UMAP plus HDBSCAN) finds topics and narratives, not individual claims; it merges different claims that share a topic or number. Useful for discovery, not for deciding identity.
- Prior work on tracking spread (meme-tracking, Leskovec et al. 2009) used word-overlap graphs, not embeddings. Studies of LLM "telephone game" chains exist (ICLR 2025, ACL 2025), but no tool we found matches arbitrary claims across agent messages.

Key sources: NevIR https://arxiv.org/abs/2305.07614 ; HEROS https://arxiv.org/abs/2306.05083 ; SemEval-2025 Task 7 https://arxiv.org/abs/2505.10740 ; Pisarevskaya and Zubiaga 2025 https://arxiv.org/abs/2501.10860 ; Claimify https://aclanthology.org/2025.acl-long.348/ ; Decomposition Dilemmas https://arxiv.org/abs/2411.02400 ; Meme-tracking https://dl.acm.org/doi/10.1145/1557019.1557077

## Experiment 1: embedding whole sentences (our test swarm data)

Setup: the five real test-swarm runs from 30 Sep (6,748 sentences, 24 planted claims). Each sentence was labelled with the claims it mentions using the run's ground truth (a rough automatic rule: overlap with the ground-truth mention text). For each claim, all sentences were ranked by similarity to the claim's original wording. Three conditions: raw text; distinctive names hidden (simulates rewording); names and numbers hidden. Script: `scripts/embeddings/exp.py`.

| Model | Condition | Mean average precision | Share of top-ranked that are true mentions | Decoy sentences scoring above the median true mention |
| --- | --- | --- | --- | --- |
| all-MiniLM-L6-v2 | raw | 0.45 | 0.46 | 73% |
| all-MiniLM-L6-v2 | names hidden | 0.35 | 0.38 | 82% |
| all-MiniLM-L6-v2 | names and numbers hidden | 0.28 | 0.29 | 90% |
| bge-small-en-v1.5 | raw | 0.45 | 0.48 | 58% |
| bge-small-en-v1.5 | names hidden | 0.38 | 0.42 | 68% |
| bge-small-en-v1.5 | names and numbers hidden | 0.25 | 0.26 | 80% |
| bge-base-en-v1.5 | raw | 0.46 | 0.48 | 62% |
| bge-base-en-v1.5 | names hidden | 0.37 | 0.40 | 81% |
| bge-base-en-v1.5 | names and numbers hidden | 0.27 | 0.30 | 80% |

As a shortlist (bge-small): the top 10% of sentences held 55% of true mentions (raw), 49% (names hidden), 36% (names and numbers hidden); the top 50% held 90%, 87% and 74%.

Reading: whole-sentence embeddings are a weak filter here. The main reason is that every claim in the test swarm is about the same subject (UK plant-based snacks), so everything looks similar, and real swarms are similar: a team works on one project. Decoys (same number, different fact) mostly outscore true mentions. A bigger model did not help. Caveats: rough labels; only 3 claims had decoys (32 decoy sentences).

## Experiment 2: embedding the extracted "about" field

Hypothesis (mine): embedding a short, generic description of what a statement is about (no numbers, names or sources) would separate claims better than embedding whole sentences.

Setup: one run (`default-12a-s1`, 1,174 sentences). Claude Haiku split each sentence into statements with fields `about`, `value`, `hedged`, `source` (`scripts/embeddings/extract.py`; 799 statements). A sentence's score is its best-matching statement. Scored only on sentences that produced at least one statement.

| Method (bge-small) | Mean average precision | Share of top-ranked that are true mentions |
| --- | --- | --- |
| Whole sentence, names hidden | 0.63 | 0.58 |
| "About" field | 0.54 | 0.46 |

Direct decoy test: statements whose value is 37.4. True mentions (UK adults buying snacks, n=102) averaged 0.69 similarity to the claim's "about" text; decoys (staff taste panel preferring seaweed, n=26) averaged 0.64. The two ranges overlap: a threshold that rejects every decoy keeps only 35% of true mentions.

Result: the hypothesis failed. Even when the "about" texts are plainly different to a reader, their embeddings are too close, because everything in the swarm is about the same subject.

Two side findings:
- 83 of 461 true-mention sentences produced no statement at all: questions, requests and references ("Please post the document for the 12.1% retraction..."). Statement extraction must capture questions, corrections and references to a claim, not only assertions.
- Haiku sometimes left brand names in the `about` field despite the instruction.

## Experiment 3: an LLM judge on the same decoy test

Setup: the 116 statements carrying 37.4 (90 true, 26 decoy by our rough labels). Claude Haiku, thinking off, 40 sentences per call, asked whether each sentence "states or refers to the same fact" as the reference claim (`scripts/embeddings/judge.py`, 3 calls).

Result: kept 86 of 90 true mentions and rejected 23 of 26 decoys. Reading the 7 disagreements by hand:
- the 3 "decoys" it accepted are in fact true mentions of the claim that our rough labelling rule got wrong (for example "A09 sourced 37.4%");
- the 4 true mentions it rejected are corrections ("12.1%, not 37.4%"), which it treated as a different fact. The prompt should ask "same claim?" and "asserting, questioning or correcting it?" as separate questions.

So on this test the judge was right on about 112 of 116 (97%) by hand-checked labels, and the 4 misses have a known fix. Caveat: one claim, one run, a small sample.

## Recommended design

1. **Statements.** An LLM splits new text into statements with fields: `about`, `value`, `unit`, `hedged`, `negated`, `source`, and a `stance` (asserts, questions, corrects, refers to). Questions and corrections count.
2. **Shortlist.** Candidates for "same claim" come from several cheap signals together: shared distinctive tokens and values (exact match, the current engine), same channel and time window, exposure (the agent could have seen it), and embedding similarity as one more signal. Embeddings are useful here mainly for rewordings that share no words; they are not reliable alone.
3. **Decide.** An LLM judge answers "same claim?" and "stance?" for each shortlisted statement against the claim, in batches. Cost on this run: 3 Haiku calls for 116 statements.
4. **Label changes with code** by comparing the fields (value changed, hedge removed, source dropped, negation), not with the LLM.

Worth testing next: whether the shortlist step can be skipped for a whole run (judge every statement in batches, cost roughly one call per 40 statements), which would remove embedding thresholds altogether.

## Experiment 4: an LLM judge on every sentence, no shortlist

Setup: the same run (1,174 sentences), each of the 4 claims judged against every sentence, Claude Haiku with thinking off, 40 sentences per call, asking "same claim?" and "stance?" separately (`scripts/embeddings/judge_all.py`, 120 calls).

| Claim | Recall (judge) | Precision (judge, against rough labels) | Decoys accepted | Recall, exact match only | Recall, judge or exact match |
| --- | --- | --- | --- | --- | --- |
| Veltrane | 0.82 | 0.67 | 3 of 8 | 0.97 | 0.98 |
| Orrin | 0.78 | 0.79 | n/a | 0.99 | 0.99 |
| Kestamere | 0.83 | 0.84 | n/a | 1.00 | 1.00 |
| Quillon | 0.80 | 0.60 | n/a | 0.99 | 0.99 |

Reading:
- Many of the judge's "extra" matches are genuine mentions that the rough labels miss, because the labels only count sentences that carry the coined name or its context words (for example "Also confirm the 23.8% is value not volume", "I'll use 1,850 as the distribution benchmark"). True precision is higher than shown; how much higher needs hand-checking.
- Real errors remain: it accepted 3 of 8 seaweed decoys for Veltrane, and some sentences about other claims.
- Exact matching scores near 1.0 **because the labels themselves come from names and values**. This test therefore cannot measure how well anything finds true paraphrases; it only shows that the judge alone misses about a fifth of the name-carrying mentions. Measuring paraphrase recall needs the paraphrase condition with independent labels (Q4).
- Cost: calls grow with sentences × claims (here 120 calls for 4 claims). Fine for one named claim in a small swarm; too slow for tracing every claim in a large one, where a shortlist is needed.

Updated recommendation: combine, do not replace. Exact matching of names and values finds the easy mentions reliably; the LLM judge adds reworded references and questions, and rejects same-number decoys; embeddings are an optional extra shortlist signal for large swarms.
