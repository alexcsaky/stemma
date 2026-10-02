"""Effective number of independent sources (docs/design/Q3_SPREAD_MODEL.md section 4; docs/design/INDEPENDENT_SOURCES.md).

How many independently planted origins stand behind a mention? Two agents repeating one origin count as one source;
a mention whose sources lead back to two separately planted origins counts as two.

`independent_sources` (the default, `method="lineage"`, from 2 Oct 2026) works over the whole ledger, every lineage
included, in time order. A mention's origin set is:
- itself, when it is an origin: a mention with no candidate source, or one whose probability of independent origin
  (probs.py) is at least `p_origin` (an agent that brought the claim in from its own material even though earlier
  mentions were visible to it);
- otherwise the union of the origin sets of its candidate sources: the chosen parent and the listed alternatives,
  followed transitively, so a mention that read an item which itself combined two origins inherits both. With a read
  log only alternatives the author read or wrote (grade A) are followed; without one, alternatives below `p_alt` probability (when the ledger has probabilities) are not followed, because
  inferred exposure lists many items the author probably never saw.
Not every origin is a source (`weak_origins`). Only a mention that states the claim (asserts or hedges it) can be a
source: corrections are not sources of the claim they correct, and an agent asking about a claim ("Need data on the
dredging plans") or only referring to it has not brought it in. Outside the
claim's own lineage (the trace's "claim" cluster, which LLM matching extends to every root the judge confirmed), an
origin counts only if some other mention took it up and it states the claim itself: one of the seed's figures, with
the words around the figure overlapping the claim description's (`states_claim`). Otherwise it is usually a stray
match that later mentions list only as an alternative: a request for the figure, another claim, or a same-figure
decoy. The count is the number of remaining origins, at least 1.

`method="roots"` is the count before 2 Oct 2026: the distinct roots reached from the chosen parent and the listed
alternatives, each followed back through chosen parents only.
"""
from __future__ import annotations

from collections import Counter

P_ORIGIN = 0.7   # p_independent at or above which a mention with candidates counts as an origin of its own
P_ALT = 0.02     # without a read log: alternatives below this probability are not followed
MIN_LINEAGE = 2  # a root no other mention took up (a lineage of one) is not counted as a source
CTX_ORIGIN = 0.15  # an origin outside the claim's lineage must state the figure in this much of the claim's context


def _roots_count(rows: list[dict]) -> dict[str, int]:
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}

    def root(mid: str) -> str:
        seen = set()
        while mid in edges and mid not in seen:
            seen.add(mid)
            mid = edges[mid]["parent_mention"]
        return mid

    out = {}
    for r in rows:
        if r.get("type") != "mention":
            continue
        e = edges.get(r["mention_id"])
        if not e:
            out[r["mention_id"]] = 1
            continue
        cands = [e["parent_mention"]] + [a["parent_mention"] for a in e.get("alternatives", [])]
        out[r["mention_id"]] = len({root(c) for c in cands})
    return out


def origin_sets(rows: list[dict], p_origin: float = P_ORIGIN, p_alt: float | None = P_ALT,
                has_reads: bool | None = None) -> dict[str, set[str]]:
    """{mention_id: ids of the origin mentions behind it} (see the module docstring)."""
    ms = sorted((r for r in rows if r.get("type") == "mention"), key=lambda m: m.get("ts") or "")
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}
    if has_reads is None:
        has_reads = any("logged read" in ((e.get("evidence") or {}).get("text") or "") for e in edges.values())
    out: dict[str, set[str]] = {}
    for m in ms:
        mid = m["mention_id"]
        e = edges.get(mid)
        p_ind = (e or {}).get("p_independent")
        if not e or (p_ind is not None and p_ind >= p_origin):
            out[mid] = {mid}
            continue
        cands = [e["parent_mention"]]
        for a in e.get("alternatives", []):
            if has_reads and a.get("grade") != "A":   # with a read log, only items the author read or wrote
                continue
            if not has_reads and p_alt is not None and a.get("p") is not None and a["p"] < p_alt:
                continue
            cands.append(a["parent_mention"])
        s: set[str] = set()
        for c in cands:
            s |= out.get(c, {c})
        out[mid] = s or {mid}
    return out


def states_claim(m: dict, seed: dict | None) -> bool:
    """Does mention `m` state the seeded claim itself: one of the seed's figures, said about the same thing (the words
    around the figure overlap the description's by at least CTX_ORIGIN)? False when the seed has no figure."""
    from stemma.engine.parents import _jac, number_context
    if not seed:
        return False
    hit = {x.replace(",", "") for x in seed.get("numbers") or []} & \
        {x.replace(",", "") for x in (m.get("unit_values") or {}).get("numbers", [])}
    desc = seed.get("description") or (seed.get("extra") or {}).get("claim_text") or ""
    return bool(hit) and _jac(number_context(desc, sorted(hit)), number_context(m.get("span_text") or "", sorted(hit))) >= CTX_ORIGIN


def _states(m: dict) -> bool:
    """Does the mention state the claim (assert or hedge it), rather than correct it, ask about it or only refer to it?"""
    js = (m.get("statement") or {}).get("judge_stance") or (m.get("statement") or {}).get("stance")
    return m.get("stance") not in ("correct", "query") and js not in ("questions", "refers", "corrects")


def weak_origins(rows: list[dict], min_lineage: int = MIN_LINEAGE) -> set[str]:
    """Origins that do not count as sources (see the module docstring): mentions that correct the claim, ask about it
    or only refer to it; roots that nobody took up (fewer
    than `min_lineage` mentions in their lineage); and, when the ledger carries its seed (a seeded trace; trace-all
    ledgers have none, their statements being already judged to be one claim), origins outside the claim's own lineage (and not confirmed by LLM matching) that do not state the claim's figure about the same thing."""
    ms = [r for r in rows if r.get("type") == "mention"]
    meta = next((r for r in rows if r.get("type") == "meta"), None)
    seed = meta.get("seed") if meta else None
    edges = {r["child_mention"] for r in rows if r.get("type") == "edge"}
    size = Counter(m.get("cluster") for m in ms)
    weak = {m["mention_id"] for m in ms if not _states(m)}
    for m in ms:
        if m.get("cluster") == "claim" or m.get("confirmed"):
            continue
        if m.get("is_root") and size[m.get("cluster")] < min_lineage:
            weak.add(m["mention_id"])
        elif seed is not None and (m.get("is_root") or m["mention_id"] in edges) and not states_claim(m, seed):
            weak.add(m["mention_id"])
    return weak


def independent_sources(rows: list[dict], method: str = "lineage", min_lineage: int = MIN_LINEAGE,
                        **kw) -> dict[str, int]:
    """{mention_id: effective number of independent sources} (see the module docstring)."""
    if method == "roots":
        return _roots_count(rows)
    sets = origin_sets(rows, **kw)
    weak = weak_origins(rows, min_lineage)
    return {mid: max(1, len(s - weak)) for mid, s in sets.items()}


def summary(rows: list[dict]) -> dict:
    n = independent_sources(rows)
    c = Counter(n.values())
    return {"mentions": len(n), "by_sources": dict(sorted(c.items())), "roots": sum(1 for r in rows if r.get("type") == "mention" and r.get("is_root"))}
