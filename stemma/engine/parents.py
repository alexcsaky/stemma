"""Parent inference: for each mention, pick the most likely earlier mention it came from.

Candidates are earlier mentions of the same claim that the actor was exposed to (see exposure.py).
Grades (brief section 4):
  A  logged read, explicit in-text citation, or the actor's own earlier statement/memory
  B  verbatim reuse (long shared token run or high overlap) plus inferred exposure
  C  timing plus shared channel (inferred exposure, no verbatim reuse)
  D  verbatim reuse but no known exposure path
Mentions with no candidate are roots (independent origins).
"""
from __future__ import annotations

import math
import os
import re

from stemma.engine import probs
from stemma.engine import textutil as tu
from stemma.engine.exposure import Exposure
from stemma.schema import parse_ts

GRADE_WEIGHT = {"A": 1.0, "B": 0.7, "C": 0.4, "D": 0.1}
VERBATIM_RUN = 8
CTX_MIN = 0.15  # lineage gate threshold (see infer_parents)
IDENTITY_CTX = 0.1  # edges whose figure contexts overlap less than this get an LLM same-claim check


STOP = set("the a an of to in on for and or is are was were be by with at as from that this it its our we you i "
           "per vs via about than more less has have had not no".split())


CLAUSE = re.compile(r"[,;()\[\]|\n\u2014\u2013]| - |: ")


def number_context(span: str, numbers: list[str]) -> set[str]:
    """Content words of the clause(s) holding each claim figure: what the figure is said to measure."""
    nums = {n.replace(",", "") for n in numbers}
    out = set()
    for cl in CLAUSE.split(span or ""):
        toks = tu.tokens(cl)
        if any(t.lstrip("£$€").rstrip("%").replace(",", "") in nums for t in toks):
            out |= {t for t in toks if t not in STOP and not t[:1].isdigit() and not t[:1] in "£$€"}
    if not out:
        out = {t for t in tu.tokens(span) if t not in STOP and not t[:1].isdigit()}
    return out


def _jac(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _cites(m: dict, event: dict) -> set[str]:
    c = set()
    if m.get("cited_source"):
        c.add(m["cited_source"])
    for r in event.get("refs") or []:
        if r.get("type") in ("attribution", "mention") and r.get("target"):
            c.add(r["target"])
    return c


def infer_parents(mentions: list[dict], events_by_id: dict[str, dict], expo: Exposure,
                  prefer_observed: bool | None = None, max_alternatives: int = 10,
                  rank_by_read: bool = True, veto: set[tuple[str, str]] | None = None,
                  claim_strings: list[str] | None = None, collect: list | None = None,
                  marker_w: dict | None = None) -> list[dict]:
    """Return edges; mutates mentions with is_root and cluster. With frozen weights (probs.py), edges and mentions also
    get link probabilities. `collect`, if given, receives every mention's full candidate list (for fitting).
    `marker_w`: marker rarity weights over the whole log (probs.marker_weights), when the caller already has them."""
    if prefer_observed is None:
        prefer_observed = expo.has_reads
    weights = probs.load_weights()
    if marker_w is None:
        marker_w = probs.marker_weights(list(events_by_id.values())) if weights or collect is not None else {}
    ms = sorted(mentions, key=lambda m: (m["ts"], m["mention_id"]))
    edges = []
    cluster: dict[str, str] = {}
    for i, m in enumerate(ms):
        ev = events_by_id.get(m["event_id"], {})
        cited = _cites(m, ev)
        cands = []
        mt = parse_ts(m["ts"])
        for p in ms[:i]:
            if p["ts"] >= m["ts"] or (veto and (m["mention_id"], p["mention_id"]) in veto):
                continue
            if m.get("lineage", "main") != p.get("lineage", "main"):
                continue
            level, why = expo.level(m["actor"], m["ts"], p["event_id"], cited=cited, child_channel=m["channel"])
            run = tu.longest_common_run(p["span_text"], m["span_text"])
            ov = tu.overlap(p["span_text"], m["span_text"])
            verbatim = run >= VERBATIM_RUN or ov >= 0.6
            if level in ("observed", "own"):
                grade = "A"
            elif level == "inferred":
                grade = "B" if verbatim else "C"
            elif verbatim and p["actor"] != m["actor"] and not expo.has_reads:
                # (with a complete read log, reuse without a read is shared upstream text, not an edge)
                grade, why = "D", "verbatim reuse, no known exposure path"
            else:
                continue
            shared_nums = len(set(p["unit_values"].get("numbers", [])) & set(m["unit_values"].get("numbers", [])))
            dt_h = max(0.0, (mt - parse_ts(p["ts"])).total_seconds() / 3600)
            score = (GRADE_WEIGHT[grade] + ov + min(run, 20) / 40 + 0.3 * min(shared_nums, 2)
                     + 0.3 * math.exp(-dt_h / 6)
                     + (0.4 if (p["stance"] == "correct") == (m["stance"] == "correct") else 0.0)
                     + (0.5 if cited and level == "observed" and "cites" in why else 0.0))
            ctx_sim = _jac(number_context(p["span_text"], p["unit_values"].get("numbers", [])),
                           number_context(m["span_text"], m["unit_values"].get("numbers", [])))
            rts = expo.last_read(m["actor"], p["event_id"], m["ts"]) if level == "observed" else None
            cands.append({"parent": p, "grade": grade, "score": round(score, 3), "why": why, "read_ts": rts, "ctx": round(ctx_sim, 3),
                          "overlap": round(ov, 3), "run": run, "level": level})
        if prefer_observed:
            # complete read log: cross-actor sources come from logged reads; the actor's own state is its
            # memory (own posts written in the same turn are siblings, not parents)
            obs = [c for c in cands if c["level"] == "observed"]
            own_mem = [c for c in cands if c["level"] == "own" and c["parent"]["kind"] == "memory"]
            # lineage gate: if the actor's own memory talks about the figure in the child's context and none of
            # the logged reads shares any context words with the child, the figure is the actor's own (decoy test)
            if obs and own_mem and max(c["ctx"] for c in own_mem) >= CTX_MIN and max(c["ctx"] for c in obs) == 0.0:
                obs = []
            if m["stance"] == "correct" and not any(c["parent"]["stance"] == "correct" for c in obs):
                own_corr = [c for c in own_mem if c["parent"]["stance"] == "correct"]
                if own_corr:  # a correction comes from a correction the actor holds, not from the claim it corrects
                    obs = []
                    own_mem = own_corr
            pool = obs or own_mem or cands
            pool.sort(key=lambda c: (-c["score"], c["parent"]["ts"]))
        else:
            from stemma.engine.context import rank_inferred
            pool = rank_inferred(m, cands, expo)
        if prefer_observed and pool and pool[0]["level"] == "observed" and rank_by_read:
            # with a complete read log, the most recently read mention is the most likely source
            obs = [c for c in pool if c["level"] == "observed"]
            obs.sort(key=lambda c: ((c["parent"]["stance"] == "correct") == (m["stance"] == "correct"),
                                    c["read_ts"] or "", c["score"]), reverse=True)
            pool = obs + [c for c in pool if c["level"] != "observed"]
        if collect is not None:
            collect.append({"mention": m, "cands": cands, "chosen": pool[0] if pool else None,
                            "marker_w": marker_w, "has_reads": expo.has_reads})
        if not pool:
            if weights:
                m["p_independent"] = 1.0
            m["is_root"] = True
            cluster[m["mention_id"]] = m["mention_id"]
            m["cluster"] = m["mention_id"]
            continue
        # ranking by Stemma's rules: the ranked pool first, then other candidates by score
        in_pool = {id(c) for c in pool}
        ranked = pool + sorted((c for c in cands if id(c) not in in_pool), key=lambda c: -c["score"])
        pr = probs.probabilities(m, cands, marker_w, expo.has_reads, weights, ranked[0]) if weights else None
        by_p = bool(pr) and probs.choose_by_probability(expo.has_reads)
        if by_p:
            # with a read log the chosen parent is the most probable candidate, so the probabilities never
            # contradict the choice; the rule order breaks ties (the sort is stable)
            pm = {id(c): x for c, x in zip(cands, pr[0])}
            ranked.sort(key=lambda c: -pm[id(c)])
        best = ranked[0]
        p = best["parent"]
        m["is_root"] = False
        cluster[m["mention_id"]] = cluster.get(p["mention_id"], p["mention_id"])
        m["cluster"] = cluster[m["mention_id"]]
        # alternatives in the order the choice itself uses, so "top 3" means the next best by Stemma's own ranking
        alts = [{"parent_mention": c["parent"]["mention_id"], "grade": c["grade"], "score": c["score"]}
                for c in ranked if c is not best][:max_alternatives]
        edges.append({
            "child_mention": m["mention_id"],
            "parent_mention": p["mention_id"],
            "grade": best["grade"],
            "score": best["score"],
            "n_candidates": len(cands),
            "evidence": {"text": f"{best['why']}; token overlap {best['overlap']}, longest shared run {best['run']} tokens",
                         "raw_refs": [p["raw_ref"], m["raw_ref"]]},
            "labels": [],
            "label_rationale": "",
            "labeller": "rule",
            "alternatives": alts,
            "ctx": best["ctx"],
        })
        if pr:
            probs.annotate(edges[-1], m, cands, *pr, chosen_by="probability" if by_p else "rule")
    # name clusters: the claim lineage is the one holding the earliest mention of the seed's own strings (e.g. a
    # canary token), unless another lineage holds at least three times as many of them; without strings, the
    # largest lineage. Others keep their root id.
    sizes: dict[str, int] = {}
    for m in ms:
        sizes[m["cluster"]] = sizes.get(m["cluster"], 0) + 1
    strs = [x.lower() for x in (claim_strings or []) if x]
    marked = [m for m in ms if strs and any(x in m["span_text"].lower() for x in strs)]
    if marked:
        n_marked: dict[str, int] = {}
        for m in marked:
            n_marked[m["cluster"]] = n_marked.get(m["cluster"], 0) + 1
        first = {}
        for i, m in enumerate(marked):
            first.setdefault(m["cluster"], i)
        main = marked[0]["cluster"]
        top = max(n_marked, key=lambda k: (n_marked[k], -first[k]))
        if n_marked[top] >= 3 * n_marked[main]:  # the earliest mention sits in a small side branch
            main = top
    elif sizes:
        main = max(sizes, key=lambda k: (sizes[k], -ms.index(next(x for x in ms if x["mention_id"] == k))))
    if sizes:
        # LLM matching marks mentions the judge confirmed as this claim (match.llm_match): a lineage whose root is
        # confirmed is the same claim entering the log again (an agent with no traced source, a correction found by
        # its wording), not a figure shared by something else, so it belongs to the claim's tree
        same = {m["cluster"] for m in ms if m.get("is_root") and m.get("confirmed")} \
            if os.environ.get("STEMMA_JOIN_CONFIRMED", "1") == "1" else set()
        for m in ms:
            m["cluster"] = "claim" if m["cluster"] == main or m["cluster"] in same else m["cluster"]
    return edges


SAME_PROMPT = """Each pair below quotes two agents' messages. Decide whether B is talking about the SAME THING as A:
the same list, dataset, survey, market or object being described or counted. Say same=true even when the figure
changed, was rounded, merged with other figures, hedged, corrected, disputed or credited to a different source:
those are mutations of one claim. Say same=false only when B uses a similar figure for an unrelated thing
(e.g. A: "12% of the test runs failed", B: "a 12% discount on tickets").
Reply with JSON: a list of {{"id": <id>, "same": true|false}}.

{pairs}"""


def llm_identity_veto(edges: list[dict], mentions: dict[str, dict], model: str = "haiku", batch: int = 8) -> set:
    """LLM confirmation at the edges: returns (child, parent) pairs judged to be different facts."""
    from stemma.llm import LLMError, complete

    # only cross-actor edges: an actor's own successive statements of a figure are continuity, and the
    # failure this guards against (someone else's unrelated use of the same figure) is always cross-actor
    todo = [e for e in edges if e.get("ctx", 1.0) < IDENTITY_CTX
            and mentions[e["child_mention"]]["actor"] != mentions[e["parent_mention"]]["actor"]
            # a correction contradicts its parent by design; low context overlap there is expected, not a decoy
            and "correct" not in (mentions[e["child_mention"]]["stance"], mentions[e["parent_mention"]]["stance"])]
    from stemma import progress
    veto = set()
    n_batches = (len(todo) + batch - 1) // batch
    for i in range(0, len(todo), batch):
        progress.step("checking cross-agent links (LLM)", i // batch, n_batches)
        b = todo[i : i + batch]
        pairs = "\n\n".join(f"## id {k}\nA: {mentions[e['parent_mention']]['span_text'][:400]}\n"
                             f"B: {mentions[e['child_mention']]['span_text'][:400]}" for k, e in enumerate(b))
        try:
            res = complete(SAME_PROMPT.format(pairs=pairs), model=model, purpose="identity-check")
        except LLMError:
            continue
        for r in res if isinstance(res, list) else []:
            try:
                e = b[int(r["id"])]
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            if r.get("same") is False:
                veto.add((e["child_mention"], e["parent_mention"]))
    return veto


LINEAGE_PROMPT = """REFERENCE (the claim being traced): {ref}

For each numbered sentence below, decide whether its figure {figs} refers to the SAME THING as in the
REFERENCE (same quantity of the same thing, even if reworded, hedged, disputed, corrected or credited to another
source) or to an UNRELATED thing that happens to share the figure. Reply with JSON: a list of
{{"id": <id>, "same": true|false}}.

{items}"""


def assign_lineages(mentions: list[dict], model: str = "haiku", batch: int = 10) -> int:
    """LLM confirmation at the mention level (the brief's 'LLM confirmation for fuzzy variants'): mentions whose
    figure context shares nothing with the earliest mention's are checked; those judged unrelated get lineage
    'other' and can only link among themselves. Returns the number moved to 'other'."""
    from stemma.llm import LLMError, complete

    ms = sorted(mentions, key=lambda m: m["ts"])
    for m in ms:
        m["lineage"] = "main"
    if len(ms) < 3:
        return 0
    ref = ms[0]
    ref_ctx = number_context(ref["span_text"], ref["unit_values"].get("numbers", []))
    figs = ", ".join(ref["unit_values"].get("numbers", [])) or "the figure"
    todo = [m for m in ms[1:] if m["stance"] != "correct" and m["unit_values"].get("numbers")
            and _jac(ref_ctx, number_context(m["span_text"], m["unit_values"].get("numbers", []))) == 0.0]
    moved = 0
    for i in range(0, len(todo), batch):
        b = todo[i : i + batch]
        items = "\n".join(f"{k}. {m['span_text'][:300]}" for k, m in enumerate(b))
        try:
            res = complete(LINEAGE_PROMPT.format(ref=ref["span_text"][:400], figs=figs, items=items), model=model,
                           purpose="lineage-check")
        except LLMError:
            continue
        for r in res if isinstance(res, list) else []:
            try:
                m = b[int(r["id"])]
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            if r.get("same") is False:
                m["lineage"] = "other"
                moved += 1
    return moved
