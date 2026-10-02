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
Not every origin is a source. Corrections are not sources of the claim they correct, and a root that no other mention
took up as its source (a lineage of one mention, outside the claim's own lineage and not confirmed by LLM matching) is
usually a stray match that later mentions list only as an alternative; neither is counted (`weak_origins`). The count
is the number of remaining origins, at least 1.

`method="roots"` is the count before 2 Oct 2026: the distinct roots reached from the chosen parent and the listed
alternatives, each followed back through chosen parents only.
"""
from __future__ import annotations

from collections import Counter

P_ORIGIN = 0.5   # p_independent at or above which a mention with candidates counts as an origin of its own
P_ALT = 0.05     # without a read log: alternatives below this probability are not followed
MIN_LINEAGE = 2  # a root no other mention took up (a lineage of one) is not counted as a source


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
    ms = sorted((r for r in rows if r.get("type") == "mention"), key=lambda m: (m["ts"], m["mention_id"]))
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


def weak_origins(rows: list[dict], min_lineage: int = MIN_LINEAGE) -> set[str]:
    """Origins that do not count as sources: corrections, and roots with no candidate whose lineage nobody took up
    (fewer than `min_lineage` mentions chose it, directly or through others), outside the claim's own lineage and not
    confirmed by LLM matching. Such a root is usually a stray match (the same figure about something else) that later
    mentions list only as an alternative."""
    ms = [r for r in rows if r.get("type") == "mention"]
    size = Counter(m.get("cluster") for m in ms)
    weak = {m["mention_id"] for m in ms if m.get("stance") == "correct"}
    weak |= {m["mention_id"] for m in ms if m.get("is_root") and m.get("cluster") != "claim" and not m.get("confirmed")
             and size[m.get("cluster")] < min_lineage}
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
