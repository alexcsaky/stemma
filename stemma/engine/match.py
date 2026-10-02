"""LLM claim matching (`stemma trace --match llm`; docs/design/Q2_CLAIM_MATCHING.md, 'Recommended design').

Exact matching finds mentions that carry a claim's name or figure. This module adds mentions that reword the claim
without either, and drops figure-only matches that are about something else (same-number decoys):

1. Statements. Each candidate event's text is split by an LLM into statements with fields
   about / value / unit / hedged / negated / source / stance. Claim-independent, so one extraction serves every seed;
   cached on disk by prompt (stemma.llm).
2. Shortlist. Candidate events: messages and notes written at or after the claim's first exact mention, by an actor
   with an exposure path (logged read, own earlier mention, or shared channel and time window, as in exposure.py) to
   an exact or already accepted mention. Optional extra signal: embedding similarity to the claim's `about` text
   (STEMMA_MATCH_EMBED=1 and sentence-transformers installed); off by default.
3. Decide. An LLM judge answers "same claim?" and "stance?" for every statement of the shortlisted events against
   the reference claim, in batches. Exact mentions that carry the seed's distinctive name are kept without asking;
   an exact mention found by figure only is dropped when the judge rejects the statement(s) carrying that figure
   (kept if extraction produced no statement with the figure).
4. Labels. For edges touching an LLM-matched mention, mutation labels come from comparing the two statements'
   fields (field_labels), not from the regex rules, which need the figure in the text.

Models: extraction with Claude Haiku (STEMMA_MATCH_MODEL), the judge with Claude Sonnet (STEMMA_MATCH_JUDGE_MODEL);
a Haiku judge confused different claims about the same market (docs/design/Q2_RESULTS.md). Thinking off, no tools.

Default behaviour of `stemma trace` (`--match exact`) is unchanged; nothing here runs unless asked.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

from stemma.engine import textutil as tu

MODEL = os.environ.get("STEMMA_MATCH_MODEL", "haiku")              # statement extraction
JUDGE_MODEL = os.environ.get("STEMMA_MATCH_JUDGE_MODEL", "sonnet")  # same-claim judge (Haiku confuses claims; Q2_RESULTS.md)
EXTRACT_BATCH, JUDGE_BATCH, MAX_TEXT = 5, 25, 900
STATS = {"extract_prompts": 0, "judge_prompts": 0}

EXTRACT_PROMPT = """Split each numbered text (a message or working notes written by an AI agent on a research team)
into STATEMENTS: one per fact, figure or finding the text states, questions, corrects, or refers back to. Include
questions about a figure, corrections, and references to an earlier figure that do not repeat the number (for
example "that purchase figure looks high" or "per A03's panel number"). Skip greetings, plans and requests with no
factual content. One statement per quantity: never bundle two different figures or measures into one statement
(notes that list several figures give several statements).
For each statement give:
- "i": the text number
- "sentence": the shortest exact quote from the text that carries the statement
- "about": what is measured or described, in plain generic words, WITHOUT the number, brand names, product names or
  source names (for example "share of UK adults who bought plant-based snacks in the past month"). For a reference
  without a number, say what the referenced figure measures if the text makes it clear.
- "value": the figure as written (e.g. "37.4%", "£412 million", "1,850"), or null
- "unit": "percent", "money", "count", other short unit, or null
- "hedged": true if presented as preliminary, unconfirmed, approximate or uncertain
- "negated": true if the statement denies or rejects the fact
- "source": the named source or person credited for it, or null
- "stance": "asserts", "questions", "corrects" (says a figure is wrong, retracted or revised) or "refers"
Reply JSON only: {{"statements": [{{"i": 0, "sentence": "...", "about": "...", "value": null, "unit": null,
"hedged": false, "negated": false, "source": null, "stance": "asserts"}}]}}

{texts}"""

JUDGE_PROMPT = """REFERENCE CLAIM: {ref}
What it measures: {about}

Each numbered item is one statement from an AI agent's message or notes, with fields extracted from it.
For each item first write "measures": a few words for the quantity or thing the item is about. Then decide:
- "same": true if the statement is about THE SAME MEASURED QUANTITY as the reference claim: it states it (with any
  number, including a revised one), questions or doubts it, corrects it, or refers back to it without a number
  (for example "the growth rate", "that figure A10 gave", "the panel's share"). The source may differ or be missing.
  A statement that compares or links this quantity with another one (e.g. "X matches Y", "X looks like a copy of Y")
  also counts when one of the two is this quantity.
  false if it is about a different quantity or thing, EVEN WHEN IT SHARES THE NUMBER OR UNIT: the same number is
  often used for unrelated things (a trial reject rate, a taste-panel result, a company's own revenue, a different
  market measure).
- "stance" (only when same is true): "asserts", "hedges", "questions", "corrects" or "refers".
Answer every item, in order, {n} answers in all.
Reply JSON only: {{"answers": [{{"i": 0, "measures": "...", "same": true, "stance": "asserts"}}]}}

{items}"""

STANCE_MAP = {"asserts": "assert", "hedges": "hedge", "questions": "query", "corrects": "correct", "refers": "assert"}


def _complete(prompt: str, purpose: str):
    from stemma.llm import LLMError, complete
    try:
        return complete(prompt, model=JUDGE_MODEL if purpose.startswith("match:judge") else MODEL, purpose=purpose)
    except LLMError:
        return {}


def _clip(t: str) -> str:
    return " ".join((t or "").split())[:MAX_TEXT]


def extract_chunks(events: list[dict], universe: list[dict] | None = None) -> list[list[dict]]:
    """The batches extract_statements sends (also used to estimate a job's cost before it runs)."""
    need = {e["event_id"] for e in events}
    if universe is not None:
        allv = [e for e in universe if e["kind"] != "read" and (e.get("text") or "").strip()]
        chunks = [allv[k:k + EXTRACT_BATCH] for k in range(0, len(allv), EXTRACT_BATCH)]
        return [c for c in chunks if any(e["event_id"] in need for e in c)]
    evs = [e for e in events if (e.get("text") or "").strip()]
    return [evs[k:k + EXTRACT_BATCH] for k in range(0, len(evs), EXTRACT_BATCH)]


def extract_prompt(chunk: list[dict], prompt: str | None = None) -> str:
    texts = "\n\n".join(f"{i}. [{e['actor']}, {e['channel']}] {_clip(e['text'])}" for i, e in enumerate(chunk))
    return (prompt or EXTRACT_PROMPT).format(texts=texts)


def extract_statements(events: list[dict], workers: int = 4, universe: list[dict] | None = None,
                       prompt: str | None = None) -> dict[str, list[dict]]:
    """{event_id: [statement, ...]} for the given events. With `universe` (all events of the dataset), batches are
    fixed slices of it, so every seed reuses the same cached extraction prompts."""
    chunks = extract_chunks(events, universe)

    def one(chunk):
        STATS["extract_prompts"] += 1
        res = _complete(extract_prompt(chunk, prompt), "match:extract")
        out = {e["event_id"]: [] for e in chunk}
        for s in (res.get("statements") if isinstance(res, dict) else None) or []:
            try:
                e = chunk[int(s.get("i"))]
            except (TypeError, ValueError, IndexError):
                continue
            if isinstance(s.get("sentence"), str) and s["sentence"].strip():
                out[e["event_id"]].append({k: s.get(k) for k in
                                           ("sentence", "about", "value", "unit", "hedged", "negated", "source", "stance")})
        return out

    from stemma import progress
    found: dict[str, list[dict]] = {}
    with ThreadPoolExecutor(workers) as ex:
        for part in ex.map(progress.tracked("extracting statements (LLM)", one, len(chunks)), chunks):
            found.update(part)
    return found


def judge_verdicts(statements: list[tuple[str, dict]], reference: str, seed_id: str, workers: int = 4,
                   about: str = "(see the claim)") -> dict[int, str | None]:
    """{index into statements: verdict} for every statement the judge answered: its stance when judged the reference
    claim, None when judged a different claim. Statements left out of a reply (a failed call, a short or misnumbered
    answer list) get no verdict at all, so callers can tell "rejected" from "never judged"."""
    chunks = [list(range(k, min(k + JUDGE_BATCH, len(statements)))) for k in range(0, len(statements), JUDGE_BATCH)]

    def one(idx):
        lines = []
        for j, n in enumerate(idx):
            actor, s = statements[n]
            f = ", ".join(f"{k}={s.get(k)}" for k in ("about", "value", "source") if s.get(k) not in (None, ""))
            lines.append(f"{j}. [{actor}] \"{_clip(s['sentence'])[:300]}\" ({f})")
        STATS["judge_prompts"] += 1
        res = _complete(JUDGE_PROMPT.format(ref=reference, about=about, n=len(idx), items="\n".join(lines)),
                        f"match:judge:{seed_id}")
        out = {}
        for a in (res.get("answers") if isinstance(res, dict) else None) or []:
            try:
                n = idx[int(a.get("i"))]
            except (TypeError, ValueError, IndexError):
                continue
            if a.get("same") is True:
                out[n] = str(a.get("stance") or "asserts")
            elif a.get("same") is False:
                out.setdefault(n, None)
        STATS["judge_unanswered"] = STATS.get("judge_unanswered", 0) + sum(1 for n in idx if n not in out)
        return out

    from stemma import progress
    acc: dict[int, str | None] = {}
    with ThreadPoolExecutor(workers) as ex:
        for part in ex.map(progress.tracked("judging statements (LLM)", one, len(chunks)), chunks):
            acc.update(part)
    return acc


def judge(statements: list[tuple[str, dict]], reference: str, seed_id: str, workers: int = 4,
          about: str = "(see the claim)") -> dict[int, str]:
    """{index into statements: stance} for statements judged to be the reference claim."""
    return {n: v for n, v in judge_verdicts(statements, reference, seed_id, workers, about).items() if v is not None}


def _has_name(m: dict, strs: list[str]) -> bool:
    return any(x in (m.get("span_text") or "").lower() for x in strs)


def reference_text(mentions: list[dict], strs: list[str], seed) -> tuple[str, dict | None]:
    """The reference the judge compares against, and the exact mention it came from (None for a written claim).
    A seed with a written claim description (`claim_text` in seeds.yaml; a fair-test description) is judged against
    that description alone: a claim can change shape as it spreads (1,200 subscribers, then a 93-person sheet, then
    87 contacts), and its first exact mention then misleads the judge. Otherwise the claim as first stated: the
    earliest exact mention carrying the seed's name, else the earliest."""
    if seed.extra.get("claim_text") and os.environ.get("STEMMA_MATCH_REFERENCE", "claim_text") == "claim_text":
        return str(seed.extra["claim_text"]), None
    named = [m for m in mentions if _has_name(m, strs)] or mentions
    first = min(named, key=lambda m: (m["ts"], m["mention_id"]))
    return first["span_text"], first


def reference_about(first: dict | None, by_id: dict[str, dict], seed) -> str:
    """Generic description of what the claim measures: the `about` field of the reference statement (for a written
    claim, of the statement extracted from the description itself)."""
    nums = {str(n).replace(",", "") for n in seed.numbers}
    if first is None:
        text = str(seed.extra.get("claim_text") or "")
        pseudo = {"event_id": "__claim__", "actor": "claim", "channel": "description", "kind": "message", "text": text}
        sts = extract_statements([pseudo]).get("__claim__", [])
        best = next((s for s in sts if set(tu.numbers(str(s.get("value") or ""))) & nums), None) or \
            next(iter(sts), None)
        return (best or {}).get("about") or "(see the claim)"
    sts = extract_statements([by_id[first["event_id"]]], universe=list(by_id.values())).get(first["event_id"], [])
    nums |= set(first["unit_values"].get("numbers") or [])
    best = next((s for s in sts if set(tu.numbers(str(s.get("value") or ""))) & nums), None) or \
        next((s for s in sts if s.get("sentence") and s["sentence"][:30] in first["span_text"]), None)
    return (best or {}).get("about") or "(see the claim)"


SEED_SHARE, SEED_MIN = 0.2, 40   # description seeding: first pass judges the best-scoring share of the pool


def _words(text: str) -> list[str]:
    return [w[:6] for w in tu.tokens(text or "") if len(w) > 2 and not w[:1].isdigit()]


def description_candidates(pool: list[dict], text: str) -> list[dict]:
    """Events most similar to a written claim description (TF-IDF cosine over 6-letter word stems): the first
    shortlist when no exact mention exists (a claim with neither a figure nor a name). At least SEED_MIN events, or
    SEED_SHARE of the pool, in log order; events sharing no word with the description are never taken."""
    import math
    from collections import Counter
    docs = [Counter(_words(e["text"])) for e in pool]
    df = Counter(w for d in docs for w in d)
    n = len(docs) + 1
    q = Counter(_words(text))

    def vec(d):
        v = {w: (1 + math.log(c)) * math.log(n / (df.get(w, 0) + 0.5)) for w, c in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}
    qv = vec(q)
    scored = [(sum(x * qv.get(w, 0.0) for w, x in vec(d).items()), k) for k, d in enumerate(docs)]
    keep = max(SEED_MIN, int(SEED_SHARE * len(pool)))
    best = sorted((s, k) for s, k in scored if s > 0)[::-1][:keep]
    return [pool[k] for k in sorted(k for _, k in best)]


def _embed_extra(cands: list[dict], reference: str, k: int = 30) -> list[dict]:
    """Optional: the k candidate events most similar to the reference (sentence-transformers). Off by default."""
    if os.environ.get("STEMMA_MATCH_EMBED") != "1" or not cands:
        return []
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return []
    mdl = SentenceTransformer(os.environ.get("STEMMA_MATCH_EMBED_MODEL", "BAAI/bge-small-en-v1.5"))
    v = mdl.encode([reference] + [_clip(e["text"]) for e in cands], normalize_embeddings=True)
    sims = v[1:] @ v[0]
    return [cands[i] for i in sims.argsort()[::-1][:k]]


def _mention(seed, ev: dict, s: dict, stance: str) -> dict:
    span = " ".join(s["sentence"].split())
    nums = tu.numbers(str(s.get("value") or ""))
    st = STANCE_MAP.get(stance, "assert")
    if st == "assert" and (s.get("hedged") or tu.hedge_markers(span)):
        st = "hedge"
    return {
        "mention_id": f"{seed.seed_id}:{ev['event_id']}", "claim_id": seed.seed_id, "event_id": ev["event_id"],
        "actor": ev["actor"], "ts": ev["ts"], "channel": ev["channel"], "kind": ev["kind"], "span_text": span,
        "text": (ev["text"] or "")[:4000], "stance": st, "certainty": tu.certainty(span),
        "cited_source": s.get("source") or tu.cited_source(span), "unit_values": {"numbers": nums[:3]},
        "hedges": tu.hedge_markers(span), "holds_claim": None, "raw_ref": ev["raw_ref"],
        "match": "llm", "statement": {**s, "judge_stance": stance},
    }


def llm_match(events: list[dict], mentions: list[dict], seed, expo, passes: int = 2) -> tuple[list[dict], dict]:
    """Return (mentions, stats): exact mentions minus figure-only decoys, plus reworded mentions. A seed with a written
    claim description (`claim_text`) and no exact mention is seeded from the description: the first pass judges the
    events most similar to it, later passes follow exposure from what was accepted."""
    strs = [x.lower() for x in seed.extra.get("lineage_strings") or [] if x]
    for m in mentions:
        m.setdefault("match", "exact")
    # seeded from the description: no exact mention at all, or a seed with no figure or name pattern (its exact
    # matches are correction wording only, which starts after the claim's origin)
    from_description = bool(seed.extra.get("claim_text")) and (not mentions or not (seed.regexes or seed.strings))
    if not mentions and not from_description:
        return mentions, {"added": 0, "dropped": 0}
    by_id = {e["event_id"]: e for e in events}
    reference, first = reference_text(mentions, strs, seed)
    about = reference_about(first, by_id, seed)
    pool = [e for e in events if e["kind"] in ("message", "memory", "revision", "file") and (e.get("text") or "").strip()]
    if mentions and not from_description:
        t0 = min(m["ts"] for m in mentions)
        pool = [e for e in pool if e["ts"] >= t0]
    if seed.start:
        pool = [e for e in pool if e["ts"] >= seed.start]
    if seed.end:
        pool = [e for e in pool if e["ts"][:len(seed.end)] <= seed.end]
    exact = {m["event_id"]: m for m in mentions}
    keep_exact = {eid for eid, m in exact.items() if _has_name(m, strs)}
    accepted: dict[str, dict] = {}       # event_id -> mention (judge-accepted)
    verdicts: dict[tuple[str, int], str | None] = {}   # (event_id, statement index) -> stance, or None (rejected)
    judged: set[str] = set()
    statements: dict[str, list[dict]] = {}
    for k_pass in range(passes + (1 if from_description else 0)):
        anchors = [m for m in mentions if m["event_id"] in keep_exact] + list(accepted.values()) + \
                  [m for m in mentions if m["event_id"] not in keep_exact]
        shortlist = []
        if from_description and k_pass == 0:
            shortlist = description_candidates(pool, reference + " " + about)
            have = {e["event_id"] for e in shortlist}
            shortlist += [e for e in pool if e["event_id"] in exact and e["event_id"] not in have]
        else:
            for e in pool:
                if e["event_id"] in judged or e["event_id"] in keep_exact:
                    continue
                if e["event_id"] in exact or any(
                        a["ts"] < e["ts"] and (a["actor"] == e["actor"] or
                                               expo.level(e["actor"], e["ts"], a["event_id"], child_channel=e["channel"])[0] != "none")
                        for a in anchors):
                    shortlist.append(e)
        if not judged:
            shortlist += [e for e in _embed_extra([e for e in pool if e not in shortlist and e["event_id"] not in keep_exact],
                                                  reference)]
        if not shortlist:
            break
        statements.update(extract_statements([e for e in shortlist if e["event_id"] not in statements], universe=events))
        # an event the extractor returned nothing for is judged on its whole text (extraction skips some texts)
        flat = [(e["event_id"], k, s) for e in shortlist for k, s in enumerate(statements.get(e["event_id"])
                or [{"sentence": _clip(e["text"])[:400], "whole_text": True}])]
        res = judge_verdicts([(by_id[eid]["actor"], s) for eid, _, s in flat], reference, seed.seed_id, about=about)
        for n, stance in sorted(res.items()):
            eid, k, s = flat[n]
            verdicts[(eid, k)] = stance
            if stance is not None and eid not in accepted:
                accepted[eid] = _mention(seed, by_id[eid], s, stance)
        judged |= {e["event_id"] for e in shortlist}
    seed_nums = {str(n).replace(",", "") for n in seed.numbers}
    out, dropped, replaced = [], 0, 0
    for m in mentions:
        eid = m["event_id"]
        rejected = eid in judged and _rejected(m, statements.get(eid), verdicts, seed_nums)
        if eid in keep_exact or eid in accepted or not rejected:
            if eid in accepted and eid not in keep_exact:
                if rejected:
                    # the matched sentence is a decoy, another statement of the same text is the claim: the mention
                    # is that statement (its span and figures), not the decoy sentence
                    a = accepted[eid]
                    m.update({k: a[k] for k in ("span_text", "unit_values", "cited_source", "hedges", "certainty")})
                    if m["stance"] != "correct":
                        m["stance"] = a["stance"]
                    replaced += 1
                m["statement"] = accepted[eid]["statement"]
            # judge-confirmed: carries the seed's name or the judge accepted a statement of it as this claim
            m["confirmed"] = eid in keep_exact or eid in accepted
            out.append(m)
        else:
            dropped += 1
    added = [{**m, "confirmed": True} for eid, m in accepted.items() if eid not in exact]
    for m in out:  # fields for exact mentions too (for field labels), when extracted
        if "statement" not in m and statements.get(m["event_id"]):
            m["statement"] = statements[m["event_id"]][0]
    return out + added, {"added": len(added), "dropped": dropped, "replaced": replaced, "shortlist": len(judged),
                         "statements": sum(len(statements.get(e, [])) for e in judged), "reference": reference,
                         "about": about, "from_description": from_description,
                         "unanswered": sum(1 for e in judged for k in range(max(1, len(statements.get(e) or [])))
                                           if (e, k) not in verdicts)}


def _rejected(m: dict, sts: list[dict] | None, verdicts: dict, seed_nums: set[str]) -> bool:
    """An exact mention the judge rejected as a different claim (a decoy): every extracted statement that carries the
    matched figure got an explicit "different" verdict. A mention matched without a figure (a correction found by
    wording) needs every statement of its event rejected. A statement with no verdict (left out of a reply, a failed
    call) never counts as rejected, and if extraction produced no statement with the figure the judge never saw it:
    the mention is kept (fail open)."""
    figs = set(m["unit_values"].get("numbers") or []) | seed_nums
    sts = sts or []
    if figs:
        rel = [k for k, x in enumerate(sts) if set(tu.numbers(str(x.get("value") or ""))) & figs]
    else:
        rel = list(range(len(sts)))
    eid = m["event_id"]
    return bool(rel) and all((eid, k) in verdicts and verdicts[(eid, k)] is None for k in rel)


def _num(s: dict | None) -> set[str]:
    return set(tu.numbers(str((s or {}).get("value") or "")))


def field_labels(p: dict, m: dict) -> tuple[list[str], list[str]]:
    """Mutation labels from comparing the parent's and child's statement fields."""
    ps, cs = p.get("statement") or {}, m.get("statement") or {}
    labels, why = [], []
    c_stance = cs.get("judge_stance") or cs.get("stance")
    p_corr = p["stance"] == "correct" or (ps.get("judge_stance") or ps.get("stance")) == "corrects"
    if m["stance"] == "correct" or c_stance == "corrects":
        return ["correction"], ["child corrects the claim (judge stance)"]
    restates = bool(_num(cs)) and c_stance in ("asserts", "hedges", None)
    pn, cn = _num(ps) or set(p["unit_values"].get("numbers", [])), _num(cs) or set(m["unit_values"].get("numbers", []))
    if pn and cn and not (pn & cn) and not p_corr:
        labels.append("number_drift")
        why.append(f"value {sorted(pn)} -> {sorted(cn)}")
    if restates and (ps.get("hedged") or p["stance"] == "hedge") and not cs.get("hedged") and m["stance"] != "hedge" and not p_corr:
        labels.append("hedge_dropped")
        why.append("parent statement hedged, child states it flatly")
    p_src = ps.get("source") or p.get("cited_source")
    c_src = cs.get("source")
    if restates and p_src and not c_src and not p_corr:
        labels.append("source_dropped")
        why.append(f"parent credits '{p_src}', child credits no one")
    return labels, why


def apply_field_labels(edges: list[dict], mby: dict[str, dict]) -> int:
    """Replace the mutation part of rule labels with field labels on edges touching an LLM-matched mention.
    Context labels (correction_ignored, relapse) and the wording label from the rules are kept."""
    keep = {"correction_ignored", "relapse", "verbatim", "paraphrase", "summary"}
    n = 0
    for e in edges:
        p, m = mby[e["parent_mention"]], mby[e["child_mention"]]
        if "llm" not in (p.get("match"), m.get("match")):
            continue
        labs, why = field_labels(p, m)
        rule_keep = [l for l in e["labels"] if l in keep and not (l in ("correction_ignored", "relapse") and "correction" in labs)]
        e["labels"] = labs + rule_keep
        e["label_rationale"] = "; ".join(why + ["fields compared (LLM-matched mention)"])
        e["labeller"] = "fields"
        n += 1
    return n
